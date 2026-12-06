"""Audit restored annual reports, extracted text, chunks and retrieval assets.

This is a read-only audit. It never rebuilds or overwrites project assets.
Run from the repository root with:
    python -m src.diagnostics.audit_restored_assets
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import pickle
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

from src.utils.config import load_configs


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at {path}:{line_number}: {exc}") from exc
            if not isinstance(value, dict):
                raise ValueError(f"Expected JSON object at {path}:{line_number}.")
            rows.append(value)
    return rows


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


ALLOWED_RAG_SECTIONS = {
    "management_discussion", "board_report", "risk_management",
    "outlook", "liquidity_capex",
}
EXPECTED_TICKERS = {"TCS", "INFY", "WIPRO", "HCLT", "TECHM"}
EXPECTED_FINANCIAL_YEARS = {f"FY{year}" for year in range(2022, 2027)}


def validate_chunk_rows(chunks: list[dict[str, Any]]) -> list[str]:
    """Validate the RAG corpus contract without needing optional dependencies."""
    issues: list[str] = []
    ids = [row.get("chunk_id") for row in chunks]
    if any(not value for value in ids):
        issues.append("missing_chunk_id")
    if len(ids) != len(set(ids)):
        issues.append("duplicate_chunk_ids")

    coverage = {
        (str(row.get("ticker", "")).upper(), str(row.get("financial_year", "")).upper())
        for row in chunks
    }
    expected = {
        (ticker, year)
        for ticker in EXPECTED_TICKERS
        for year in EXPECTED_FINANCIAL_YEARS
    }
    missing = sorted(expected - coverage)
    unexpected = sorted(coverage - expected)
    if missing:
        issues.append("missing_company_year_coverage:" + ",".join(f"{a}/{b}" for a, b in missing))
    if unexpected:
        issues.append("unexpected_company_year_coverage:" + ",".join(f"{a}/{b}" for a, b in unexpected))

    for index, row in enumerate(chunks, start=1):
        required = ("ticker", "company", "financial_year", "document_id",
                    "source_file", "section", "text")
        absent = [key for key in required if not str(row.get(key, "")).strip()]
        if absent:
            issues.append(f"row_{index}_missing_metadata:" + ",".join(absent))
        ticker = str(row.get("ticker", "")).upper()
        company = str(row.get("company", "")).upper()
        if ticker and company and ticker != company:
            issues.append(f"row_{index}_ticker_company_mismatch")
        section = str(row.get("section", "")).strip().lower()
        if section and section not in ALLOWED_RAG_SECTIONS:
            issues.append(f"row_{index}_excluded_or_unknown_section:{section}")
        try:
            start = int(row.get("page_start", row.get("page_number")))
            end = int(row.get("page_end", row.get("page_number")))
            if start < 1 or end < start:
                raise ValueError
        except (TypeError, ValueError):
            issues.append(f"row_{index}_invalid_page_range")
    return issues


def audit_restored_assets(repo_root: str | Path | None = None) -> dict[str, Any]:
    configs = load_configs(repo_root)
    root = configs["repo_root"]
    reports = root / "reports"
    data = root / "data"
    index_cfg = configs["model"]["index"]

    result: dict[str, Any] = {
        "repo_root": str(root),
        "errors": [],
        "warnings": [],
        "checks": {},
    }

    # 1. Verify exact source PDFs against the supplied manifest.
    manifest_path = reports / "source_manifest.csv"
    manifest = _read_csv(manifest_path)
    pdf_errors = []
    pdf_pages = 0
    readable_pages = 0
    try:
        import pymupdf
    except ImportError:
        pymupdf = None
        result["warnings"].append("PyMuPDF unavailable: PDF page counts were not rechecked.")

    for row in manifest:
        pdf_path = data / "raw" / "annual_reports" / row["relative_path"]
        if not pdf_path.is_file():
            pdf_errors.append({"file": row.get("filename"), "issue": "missing_pdf"})
            continue
        actual_hash = _sha256(pdf_path)
        if actual_hash != row.get("sha256"):
            pdf_errors.append({"file": row.get("filename"), "issue": "sha256_mismatch"})
        if pymupdf is not None:
            try:
                with pymupdf.open(pdf_path) as document:
                    actual_pages = len(document)
                    actual_readable = sum(bool(page.get_text("text").strip()) for page in document)
                pdf_pages += actual_pages
                readable_pages += actual_readable
                if actual_pages != int(row["pages"]):
                    pdf_errors.append({"file": row.get("filename"), "issue": "page_count_mismatch"})
            except Exception as exc:  # pragma: no cover - depends on damaged PDF
                pdf_errors.append({"file": row.get("filename"), "issue": f"pdf_read_error: {exc}"})

    result["checks"]["pdf_manifest"] = {
        "manifest_rows": len(manifest),
        "pdfs_verified": len(manifest) - len(pdf_errors),
        "total_pages_rechecked": pdf_pages if pymupdf is not None else None,
        "readable_pages_rechecked": readable_pages if pymupdf is not None else None,
        "errors": pdf_errors,
    }
    if pdf_errors:
        result["errors"].append(f"{len(pdf_errors)} PDF manifest check(s) failed.")

    manifest_ids = {row["document_id"] for row in manifest}

    # 2. Extracted pages and chunk corpus.
    pages_path = data / "processed" / "text" / "extracted_pages.jsonl"
    chunks_jsonl = index_cfg["chunks_jsonl_file"]
    metadata_path = index_cfg["metadata_file"]
    pages = _read_jsonl(pages_path)
    chunks = _read_jsonl(chunks_jsonl)
    metadata = _read_jsonl(metadata_path)

    chunk_ids = [row.get("chunk_id") for row in chunks]
    metadata_ids = [row.get("chunk_id") for row in metadata]
    page_doc_ids = {row.get("document_id") for row in pages}
    chunk_doc_ids = {row.get("document_id") for row in chunks}

    chunk_issues = []
    if len(chunk_ids) != len(set(chunk_ids)):
        chunk_issues.append("duplicate_chunk_ids")
    if chunk_ids != metadata_ids:
        chunk_issues.append("embedding_metadata_order_mismatch")
    if not page_doc_ids.issubset(manifest_ids):
        chunk_issues.append("unknown_document_ids_in_extracted_pages")
    if not chunk_doc_ids.issubset(manifest_ids):
        chunk_issues.append("unknown_document_ids_in_chunks")
    if any(not str(row.get("text", "")).strip() for row in chunks):
        chunk_issues.append("empty_chunk_text")
    chunk_issues.extend(validate_chunk_rows(chunks))

    result["checks"]["text_and_chunks"] = {
        "extracted_page_rows": len(pages),
        "chunk_rows": len(chunks),
        "unique_chunk_ids": len(set(chunk_ids)),
        "company_year_coverage": len({(row.get("ticker"), row.get("financial_year")) for row in chunks}),
        "section_counts": dict(Counter(row.get("section", "unknown") for row in chunks)),
        "issues": chunk_issues,
    }
    if chunk_issues:
        result["errors"].append("Chunk corpus validation failed: " + ", ".join(chunk_issues))

    # 3. Dense embeddings and their metadata alignment.
    vectors_path = index_cfg["embeddings_file"]
    vectors = np.load(vectors_path, mmap_mode="r")
    manifest_file = index_cfg["faiss_file"].parent / "embedding_manifest.json"
    embedding_manifest = json.loads(manifest_file.read_text(encoding="utf-8")) if manifest_file.exists() else {}
    vector_issues = []
    if vectors.ndim != 2:
        vector_issues.append("embedding_matrix_not_2d")
    if vectors.shape[0] != len(metadata):
        vector_issues.append("embedding_metadata_row_count_mismatch")
    if vectors.shape[0] != len(chunks):
        vector_issues.append("embedding_chunk_row_count_mismatch")
    if not np.isfinite(vectors).all():
        vector_issues.append("non_finite_embedding_values")
    if vectors.ndim == 2 and vectors.shape[0]:
        norms = np.linalg.norm(np.asarray(vectors), axis=1)
        if np.any(norms == 0) or not np.allclose(norms, 1.0, atol=1e-3):
            vector_issues.append("embedding_vectors_not_normalised")
    expected_dim = embedding_manifest.get("vector_dimension")
    if expected_dim is not None and vectors.ndim == 2 and vectors.shape[1] != int(expected_dim):
        vector_issues.append("embedding_dimension_manifest_mismatch")
    result["checks"]["embeddings"] = {
        "shape": list(vectors.shape),
        "dtype": str(vectors.dtype),
        "embedding_model": embedding_manifest.get("embedding_model"),
        "issues": vector_issues,
    }
    if vector_issues:
        result["errors"].append("Embedding validation failed: " + ", ".join(vector_issues))

    # 4. Persisted BM25 token corpus.
    bm25_path = index_cfg["bm25_file"]
    with bm25_path.open("rb") as handle:
        bm25_payload = pickle.load(handle)
    bm25_rows = bm25_payload.get("chunks", [])
    bm25_ids = [row.get("chunk_id") for row in bm25_rows]
    bm25_issues = []
    if bm25_ids != chunk_ids:
        bm25_issues.append("bm25_chunk_order_mismatch")
    if any(not isinstance(row.get("tokens"), list) for row in bm25_rows):
        bm25_issues.append("bm25_token_list_missing")
    result["checks"]["bm25"] = {"rows": len(bm25_rows), "issues": bm25_issues}
    if bm25_issues:
        result["errors"].append("BM25 validation failed: " + ", ".join(bm25_issues))

    # 5. Validate binary FAISS file when its runtime is available.
    faiss_path = index_cfg["faiss_file"]
    faiss_result: dict[str, Any] = {"file_exists": faiss_path.is_file(), "runtime_check": "skipped"}
    if faiss_path.is_file():
        try:
            import faiss
            index = faiss.read_index(str(faiss_path))
            faiss_result.update({"runtime_check": "passed", "ntotal": int(index.ntotal), "dimension": int(index.d)})
            if int(index.ntotal) != len(chunks) or int(index.d) != int(vectors.shape[1]):
                result["errors"].append("FAISS index row count or dimension mismatch.")
        except ImportError:
            result["warnings"].append("FAISS runtime unavailable: binary index could not be opened in this environment.")
        except Exception as exc:
            faiss_result.update({"runtime_check": "failed", "error": str(exc)})
            result["errors"].append("FAISS index could not be opened.")
    else:
        result["errors"].append("FAISS index file is missing.")
    result["checks"]["faiss"] = faiss_result

    # 6. Parquet and structured-fact readiness.
    parquet_path = index_cfg["chunks_file"]
    parquet_result: dict[str, Any] = {"file_exists": parquet_path.is_file(), "runtime_check": "skipped"}
    if parquet_path.is_file():
        try:
            import duckdb
            con = duckdb.connect(":memory:")
            escaped = str(parquet_path).replace("'", "''")
            parquet_count = con.execute(f"SELECT COUNT(*) FROM read_parquet('{escaped}')").fetchone()[0]
            parquet_result.update({"runtime_check": "passed", "rows": int(parquet_count)})
            con.close()
            if parquet_count != len(chunks):
                result["errors"].append("Parquet chunk count does not match JSONL corpus.")
        except ImportError:
            result["warnings"].append("DuckDB runtime unavailable: Parquet content could not be opened in this environment.")
        except Exception as exc:
            parquet_result.update({"runtime_check": "failed", "error": str(exc)})
            result["errors"].append("Chunk Parquet could not be opened.")
    else:
        result["errors"].append("Chunk Parquet file is missing.")
    result["checks"]["chunk_parquet"] = parquet_result

    # 7. Explicitly report unresolved source and fact validation gates.
    source_register = _read_csv(reports / "source_register.csv")
    facts = _read_csv(reports / "financial_fact_value_review.csv")
    result["checks"]["source_provenance"] = {
        "reports": len(source_register),
        "direct_pdf_urls_present": sum(bool(row.get("official_url", "").strip()) for row in source_register),
        "download_dates_present": sum(bool(row.get("download_date", "").strip()) for row in source_register),
    }
    approved = sum(str(row.get("approved_for_database", "")).strip().lower() in {"true", "1", "yes"} for row in facts)
    result["checks"]["financial_fact_review"] = {
        "candidate_rows": len(facts),
        "approved_rows": approved,
        "verified_rows": sum(row.get("validation_status") in {"identity_checked", "hand_verified", "manual_override"} for row in facts),
    }
    if approved == 0:
        result["warnings"].append("No financial facts are approved for database loading; numerical analytics remain unavailable.")
    if result["checks"]["source_provenance"]["direct_pdf_urls_present"] < len(source_register):
        result["warnings"].append("Direct PDF URLs are incomplete; source provenance gate remains open.")

    result["status"] = "passed_with_warnings" if not result["errors"] else "failed"
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="reports/restored_asset_audit.json")
    args = parser.parse_args()
    result = audit_restored_assets()
    # Keep the saved report portable; do not embed the authoring machine's path.
    result["repo_root"] = "."
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if result["status"] == "failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
