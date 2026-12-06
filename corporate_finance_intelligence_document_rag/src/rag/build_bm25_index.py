"""Persist finance-aware tokenised chunk text for filtered BM25 retrieval."""
from __future__ import annotations

import argparse
import pickle
import re
from pathlib import Path

from src.utils.config import load_configs

ROOT = Path(__file__).resolve().parents[2]


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z]+(?:'[a-z]+)?|\d+(?:\.\d+)?", text.lower())


def build_bm25_index(repo_root: str | Path = ROOT) -> dict:
    root = Path(repo_root).resolve()
    configs = load_configs(root)
    index_cfg = configs["model"]["index"]
    chunks_path = index_cfg["chunks_file"]
    output_path = index_cfg["bm25_file"]
    if not chunks_path.exists():
        raise FileNotFoundError(f"Chunk parquet not found: {chunks_path}")
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError("DuckDB is required to build the BM25 index from chunks.parquet.") from exc
    escaped = str(chunks_path).replace("'", "''")
    con = duckdb.connect(":memory:")
    try:
        rows = con.execute(f"SELECT * FROM read_parquet('{escaped}')").fetchdf().to_dict(orient="records")
    finally:
        con.close()
    if not rows:
        raise ValueError("Chunk parquet contains no rows.")
    payload = {
        "chunks": [
            {
                "chunk_id": row["chunk_id"],
                "document_id": row.get("document_id"),
                "company": row["company"],
                "ticker": row.get("ticker", row["company"]),
                "financial_year": row["financial_year"],
                "source_file": row["source_file"],
                "page_number": row.get("page_number", row.get("page_start")),
                "page_start": row.get("page_start", row.get("page_number")),
                "page_end": row.get("page_end", row.get("page_number")),
                "printed_page": row.get("printed_page"),
                "section": row.get("section"),
                "document_type": row.get("document_type"),
                "text": row["text"],
                "tokens": tokenize(row["text"]),
            }
            for row in rows
        ]
    }
    if len({item["chunk_id"] for item in payload["chunks"]}) != len(payload["chunks"]):
        raise ValueError("Chunk corpus contains duplicate chunk IDs.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_suffix(output_path.suffix + ".tmp")
    with temporary.open("wb") as f:
        pickle.dump(payload, f, protocol=pickle.HIGHEST_PROTOCOL)
    temporary.replace(output_path)
    return {"chunks": len(rows), "bm25_file": str(output_path)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(build_bm25_index())


if __name__ == "__main__":
    main()
