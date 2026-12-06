
"""Filtered BM25 retrieval from the persisted tokenised chunk corpus."""
from __future__ import annotations

import pickle
import re
from functools import lru_cache
from pathlib import Path

from src.utils.config import load_configs

ROOT = Path(__file__).resolve().parents[2]
TOP_K = 5


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z]+(?:'[a-z]+)?|\d+(?:\.\d+)?", text.lower())


@lru_cache(maxsize=2)
def _load_payload(index_path: str, modified_time: float):
    """Load and cache the persisted BM25 payload."""
    with Path(index_path).open("rb") as f:
        return pickle.load(f)


def retrieve_bm25(
    question,
    top_k=TOP_K,
    company=None,
    financial_year=None,
    section=None,
    repo_root: str | Path = ROOT,
):
    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    if top_k < 1:
        raise ValueError("top_k must be positive.")

    config = load_configs(repo_root)["model"]["index"]
    index_path = config["bm25_file"]

    if not index_path.exists():
        raise FileNotFoundError(
            f"BM25 index not found: {index_path}. "
            "Run python -m src.rag.build_bm25_index."
        )

    payload = _load_payload(
        str(index_path),
        index_path.stat().st_mtime,
    )

    chunks = payload.get("chunks", [])

    # Filter metadata before constructing/scoring the BM25 candidate corpus.
    candidates = []

    for chunk in chunks:
        if company and str(chunk.get("company", "")).casefold() != company.casefold():
            continue

        if financial_year and str(chunk.get("financial_year", "")).casefold() != financial_year.casefold():
            continue

        if section and str(chunk.get("section", "")).casefold() != section.casefold():
            continue

        candidates.append(chunk)

    if not candidates:
        return []

    try:
        from rank_bm25 import BM25Okapi
    except ImportError as exc:
        raise RuntimeError(
            "Install rank-bm25 from requirements.txt."
        ) from exc

    corpus = [row["tokens"] for row in candidates]

    if not any(corpus):
        return []

    model = BM25Okapi(corpus)
    scores = model.get_scores(tokenize(question))

    ranked = sorted(
        range(len(candidates)),
        key=lambda i: float(scores[i]),
        reverse=True,
    )

    results = []

    for position in ranked[:top_k]:
        row = candidates[position]

        results.append({
            "score": float(scores[position]),
            "chunk_id": row["chunk_id"],
            "document_id": row.get("document_id"),
            "company": row["company"],
            "ticker": row.get("ticker"),
            "financial_year": row["financial_year"],
            "source_file": row["source_file"],
            "page_number": row.get(
                "page_number",
                row.get("page_start"),
            ),
            "page_start": row.get(
                "page_start",
                row.get("page_number"),
            ),
            "page_end": row.get(
                "page_end",
                row.get("page_number"),
            ),
            "printed_page": row.get("printed_page"),
            "section": row.get("section"),
            "document_type": row.get("document_type"),
            "text": row["text"],
        })

    return results
