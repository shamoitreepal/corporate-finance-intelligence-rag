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
                    reranker=None, section=None):
    config = load_configs(ROOT)["model"]
    retrieval = config.get("retrieval", {})
    dense_top_n = int(retrieval.get("dense_top_n", 30))
    bm25_top_n = int(retrieval.get("bm25_top_n", 30))
    rrf_k = int(retrieval.get("rrf_k", 60))
    dense_weight = float(retrieval.get("dense_weight", 1.0))
    bm25_weight = float(retrieval.get("bm25_weight", 1.0))

    dense_results = semantic_retrieve(
        question, top_k=dense_top_n, company=company,
        financial_year=financial_year, section=section,
    )
    keyword_results = retrieve_bm25(
        question, top_k=bm25_top_n, company=company,
        financial_year=financial_year, section=section,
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
