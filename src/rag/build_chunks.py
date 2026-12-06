"""Build approved section-aware chunks from extracted page-level text."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.rag.section_chunking import section_aware_chunks
from src.utils.config import load_configs

ROOT = Path(__file__).resolve().parents[2]


def build_chunks(repo_root: str | Path = ROOT) -> dict:
    root = Path(repo_root).resolve()
    configs = load_configs(root)
    pages_file = configs["settings"]["paths"]["text_dir"] / "extracted_pages.jsonl"
    if not pages_file.exists():
        raise FileNotFoundError(f"Page-level text file not found: {pages_file}")
    pages = [
        json.loads(line)
        for line in pages_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    chunk_cfg = configs["model"]["chunking"]
    model_name = configs["model"]["embedding"]["model_name"]
    if not model_name:
        raise ValueError("Set the embedding model before building token-aware chunks.")
    try:
        from transformers import AutoTokenizer
    except ImportError as exc:
        raise RuntimeError("Transformers is required for model-token-aware chunking.") from exc
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    chunks = section_aware_chunks(
        pages,
        min_tokens=int(chunk_cfg["min_tokens"]),
        max_tokens=int(chunk_cfg["max_tokens"]),
        overlap_tokens=int(chunk_cfg["overlap_tokens"]),
        tokenizer=tokenizer,
    )
    if not chunks:
        raise ValueError(
            "No eligible narrative chunks were created. Confirm that extracted pages "
            "contain the approved MD&A, Board report, risk, outlook or liquidity/capex sections."
        )
    jsonl_path = configs["model"]["index"]["chunks_jsonl_file"]
    parquet_path = configs["model"]["index"]["chunks_file"]
    jsonl_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = jsonl_path.with_suffix(".jsonl.tmp")
    with temporary.open("w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
    temporary.replace(jsonl_path)

    try:
        import duckdb
        import pandas as pd
    except ImportError as exc:
        raise RuntimeError("DuckDB and Pandas are required to write the approved chunks.parquet file.") from exc
    parquet_path.parent.mkdir(parents=True, exist_ok=True)
    if parquet_path.exists():
        parquet_path.unlink()
    frame = pd.DataFrame(chunks)
    connection = duckdb.connect(":memory:")
    try:
        connection.register("chunk_frame", frame)
        target_sql = str(parquet_path).replace("'", "''")
        connection.execute(
            f"COPY chunk_frame TO '{target_sql}' (FORMAT PARQUET, COMPRESSION ZSTD)"
        )
    finally:
        connection.close()
    return {
        "pages": len(pages),
        "chunks": len(chunks),
        "chunk_ids_unique": len({row["chunk_id"] for row in chunks}) == len(chunks),
        "jsonl_file": str(jsonl_path),
        "parquet_file": str(parquet_path),
        "section_counts": {
            section: sum(row["section"] == section for row in chunks)
            for section in sorted({row["section"] for row in chunks})
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(build_chunks(), indent=2))


if __name__ == "__main__":
    main()
