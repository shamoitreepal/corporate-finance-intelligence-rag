"""Run a fast, local, non-destructive release audit for the project assets.

This audit checks file presence, corpus/index alignment, source-manifest integrity,
financial-fact approval gates, and Gemini configuration. It never approves facts,
changes data, calls external APIs, or reads/prints secret values.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _count_jsonl(path: Path) -> int | None:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as handle:
        return sum(1 for line in handle if line.strip())


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _safe_bool(value: Any) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def audit_project(root: Path) -> dict[str, Any]:
    root = root.resolve()
    raw_root = root / "data/raw/annual_reports"
    pdfs = sorted(raw_root.rglob("*.pdf")) if raw_root.exists() else []
    manifest_path = root / "reports/source_manifest.csv"
    manifest = _read_csv(manifest_path)
    manifest_by_path = {
        str(Path(row.get("relative_path", "")).as_posix()): row
        for row in manifest
        if row.get("relative_path")
    }

    pdf_checks = []
    for pdf in pdfs:
        rel = pdf.relative_to(raw_root).as_posix()
        row = manifest_by_path.get(rel)
        actual_hash = _sha256(pdf)
        expected_hash = (row or {}).get("sha256", "")
        hash_ok = bool(expected_hash and actual_hash == expected_hash)
        pdf_checks.append({
            "relative_path": rel,
            "manifest_row_found": row is not None,
            "sha256_matches_manifest": hash_ok,
            "bytes": pdf.stat().st_size,
        })

    chunks_path = root / "data/processed/chunks.jsonl"
    pages_path = root / "data/processed/text/extracted_pages.jsonl"
    metadata_path = root / "data/processed/indexes/embedding_metadata.jsonl"
    embeddings_path = root / "data/processed/indexes/embeddings.npy"
    index_files = {
        "faiss": root / "data/processed/indexes/faiss.index",
        "bm25": root / "data/processed/indexes/bm25.pkl",
        "chunks_parquet": root / "data/processed/indexes/chunks.parquet",
    }
    chunk_count = _count_jsonl(chunks_path)
    metadata_count = _count_jsonl(metadata_path)
    page_count = _count_jsonl(pages_path)
    embedding_shape = None
    if embeddings_path.exists():
        try:
            import numpy as np
            arr = np.load(embeddings_path, mmap_mode="r")
            embedding_shape = [int(arr.shape[0]), int(arr.shape[1])] if arr.ndim == 2 else list(arr.shape)
        except Exception as exc:  # report, do not fail the entire audit
            embedding_shape = {"error": str(exc)}

    fact_path = root / "reports/financial_fact_review_enriched.csv"
    if not fact_path.exists():
        fact_path = root / "reports/financial_fact_value_review.csv"
    facts = _read_csv(fact_path)
    approved_count = sum(_safe_bool(row.get("approved_for_database", "")) for row in facts)
    source_urls = sum(bool(row.get("official_url", "").strip()) for row in _read_csv(root / "reports/source_register.csv"))
    source_dates = sum(bool(row.get("download_date", "").strip()) for row in _read_csv(root / "reports/source_register.csv"))

    model_name = None
    model_config = root / "configs/model_config.yaml"
    try:
        import yaml
        config = yaml.safe_load(model_config.read_text(encoding="utf-8")) or {}
        model_name = ((config.get("llm") or {}).get("model_name"))
    except Exception:
        pass

    env_file = root / ".env"
    env_file_has_key = False
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            stripped = line.strip()
            if stripped.startswith("GEMINI_API_KEY="):
                env_file_has_key = bool(stripped.split("=", 1)[1].strip().strip("\"'"))
                break
    api_key_present = bool(os.environ.get("GEMINI_API_KEY")) or env_file_has_key

    checks = {
        "annual_report_pdf_count_25": len(pdfs) == 25,
        "manifest_record_count_25": len(manifest) == 25,
        "all_pdf_hashes_match_manifest": len(pdf_checks) == 25 and all(x["sha256_matches_manifest"] for x in pdf_checks),
        "all_pdfs_have_manifest_rows": len(pdf_checks) == 25 and all(x["manifest_row_found"] for x in pdf_checks),
        "chunks_present": chunk_count is not None and chunk_count > 0,
        "embedding_rows_match_chunks": isinstance(embedding_shape, list) and chunk_count == embedding_shape[0],
        "embedding_metadata_matches_chunks": metadata_count is not None and chunk_count == metadata_count,
        "faiss_index_present": index_files["faiss"].exists(),
        "bm25_index_present": index_files["bm25"].exists(),
        "financial_facts_not_auto_approved": approved_count == 0,
        "gemini_model_configured": bool(model_name),
    }
    missing_indexes = [name for name, path in index_files.items() if not path.exists()]
    release_blockers = []
    if source_urls < len(manifest):
        release_blockers.append("Exact direct official PDF URLs are incomplete in reports/source_register.csv.")
    if source_dates < len(manifest):
        release_blockers.append("Download dates are incomplete in reports/source_register.csv.")
    if facts and approved_count == 0:
        release_blockers.append("No financial facts have been reviewer-approved for DuckDB loading.")
    if not (root / "data/processed/financial_facts.duckdb").exists() and not list((root / "database").glob("*.duckdb")):
        release_blockers.append("A populated DuckDB financial database is not present.")
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "project_root": str(root),
        "checks": checks,
        "summary": {
            "annual_report_pdfs": len(pdfs),
            "manifest_rows": len(manifest),
            "manifest_hashes_matching": sum(x["sha256_matches_manifest"] for x in pdf_checks),
            "extracted_page_records": page_count,
            "chunk_records": chunk_count,
            "embedding_shape": embedding_shape,
            "embedding_metadata_records": metadata_count,
            "missing_index_files": missing_indexes,
            "financial_fact_review_rows": len(facts),
            "approved_financial_facts": approved_count,
            "source_register_direct_urls_present": source_urls,
            "source_register_download_dates_present": source_dates,
            "gemini_model": model_name,
            "gemini_api_key_available_without_exposing_value": api_key_present,
        },
        "release_ready": not release_blockers and all(checks.values()),
        "release_blockers": release_blockers,
        "financial_data_gate": (
            "BLOCKED: no reviewed facts are approved for database loading."
            if facts and approved_count == 0
            else "REVIEW REQUIRED: inspect fact-review status before database loading."
        ),
        "source_provenance_gate": (
            "INCOMPLETE: exact direct PDF URLs and/or download dates are missing."
            if source_urls < len(manifest) or source_dates < len(manifest)
            else "SOURCE REGISTER FIELDS PRESENT; independently verify the entries."
        ),
        "pdf_checks": pdf_checks,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    result = audit_project(args.root)
    output = args.output or (args.root / "reports/final_project_audit.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"checks": result["checks"], "summary": result["summary"],
                      "financial_data_gate": result["financial_data_gate"],
                      "source_provenance_gate": result["source_provenance_gate"],
                      "report": str(output)}, indent=2))
    # Exit status reflects whether the audit ran and technical checks passed;
    # release blockers are reported separately and do not make the audit itself fail.
    return 0 if all(result["checks"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
