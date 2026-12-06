
"""Phase 4: atomically build the DuckDB candidate-and-evidence database.

Phase 2/3 facts are loaded into staging tables only.
Published financial facts remain empty until explicit reviewer approval.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]

COMPANY_ALIASES = {
    "Tech_Mahindra": "TECHM",
    "Tech Mahindra": "TECHM",
    "HCLTECH": "HCLT",
}


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _number(value: Any) -> float | None:
    if value in (None, ""):
        return None
    return float(value)


def _int_or_none(value: Any) -> int | None:
    if value in (None, ""):
        return None
    return int(value)


def _fy_dates(fy: str) -> tuple[str, str]:
    if not re.fullmatch(r"FY\d{4}", fy):
        raise ValueError(f"Invalid financial year: {fy!r}")

    end_year = int(fy[2:])
    return f"{end_year - 1}-04-01", f"{end_year}-03-31"


def build_candidate_database(
    *,
    repo_root: Path = ROOT,
    database_path: Path | None = None,
    replace_existing: bool = False,
) -> dict[str, Any]:

    root = Path(repo_root).resolve()

    db_path = (
        Path(database_path)
        if database_path
        else root / "database" / "finance.duckdb"
    )

    if not db_path.is_absolute():
        db_path = root / db_path

    db_path.parent.mkdir(parents=True, exist_ok=True)

    if db_path.exists() and not replace_existing:
        raise FileExistsError(
            f"{db_path} already exists. No changes made. "
            "Use --replace only if you explicitly want an atomic rebuild."
        )

    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError(
            "DuckDB is required. Install the project's requirements.txt first."
        ) from exc

    reports = root / "reports"
    processed = root / "data" / "processed"

    candidates = _read_csv(
        processed / "standardised_financial_fact_candidates.csv"
    )
    checks = _read_csv(
        reports / "phase3_statement_identity_checks.csv"
    )
    missing = _read_csv(
        reports / "phase3_missing_fact_candidates.csv"
    )
    restatements = _read_csv(
        reports / "phase3_restatement_candidates.csv"
    )
    manifest = _read_csv(
        reports / "source_manifest.csv"
    )

    if not candidates:
        raise ValueError("No Phase 3 candidate facts found.")

    if not manifest:
        raise ValueError("Source manifest is empty.")

    with (root / "configs" / "companies.yaml").open(
        "r", encoding="utf-8"
    ) as handle:
        company_cfg = yaml.safe_load(handle)

    with (root / "configs" / "line_item_map.yaml").open(
        "r", encoding="utf-8"
    ) as handle:
        line_map = yaml.safe_load(handle)

    companies_cfg = company_cfg["companies"]

    company_by_ticker = {
        item["ticker"]: item for item in companies_cfg
    }

    if len(company_by_ticker) != len(companies_cfg):
        raise ValueError("Duplicate project ticker in companies.yaml.")

    manifest_by_id: dict[str, dict[str, str]] = {}
    document_by_company_year: dict[tuple[str, str], str] = {}

    for doc in manifest:

        doc_id = doc["document_id"]
        ticker = COMPANY_ALIASES.get(
            doc["ticker"], doc["ticker"]
        )

        if doc_id in manifest_by_id:
            raise ValueError(
                f"Duplicate document_id in source manifest: {doc_id}"
            )

        if ticker not in company_by_ticker:
            raise ValueError(
                f"Manifest contains unknown project ticker: {ticker}"
            )

        if not re.fullmatch(
            r"[0-9a-fA-F]{64}", doc.get("sha256", "")
        ):
            raise ValueError(
                f"Invalid/missing SHA-256 in manifest for {doc_id}"
            )

        if not doc.get("filename"):
            raise ValueError(
                f"Missing filename in source manifest for {doc_id}"
            )

        manifest_by_id[doc_id] = {
            **doc,
            "ticker": ticker,
        }

        key = (ticker, doc["financial_year"])

        if key in document_by_company_year:
            raise ValueError(
                f"Multiple source documents for {key}; resolve before loading."
            )

        document_by_company_year[key] = doc_id

    # Validate candidate-to-manifest relationships before database creation.
    for row in candidates:

        doc = manifest_by_id.get(row["document_id"])

        if doc is None:
            raise ValueError(
                f"Candidate references unknown document: {row['document_id']}"
            )

        candidate_company = COMPANY_ALIASES.get(
            row["company"], row["company"]
        )

        if candidate_company != doc["ticker"]:
            raise ValueError(
                f"Candidate company/document mismatch: {row['fact_id']}"
            )

        if row["source_file"] != doc["filename"]:
            raise ValueError(
                f"Candidate filename/document mismatch: {row['fact_id']}"
            )

        if row["source_fy"] != doc["financial_year"]:
            raise ValueError(
                f"Candidate source FY/document mismatch: {row['fact_id']}"
            )

        if (
            row["approval_status"] != "unreviewed"
            or row["approved_for_database"].lower() != "false"
        ):
            raise ValueError(
                f"Candidate {row['fact_id']} has an unexpected approval state; "
                "candidate-only database refuses to publish it."
            )

    # Resolve canonical item -> statement.
    item_statement: dict[str, str] = {}

    for statement, items in line_map.items():
        for item in items:

            if (
                item in item_statement
                and item_statement[item] != statement
            ):
                raise ValueError(
                    f"Canonical item appears under multiple statements: {item}"
                )

            item_statement[item] = statement

    candidate_items = {
        row["line_item"] for row in candidates
    }

    unmapped = candidate_items - set(item_statement)

    if unmapped:
        raise ValueError(
            "line_item_map.yaml is missing canonical items: "
            f"{sorted(unmapped)}"
        )

    for row in candidates:

        if item_statement[row["line_item"]] != row["statement_type"]:
            raise ValueError(
                f"Line-item statement mapping mismatch: {row['fact_id']}"
            )

    years = sorted(
        {row["financial_year"] for row in candidates}
        | {doc["financial_year"] for doc in manifest}
    )

    for fy in years:
        _fy_dates(fy)

    schema_path = root / "database" / "schema.sql"
    extra_schema_path = (
        root / "database" / "phase3_candidate_schema.sql"
    )

    if not schema_path.exists() or not extra_schema_path.exists():
        raise FileNotFoundError(
            "Both database/schema.sql and "
            "database/phase3_candidate_schema.sql are required."
        )

    # --------------------------------------------------------
    # FIXED TEMPORARY DATABASE CREATION
    # --------------------------------------------------------
    # mkstemp creates an empty file. DuckDB must create its own
    # database file, so close and remove that placeholder first.

    fd, temp_name = tempfile.mkstemp(
        prefix=f".{db_path.stem}_build_",
        suffix=".duckdb",
        dir=str(db_path.parent),
    )

    os.close(fd)

    temp_path = Path(temp_name)
    temp_path.unlink()

    try:

        con = duckdb.connect(str(temp_path))

        try:

            con.execute(
                schema_path.read_text(encoding="utf-8")
            )

            con.execute(
                extra_schema_path.read_text(encoding="utf-8")
            )

            con.execute("BEGIN TRANSACTION")

            # Company dimension
            company_rows = []

            for ticker, item in company_by_ticker.items():

                company_rows.append((
                    ticker,
                    ticker,
                    item["legal_name"],
                    item.get("nse_symbol"),
                    company_cfg.get("defaults", {}).get("sector"),
                ))

            con.executemany(
                """
                INSERT INTO dim_company
                (company_id, ticker, legal_name, nse_symbol, sector)
                VALUES (?, ?, ?, ?, ?)
                """,
                company_rows,
            )

            # Financial-year dimension
            fy_rows = []

            for fy in years:
                start, end = _fy_dates(fy)
                fy_rows.append((fy, start, end))

            con.executemany(
                """
                INSERT INTO dim_fy
                (financial_year, start_date, end_date)
                VALUES (?, ?, ?)
                """,
                fy_rows,
            )

            # Line-item dimension
            line_item_rows = sorted({
                (
                    row["line_item"],
                    row["line_item"],
                    row["statement_type"],
                    None,
                )
                for row in candidates
            })

            con.executemany(
                """
                INSERT INTO dim_line_item
                (line_item_id, canonical_name, statement_type, description)
                VALUES (?, ?, ?, ?)
                """,
                line_item_rows,
            )

            # Document dimension
            document_rows = []

            for doc in manifest:

                ticker = COMPANY_ALIASES.get(
                    doc["ticker"], doc["ticker"]
                )

                document_rows.append((
                    doc["document_id"],
                    ticker,
                    doc["financial_year"],
                    doc["filename"],
                    doc.get("official_url") or None,
                    doc["sha256"].lower(),
                    "consolidated",
                    "Ind AS",
                    None,
                    None,
                    "pending",
                ))

            con.executemany(
                """
                INSERT INTO dim_document
                (
                    document_id, company_id, financial_year,
                    source_file, source_url, sha256,
                    reporting_basis, accounting_framework,
                    printed_unit, download_date,
                    source_verification_status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                document_rows,
            )

            # Candidate fact staging table
            candidate_values = []

            for row in candidates:

                candidate_values.append((
                    row["fact_id"],
                    COMPANY_ALIASES.get(
                        row["company"], row["company"]
                    ),
                    row["financial_year"],
                    row["source_fy"],
                    row["fact_role"],
                    row["statement_type"],
                    row["line_item"],
                    row.get("component") or None,
                    row.get("matched_label") or None,
                    _number(row.get("value_as_printed")),
                    row["value_kind"],
                    row["unit_scale"],
                    _number(
                        row.get("value_crore_as_printed_candidate")
                    ),
                    _number(row.get("value_crore_candidate")),
                    str(
                        row.get("sign_adjusted_candidate", "false")
                    ).lower() in {"true", "1", "yes"},
                    row["currency_marker"],
                    row["currency_status"],
                    row.get("unit_evidence") or None,
                    row["unit_status"],
                    row.get("flags") or None,
                    row["confidence"],
                    row["crossyear_status"],
                    row["automated_review_status"],
                    row.get("review_reasons") or None,
                    row["validation_status"],
                    row["approval_status"],
                    False,
                    row["document_id"],
                    row["source_file"],
                    int(row["pdf_page"]),
                    row.get("printed_page") or None,
                ))

            con.executemany(
                """
                INSERT INTO fact_candidate_values
                (
                    fact_id, company_id, financial_year, source_fy,
                    fact_role, statement_type, line_item_id,
                    component, matched_label, value_as_printed,
                    value_kind, unit_scale,
                    value_crore_as_printed_candidate,
                    value_crore_candidate, sign_adjusted_candidate,
                    currency_marker, currency_status,
                    unit_evidence, unit_status, flags, confidence,
                    crossyear_status, automated_review_status,
                    review_reasons, validation_status, approval_status,
                    approved_for_database, document_id, source_file,
                    pdf_page, printed_page
                )
                VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                )
                """,
                candidate_values,
            )

            # Accounting identity checks
            if checks:

                con.executemany(
                    """
                    INSERT INTO fact_validation_checks
                    (
                        company_id, financial_year, statement_type,
                        check_name, check_status, detail
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            COMPANY_ALIASES.get(
                                row["company"], row["company"]
                            ),
                            row["financial_year"],
                            row["statement_type"],
                            row["check_name"],
                            row["check_status"],
                            row["detail"],
                        )
                        for row in checks
                    ],
                )

            # Missing fact candidates
            if missing:

                con.executemany(
                    """
                    INSERT INTO fact_missing_items
                    (
                        company_id, financial_year, statement_type,
                        document_id, line_item_id,
                        missing_reason, approval_status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            COMPANY_ALIASES.get(
                                row["company"], row["company"]
                            ),
                            row["financial_year"],
                            row["statement_type"],
                            row["document_id"],
                            row["line_item"],
                            row["missing_reason"],
                            row["approval_status"],
                        )
                        for row in missing
                    ],
                )

            # Restatement candidates
            if restatements:

                restatement_values = []

                for row in restatements:

                    ticker = COMPANY_ALIASES.get(
                        row["company"], row["company"]
                    )

                    primary_doc = (
                        document_by_company_year.get((
                            ticker,
                            row["primary_source_fy"],
                        ))
                        if row["primary_source_fy"]
                        else None
                    )

                    comparative_doc = (
                        document_by_company_year.get((
                            ticker,
                            row["comparative_source_fy"],
                        ))
                        if row["comparative_source_fy"]
                        else None
                    )

                    restatement_values.append((
                        ticker,
                        row["financial_year"],
                        row["statement_type"],
                        row["line_item"],
                        row.get("component") or None,
                        row["crossyear_status"],
                        _number(row.get("primary_value_as_printed")),
                        _number(row.get("comparative_value_as_printed")),
                        row.get("primary_source_fy") or None,
                        row.get("comparative_source_fy") or None,
                        primary_doc,
                        comparative_doc,
                        _int_or_none(row.get("primary_pdf_page")),
                        _int_or_none(row.get("comparative_pdf_page")),
                        row.get("primary_flags") or None,
                        row["resolution_status"],
                    ))

                con.executemany(
                    """
                    INSERT INTO fact_restatement_candidates
                    (
                        company_id, financial_year, statement_type,
                        line_item_id, component, crossyear_status,
                        primary_value_as_printed,
                        comparative_value_as_printed,
                        primary_source_fy, comparative_source_fy,
                        primary_document_id, comparative_document_id,
                        primary_pdf_page, comparative_pdf_page,
                        primary_flags, resolution_status
                    )
                    VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                    )
                    """,
                    restatement_values,
                )

            # Candidate-only build: no unapproved facts are published.
            con.execute("COMMIT")

            counts = {
                "companies": con.execute(
                    "SELECT COUNT(*) FROM dim_company"
                ).fetchone()[0],

                "financial_years": con.execute(
                    "SELECT COUNT(*) FROM dim_fy"
                ).fetchone()[0],

                "documents": con.execute(
                    "SELECT COUNT(*) FROM dim_document"
                ).fetchone()[0],

                "line_items": con.execute(
                    "SELECT COUNT(*) FROM dim_line_item"
                ).fetchone()[0],

                "candidate_facts": con.execute(
                    "SELECT COUNT(*) FROM fact_candidate_values"
                ).fetchone()[0],

                "validation_checks": con.execute(
                    "SELECT COUNT(*) FROM fact_validation_checks"
                ).fetchone()[0],

                "missing_item_candidates": con.execute(
                    "SELECT COUNT(*) FROM fact_missing_items"
                ).fetchone()[0],

                "restatement_candidates": con.execute(
                    "SELECT COUNT(*) FROM fact_restatement_candidates"
                ).fetchone()[0],

                "approved_financial_facts": con.execute(
                    "SELECT COUNT(*) FROM fact_financials"
                ).fetchone()[0],

                "published_ratios": con.execute(
                    "SELECT COUNT(*) FROM fact_ratios"
                ).fetchone()[0],
            }

            if counts["candidate_facts"] != len(candidates):
                raise RuntimeError(
                    "Candidate fact row-count verification failed."
                )

            if counts["approved_financial_facts"] != 0:
                raise RuntimeError(
                    "Unexpected published facts in candidate-only database."
                )

        except Exception:

            try:
                con.execute("ROLLBACK")
            except Exception:
                pass

            raise

        finally:
            con.close()

        # Publish only after the complete temporary database succeeds.
        if db_path.exists() and not replace_existing:
            raise FileExistsError(
                f"{db_path} appeared during build; refusing to overwrite."
            )

        os.replace(temp_path, db_path)

        result = {
            "database": str(db_path),
            "database_mode": "candidate_staging_only",
            **counts,
            "note": (
                "All Phase 2 facts remain unreviewed. Candidate facts and "
                "checks are stored in staging tables; published financial "
                "facts and ratios remain empty."
            ),
        }

        summary_path = (
            root / "reports" / "phase4_database_build_summary.json"
        )

        summary_path.write_text(
            json.dumps(result, indent=2),
            encoding="utf-8",
        )

        return result

    except Exception:

        if temp_path.exists():
            temp_path.unlink()

        raise


def main() -> None:

    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "--database",
        type=Path,
        default=ROOT / "database" / "finance.duckdb",
    )

    parser.add_argument(
        "--replace",
        action="store_true",
        help=(
            "Atomically replace an existing database after "
            "a successful full rebuild."
        ),
    )

    args = parser.parse_args()

    result = build_candidate_database(
        repo_root=ROOT,
        database_path=args.database,
        replace_existing=args.replace,
    )

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
