"""Construct the production orchestrator from project configuration."""
from __future__ import annotations

from pathlib import Path

from src.financial_analysis.build_database import DATABASE_FILE
from src.orchestration.answer_orchestrator import AnswerOrchestrator, LowConfidenceRetrieval
from src.orchestration.assemble import GeminiAnswerAssembler, LocalEvidenceAssembler
from src.orchestration.tools import DuckDBFinancialTools
from src.rag.hybrid_retrieval import hybrid_retrieve
from src.rag.rerank import CrossEncoderReranker
from src.utils.config import load_configs, load_local_env, require_value

ROOT = Path(__file__).resolve().parents[2]


def build_orchestrator(
    repo_root: str | Path = ROOT,
    *,
    retrieval_mode: str | None = None,
    answer_mode: str = "gemini",
) -> AnswerOrchestrator:
    root = Path(repo_root).resolve()
    load_local_env(root)
    configs = load_configs(root)
    companies = configs["companies"]["companies"]
    ticker_to_name = {item["ticker"]: item["legal_name"] for item in companies}
    tickers = list(ticker_to_name)
    database_file = configs["settings"]["paths"]["database_file"]
    numeric_tools = DuckDBFinancialTools(database_file)
    rerank_cfg = configs["model"]["rerank"]
    reranker = None
    rerank_threshold = None
    if rerank_cfg.get("enabled"):
        reranker = CrossEncoderReranker(require_value(configs["model"], "rerank.model_name"))
        rerank_threshold = require_value(configs["model"], "rerank.threshold")

    def numeric_engine(route: dict, question: str):
        metric = route.get("metric")
        if not metric:
            return []
        selected = route.get("companies") or tickers
        fy = route.get("financial_year")
        if fy:
            if len(selected) > 1:
                return numeric_tools.compare_companies(selected, fy, metric)
            return numeric_tools.company_metric(selected[0], fy, metric)
        results = []
        for ticker in selected:
            results.extend(numeric_tools.company_trend(ticker, metric))
        return results

    def document_engine(route: dict, question: str):
        selected = route.get("companies") or [None]
        results = []
        for ticker in selected:
            # Comparisons are decomposed into a separate filtered retrieval per company.
            company_filter = ticker
            company_results = hybrid_retrieve(
                question,
                company=company_filter,
                financial_year=route.get("financial_year"),
                top_k=5,
                reranker=reranker,
                mode=retrieval_mode,
                repo_root=root,
            )
            if reranker is not None:
                if (not company_results or
                    max(item.get("rerank_score", float("-inf")) for item in company_results)
                    < float(rerank_threshold)):
                    raise LowConfidenceRetrieval(
                        f"best rerank score for {ticker or 'the requested scope'} was below {rerank_threshold}"
                    )
            results.extend(company_results)
        return results

    answer_mode = str(answer_mode).strip().lower()
    if answer_mode == "local":
        assembler = LocalEvidenceAssembler()
    elif answer_mode == "gemini":
        llm = configs["model"]["llm"]
        assembler = GeminiAnswerAssembler(
            model_name=require_value(configs["model"], "llm.model_name"),
            api_key_env=require_value(configs["model"], "llm.api_key_env"),
            cache_dir=llm["cache_dir"],
            max_output_tokens=require_value(configs["model"], "llm.max_output_tokens"),
            max_calls_per_day=require_value(configs["model"], "llm.max_calls_per_day"),
            temperature=float(llm.get("temperature", 0.0)),
            cache_enabled=bool(llm.get("cache_enabled", True)),
        )
    else:
        raise ValueError("answer_mode must be 'local' or 'gemini'.")
    retries = int(configs["model"].get("abstention", {}).get("max_validation_retries", 2))
    return AnswerOrchestrator(
        numeric_engine=numeric_engine,
        document_engine=document_engine,
        answer_assembler=assembler,
        max_validation_attempts=retries,
    )
