"""Hybrid dense/BM25 retrieval using weighted reciprocal-rank fusion."""
from __future__ import annotations

from pathlib import Path

from src.utils.config import load_configs

try:
    from .retrieve import retrieve as semantic_retrieve
    from .bm25_retrieval import retrieve_bm25
except ImportError:
    from retrieve import retrieve as semantic_retrieve
    from bm25_retrieval import retrieve_bm25

ROOT = Path(__file__).resolve().parents[2]


def hybrid_retrieve(question, company=None, financial_year=None, top_k=5,
                    reranker=None, section=None, mode=None, repo_root: str | Path = ROOT):
    """Retrieve using the configured baseline, or fuse BM25 after evaluation.

    The accepted project decision keeps dense retrieval as the default until a
    manually judged gold set demonstrates that hybrid fusion is better.
    """
    config = load_configs(repo_root)["model"]
    retrieval = config.get("retrieval", {})
    mode = str(mode or retrieval.get("mode", "dense")).strip().lower()
    dense_top_n = int(retrieval.get("dense_top_n", 30))
    bm25_top_n = int(retrieval.get("bm25_top_n", 30))
    rrf_k = int(retrieval.get("rrf_k", 60))
    dense_weight = float(retrieval.get("dense_weight", 1.0))
    bm25_weight = float(retrieval.get("bm25_weight", 1.0))

    if mode not in {"dense", "bm25", "hybrid"}:
        raise ValueError("retrieval mode must be 'dense', 'bm25' or 'hybrid'.")

    if mode == "bm25":
        ranked = retrieve_bm25(
            question, top_k=bm25_top_n, company=company,
            financial_year=financial_year, section=section,
            repo_root=repo_root,
        )
    else:
        dense_results = semantic_retrieve(
            question, top_k=dense_top_n, company=company,
            financial_year=financial_year, section=section,
            repo_root=repo_root,
        )

        if mode == "dense":
            ranked = dense_results
        else:
            keyword_results = retrieve_bm25(
                question, top_k=bm25_top_n, company=company,
                financial_year=financial_year, section=section,
                repo_root=repo_root,
            )
            combined = {}
            for source_name, weight, results in (
                ("dense", dense_weight, dense_results),
                ("bm25", bm25_weight, keyword_results),
            ):
                for rank, result in enumerate(results, start=1):
                    chunk_id = result["chunk_id"]
                    if chunk_id not in combined:
                        combined[chunk_id] = {**result, "rrf_score": 0.0, "retrieval_sources": []}
                    combined[chunk_id]["rrf_score"] += weight / (rrf_k + rank)
                    combined[chunk_id]["retrieval_sources"].append(source_name)
            ranked = sorted(combined.values(), key=lambda item: item["rrf_score"], reverse=True)

    if reranker is not None and ranked:
        ranked = reranker.rerank(question, ranked, top_k=top_k)
    return ranked[:top_k]
