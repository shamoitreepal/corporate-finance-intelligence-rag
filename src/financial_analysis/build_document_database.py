"""Create a document-only DuckDB database from verified restored assets.

This loads document dimensions and narrative chunks only. It deliberately does
not create financial facts, ratios, peer benchmarks or anomalies. Those require
reviewed, source-verified statement values.

Run from the repository root:
    python -m src.financial_analysis.build_document_database
"""
from __future__ import annotations

import argparse
import csv
import hashlib
from urllib.parse import urlparse
from datetime import date
from pathlib import Path
from typing import Any

from src.diagnostics.audit_restored_assets import audit_restored_assets
from src.financial_analysis.build_database import initialise_database
from src.rag.load_chunks_to_database import load_chunks_to_database
from src.utils.config import load_configs


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _iso_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def build_document_database(
    repo_root: str | Path | None = None,
    *,
    database_file: str | Path | None = None,
    rebuild: bool = False,
) -> dict[str, Any]:
    configs = load_configs(repo_root)
    root = configs["repo_root"]
    database_path = Path(database_file) if database_file else configs["settings"]["paths"]["database_file"]
    if not database_path.is_absolute():
        database_path = (root / database_path).resolve()
    database_path.parent.mkdir(parents=True, exist_ok=True)
    if database_path.exists() and rebuild:
        database_path.unlink()

    audit = audit_restored_assets(root)
    if audit["status"] == "failed":
        raise RuntimeError(
            "Restored asset audit failed; refusing to build the document database. "
            + "; ".join(audit["errors"])
        )

    manifest = _read_csv(root / "reports" / "source_manifest.csv")
    register = _read_csv(root / "reports" / "source_register.csv")
    register_by_filename = {row.get("filename", ""): row for row in register}
    if len(register_by_filename) != len(register):
        raise ValueError("Duplicate filename in reports/source_register.csv.")
    if len({row.get("document_id") for row in manifest}) != len(manifest):
        raise ValueError("Duplicate document_id in reports/source_manifest.csv.")

    companies_cfg = configs["companies"]["companies"]
    known_tickers = {row["ticker"] for row in companies_cfg}
    unknown_tickers = sorted({row.get("ticker") for row in manifest} - known_tickers)
    if unknown_tickers:
        raise ValueError(f"Source manifest contains unknown company tickers: {unknown_tickers}")
    company_rows = [
        {
            "company_id": row["ticker"],
            "ticker": row["ticker"],
            "legal_name": row["legal_name"],
            "nse_symbol": row.get("nse_symbol"),
            "sector": configs["companies"].get("defaults", {}).get("sector"),
        }
        for row in companies_cfg
    ]

    reporting = configs["settings"]["reporting"]
    fy_rows = []
    for year in range(int(reporting["fy_start"]), int(reporting["fy_end"]) + 1):
        fy_rows.append({
            "financial_year": f"FY{year}",
            "start_date": date(year - 1, 4, 1),
            "end_date": date(year, 3, 31),
        })

    documents = []
    for row in manifest:
        pdf_path = root / "data" / "raw" / "annual_reports" / row["relative_path"]
        if not pdf_path.is_file() or _sha256(pdf_path) != row["sha256"]:
            raise ValueError(f"PDF missing or SHA-256 mismatch: {pdf_path}")
        source = register_by_filename.get(row["filename"], {})
        official_url = (source.get("official_url") or row.get("official_url") or "").strip()
        download_date = _iso_date(
            (source.get("download_date") or row.get("download_date") or "").strip()
        )
        parsed_url = urlparse(official_url)
        direct_pdf_url = (
            parsed_url.scheme in {"http", "https"}
            and bool(parsed_url.netloc)
            and parsed_url.path.lower().endswith(".pdf")
        )
        source_status = (source.get("source_verification_status") or "").strip().lower()
        status = "pending"
        if direct_pdf_url and download_date:
            status = "provided"
        if direct_pdf_url and download_date and source_status in {"verified", "source_verified"}:
            status = "verified"
        documents.append({
            "document_id": row["document_id"],
            "company_id": row["ticker"],
            "financial_year": row["financial_year"],
            "source_file": row["filename"],
            "source_url": official_url if direct_pdf_url else None,
            "sha256": row["sha256"],
            # These are project-scope labels, not a claim that the report-level
            # accounting basis/framework has been manually verified.
            "reporting_basis": reporting["basis"],
            "accounting_framework": reporting["accounting_framework"],
            "printed_unit": None,
            "download_date": download_date,
            "source_verification_status": status,
        })

    con = initialise_database(database_path)
    try:
        existing_documents = {
            row[0]: row[1:]
            for row in con.execute(
                """SELECT document_id, company_id, financial_year, source_file,
                          source_url, sha256, reporting_basis, accounting_framework
                   FROM dim_document"""
            ).fetchall()
        }
        expected_documents = {
            row["document_id"]: (
                row["company_id"], row["financial_year"], row["source_file"],
                row["source_url"], row["sha256"], row["reporting_basis"],
                row["accounting_framework"],
            )
            for row in documents
        }
        conflicts = [
            doc_id for doc_id, values in existing_documents.items()
            if doc_id in expected_documents and tuple(values) != expected_documents[doc_id]
        ]
        if conflicts:
            raise RuntimeError(
                "Existing database contains document metadata that conflicts with the current manifest: "
                + ", ".join(sorted(conflicts))
                + ". Use --rebuild only if replacing this generated database is intended."
            )
        unknown_existing = set(existing_documents) - set(expected_documents)
        if unknown_existing:
            raise RuntimeError(
                "Existing database contains documents outside the restored manifest: "
                + ", ".join(sorted(unknown_existing))
                + ". Use a fresh database or explicitly rebuild after backup."
            )
        con.execute("BEGIN TRANSACTION")
        con.executemany(
            """INSERT OR IGNORE INTO dim_company
               (company_id, ticker, legal_name, nse_symbol, sector)
               VALUES (?, ?, ?, ?, ?)""",
            [(r["company_id"], r["ticker"], r["legal_name"], r["nse_symbol"], r["sector"]) for r in company_rows],
        )
        con.executemany(
            """INSERT OR IGNORE INTO dim_fy (financial_year, start_date, end_date)
               VALUES (?, ?, ?)""",
            [(r["financial_year"], r["start_date"], r["end_date"]) for r in fy_rows],
        )
        con.executemany(
            """INSERT OR IGNORE INTO dim_document
               (document_id, company_id, financial_year, source_file, source_url,
                sha256, reporting_basis, accounting_framework, printed_unit,
                download_date, source_verification_status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [(
                r["document_id"], r["company_id"], r["financial_year"], r["source_file"],
                r["source_url"], r["sha256"], r["reporting_basis"],
                r["accounting_framework"], r["printed_unit"], r["download_date"],
                r["source_verification_status"],
            ) for r in documents],
        )
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()

    loaded_chunks = load_chunks_to_database(root, database_file=database_path)

    con = initialise_database(database_path)
    try:
        counts = {
            table: int(con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            for table in ("dim_company", "dim_fy", "dim_document", "text_chunks", "fact_disclosures", "fact_financials", "fact_ratios")
        }
        pending_sources = int(con.execute(
            "SELECT COUNT(*) FROM dim_document WHERE source_verification_status <> 'verified'"
        ).fetchone()[0])
    finally:
        con.close()

    return {
        "database_file": str(database_path),
        "loaded_chunks": loaded_chunks,
        "table_counts": counts,
        "documents_pending_source_verification": pending_sources,
        "financial_facts_loaded": counts["fact_financials"],
        "financial_ratios_loaded": counts["fact_ratios"],
        "status": "document_database_ready_financial_data_pending",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default=None, help="Optional database path (default: configured finance.duckdb).")
    parser.add_argument(
        "--rebuild", action="store_true",
        help="Delete and recreate only the generated DuckDB file. Back it up first.",
    )
    args = parser.parse_args()
    result = build_document_database(database_file=args.database, rebuild=args.rebuild)
    for key, value in result.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
