"""Run dense/BM25/hybrid/reranked retrieval against a reviewed gold CSV."""
from __future__ import annotations

import argparse
import json
import statistics
import time
from datetime import datetime
from pathlib import Path

from src.utils.config import load_configs
from src.rag.retrieve import retrieve
from src.rag.bm25_retrieval import retrieve_bm25
from src.rag.hybrid_retrieval import hybrid_retrieve
from src.rag.rerank import CrossEncoderReranker
from evaluation.metrics import evaluate_retrieval
from evaluation.persist_results import persist_evaluation_run

ROOT = Path(__file__).resolve().parents[1]


def _read_gold(path: Path):
    import csv
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    cases = []
    for row in rows:
        relevant = [item.strip() for item in (row.get("relevant_chunk_ids") or "").split(";") if item.strip()]
        if not row.get("question") or not relevant:
            continue
        cases.append({
            "query_id": row.get("query_id"),
            "question": row["question"],
            "company": row.get("company") or None,
            "financial_year": row.get("financial_year") or None,
            "relevant_ids": relevant,
        })
    return cases


def run_retrieval_evaluation(gold_file: str | Path, repo_root: str | Path = ROOT,
                             k: int = 5) -> dict:
    if not isinstance(k, int) or k < 1:
        raise ValueError("k must be a positive integer.")
    root = Path(repo_root).resolve()
    configs = load_configs(root)
    gold_path = Path(gold_file)
    if not gold_path.is_absolute():
        gold_path = root / gold_path
    cases = _read_gold(gold_path)
    if not cases:
        raise ValueError("Retrieval gold set is empty or contains no relevant chunk IDs.")

    methods = {
        "dense": lambda case: retrieve(
            case["question"], top_k=max(30, k), company=case["company"],
            financial_year=case["financial_year"], repo_root=root,
        ),
        "bm25": lambda case: retrieve_bm25(
            case["question"], top_k=max(30, k), company=case["company"],
            financial_year=case["financial_year"], repo_root=root,
        ),
        "hybrid": lambda case: hybrid_retrieve(
            case["question"], top_k=max(30, k), company=case["company"],
            financial_year=case["financial_year"], mode="hybrid",
            repo_root=root,
        ),
    }
    reranker_holder = {"instance": None}
    def run_reranked(case):
        if reranker_holder["instance"] is None:
            rerank_model = configs["model"]["rerank"]["model_name"]
            reranker_holder["instance"] = CrossEncoderReranker(rerank_model)
        return hybrid_retrieve(
            case["question"], top_k=max(30, k), company=case["company"],
            financial_year=case["financial_year"], mode="hybrid",
            reranker=reranker_holder["instance"],
            repo_root=root,
        )
    methods["hybrid_rerank"] = run_reranked

    results = {}
    for method_name, runner in methods.items():
        scored_cases, latencies = [], []
        try:
            for case in cases:
                start = time.perf_counter()
                retrieved = runner(case)
                latencies.append((time.perf_counter() - start) * 1000)
                scored_cases.append({
                    "retrieved_ids": [item["chunk_id"] for item in retrieved],
                    "relevant_ids": case["relevant_ids"],
                })
            metrics = evaluate_retrieval(scored_cases, k=k)
            metrics["latency_ms_mean"] = statistics.mean(latencies)
            metrics["latency_ms_median"] = statistics.median(latencies)
            metrics["latency_ms_samples"] = len(latencies)
            results[method_name] = {"status": "completed", **metrics}
        except Exception as exc:
            results[method_name] = {"status": "not_run", "reason": str(exc)}

    run = {
        "run_timestamp": datetime.now().astimezone().isoformat(),
        "gold_file": str(gold_path),
        "sample_size": len(cases),
        "k": k,
        "results": results,
        "adoption_rule": (
            "Keep production retrieval on dense until the manually judged gold set "
            "shows hybrid improves over dense. Enable reranking only if hybrid_rerank "
            "improves over hybrid and latency is acceptable."
        ),
    }
    database_file = configs["settings"]["paths"]["database_file"]
    run["database_persistence"] = persist_evaluation_run(run, database_file)
    output_dir = root / "evaluation/results"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"retrieval_eval_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    run["output_file"] = str(output_file)
    output_file.write_text(json.dumps(run, indent=2), encoding="utf-8")
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", default="evaluation/gold/retrieval_gold.csv")
    parser.add_argument("--k", type=int, default=5)
    args = parser.parse_args()
    print(json.dumps(run_retrieval_evaluation(args.gold, k=args.k), indent=2))


if __name__ == "__main__":
    main()
