import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from scripts.final_project_audit import audit_project


def _write_csv(path: Path, rows: list[dict], fieldnames: list[str]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def test_audit_reports_missing_assets_as_not_release_ready(tmp_path):
    result = audit_project(tmp_path)
    assert result["release_ready"] is False
    assert result["summary"]["annual_report_pdfs"] == 0
    assert result["checks"]["annual_report_pdf_count_25"] is False
    assert result["release_blockers"]


def test_audit_confirms_manifest_and_embedding_alignment(tmp_path):
    raw = tmp_path / "data/raw/annual_reports"
    rows = []
    for i in range(25):
        rel = f"Co{i % 5}/FY{i:02d}.pdf"
        path = raw / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = f"pdf-placeholder-{i}".encode()
        path.write_bytes(payload)
        rows.append({"relative_path": rel, "sha256": hashlib.sha256(payload).hexdigest()})
    _write_csv(tmp_path / "reports/source_manifest.csv", rows, ["relative_path", "sha256"])

    chunks = tmp_path / "data/processed/chunks.jsonl"
    chunks.parent.mkdir(parents=True, exist_ok=True)
    chunks.write_text('{"chunk_id":"a"}\n{"chunk_id":"b"}\n', encoding="utf-8")
    metadata = tmp_path / "data/processed/indexes/embedding_metadata.jsonl"
    metadata.parent.mkdir(parents=True, exist_ok=True)
    metadata.write_text('{"chunk_id":"a"}\n{"chunk_id":"b"}\n', encoding="utf-8")
    np.save(tmp_path / "data/processed/indexes/embeddings.npy", np.ones((2, 4), dtype=np.float32))
    (tmp_path / "data/processed/indexes/faiss.index").write_bytes(b"index")
    (tmp_path / "data/processed/indexes/bm25.pkl").write_bytes(b"index")
    (tmp_path / "data/processed/indexes/chunks.parquet").write_bytes(b"parquet")

    facts = [{"approved_for_database": "False"}]
    _write_csv(tmp_path / "reports/financial_fact_review_enriched.csv", facts, ["approved_for_database"])
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs/model_config.yaml").write_text("llm:\n  model_name: test-model\n", encoding="utf-8")

    result = audit_project(tmp_path)
    assert result["checks"]["all_pdf_hashes_match_manifest"] is True
    assert result["checks"]["embedding_rows_match_chunks"] is True
    assert result["checks"]["embedding_metadata_matches_chunks"] is True
    assert result["checks"]["faiss_index_present"] is True
    assert result["checks"]["bm25_index_present"] is True
    assert result["summary"]["approved_financial_facts"] == 0
    assert result["release_ready"] is False
    assert any("reviewer-approved" in item for item in result["release_blockers"])
