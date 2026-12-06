import json

from src.rag.retrieve import _read_parquet


def test_jsonl_corpus_fallback_when_duckdb_is_unavailable(tmp_path):
    jsonl = tmp_path / "chunks.jsonl"
    expected = [
        {"chunk_id": "a", "text": "revenue"},
        {"chunk_id": "b", "text": "cash flow"},
    ]
    jsonl.write_text(
        "".join(json.dumps(row) + "\n" for row in expected),
        encoding="utf-8",
    )

    rows = _read_parquet(tmp_path / "missing.parquet", jsonl)

    assert rows == expected
