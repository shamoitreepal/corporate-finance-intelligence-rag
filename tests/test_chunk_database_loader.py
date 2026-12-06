import json

from src.rag.load_chunks_to_database import read_chunk_corpus


def test_chunk_reader_uses_jsonl_mirror_when_parquet_is_unavailable(tmp_path):
    jsonl = tmp_path / "chunks.jsonl"
    rows = [
        {"chunk_id": "c1", "text": "Annual report evidence", "page_start": 12},
        {"chunk_id": "c2", "text": "Risk management disclosure", "page_start": 13},
    ]
    jsonl.write_text(
        "".join(json.dumps(row) + "\n" for row in rows),
        encoding="utf-8",
    )
    loaded = read_chunk_corpus(tmp_path / "missing.parquet", jsonl)
    assert loaded == rows


def test_chunk_reader_rejects_malformed_jsonl(tmp_path):
    jsonl = tmp_path / "chunks.jsonl"
    jsonl.write_text('{"chunk_id": "c1"}\nnot-json\n', encoding="utf-8")
    try:
        read_chunk_corpus(tmp_path / "missing.parquet", jsonl)
    except ValueError as exc:
        assert "line 2" in str(exc)
    else:
        raise AssertionError("Malformed JSONL should fail with a line-numbered error.")
