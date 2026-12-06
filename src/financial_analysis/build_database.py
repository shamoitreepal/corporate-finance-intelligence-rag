"""Build the provenance-aware DuckDB database from reviewed standardised facts."""
from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import date
from urllib.parse import urlparse
from pathlib import Path
from typing import Iterable

import yaml

from src.financial_analysis.ratio_inputs import build_ratio_inputs
from src.financial_analysis.ratio_engine import calculate_all
from src.benchmarking.peer_benchmark import benchmark_ratios
from src.anomaly_detection.robust_anomaly import detect_anomalies

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_FILE = ROOT / "database" / "schema.sql"
DATABASE_FILE = ROOT / "database" / "finance.duckdb"

ALLOWED_STATUSES = {
    "parsed_unverified", "identity_checked", "hand_verified",
    "manual_override", "failed"
}
PUBLISHABLE_STATUSES = {
    "identity_checked", "hand_verified", "manual_override"
}


def initialise_database(database_file=DATABASE_FILE):
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError(
            "Install duckdb from requirements.txt to build the database."
        ) from exc

    db_path = Path(database_file)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = duckdb.connect(str(db_path))

    try:
        connection.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
    except Exception:
        connection.close()
        raise

    return connection


def seed_dimensions(connection, companies, fiscal_years, line_items, documents):
    connection.execute("BEGIN TRANSACTION")

    try:
        connection.executemany(
            """INSERT INTO dim_company
               (company_id, ticker, legal_name, nse_symbol, sector)
               VALUES (?, ?, ?, ?, ?)""",
            [
                (
                    r["company_id"], r["ticker"], r["legal_name"],
                    r.get("nse_symbol"), r.get("sector")
                )
                for r in companies
            ],
        )

        connection.executemany(
            """INSERT INTO dim_fy
               (financial_year, start_date, end_date)
               VALUES (?, ?, ?)""",
            [
                (r["financial_year"], r["start_date"], r["end_date"])
                for r in fiscal_years
            ],
        )

        connection.executemany(
            """INSERT INTO dim_line_item
               (line_item_id, canonical_name, statement_type, description)
               VALUES (?, ?, ?, ?)""",
            [
                (
                    r["line_item_id"], r["canonical_name"],
                    r["statement_type"], r.get("description")
                )
                for r in line_items
            ],
        )

        connection.executemany(
            """INSERT INTO dim_document
               (document_id, company_id, financial_year, source_file,
                source_url, sha256, reporting_basis,
                accounting_framework, printed_unit, download_date)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                (
                    r["document_id"], r["company_id"],
                    r["financial_year"], r["source_file"],
                    r.get("source_url") or None,
                    r.get("sha256") or None,
                    r["reporting_basis"],
                    r["accounting_framework"],
                    r.get("printed_unit") or None,
                    r.get("download_date") or None,
                )
                for r in documents
            ],
        )

        connection.execute("COMMIT")

    except Exception:
        connection.execute("ROLLBACK")
        raise


def _read_csv(path):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _write_csv(rows, path):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    if not rows:
        target.write_text("", encoding="utf-8")
        return

    fields = list(dict.fromkeys(
        key for row in rows for key in row
    ))

    with target.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=fields, extrasaction="ignore"
        )
        writer.writeheader()
        writer.writerows(rows)


def load_financial_facts(csv_file, database_file=DATABASE_FILE):
    required = {
        "company_id", "financial_year", "line_item_id",
        "value_crore", "value_as_printed", "unit_as_printed",
        "document_id", "pdf_page", "validation_status",
        "approved_for_database",
    }

    rows = _read_csv(csv_file)

    if rows and not required.issubset(rows[0]):
        raise ValueError(
            f"CSV missing required columns: {sorted(required - set(rows[0]))}"
        )

    prepared = []

    for line_no, row in enumerate(rows, start=2):

        if str(row.get("approved_for_database", "")).strip().lower() not in {
            "1", "true", "yes", "y"
        }:
            raise ValueError(
                f"CSV row {line_no} is not explicitly reviewer-approved."
            )

        if row["validation_status"] not in PUBLISHABLE_STATUSES:
            raise ValueError(
                f"CSV row {line_no} has non-publishable status "
                f"{row['validation_status']!r}."
            )

        if not row.get("unit_as_printed", "").strip():
            raise ValueError(f"Missing printed unit on CSV row {line_no}")

        if not row.get("source_file", row.get("document_id")):
            raise ValueError(f"Missing document provenance on CSV row {line_no}")

        if not row.get("pdf_page"):
            raise ValueError(f"Missing PDF page on CSV row {line_no}")

        prepared.append((
            row["company_id"],
            row["financial_year"],
            row["line_item_id"],
            float(row["value_crore"]) if row["value_crore"] not in ("", None) else None,
            float(row["value_as_printed"]) if row["value_as_printed"] not in ("", None) else None,
            row["unit_as_printed"],
            row["document_id"],
            int(row["pdf_page"]),
            row.get("printed_page") or None,
            row["validation_status"],
            row.get("missing_reason") or None,
            str(row.get("restated", "false")).lower() in {"1", "true", "yes"},
            str(row.get("one_off", "false")).lower() in {"1", "true", "yes"},
            str(row.get("sign_adjusted", "false")).lower() in {"1", "true", "yes"},
            row.get("one_off_treatment") or "none",
            float(row["original_value_as_parsed"])
            if row.get("original_value_as_parsed") not in ("", None) else None,
            row.get("override_reason") or None,
            row.get("override_reviewer") or None,
        ))

    con = initialise_database(database_file)

    try:
        con.execute("BEGIN TRANSACTION")

        if prepared:
            con.executemany(
                """INSERT INTO fact_financials
                   (company_id, financial_year, line_item_id,
                    value_crore, value_as_printed, unit_as_printed,
                    document_id, pdf_page, printed_page,
                    validation_status, missing_reason, restated,
                    one_off, sign_adjusted, one_off_treatment,
                    original_value_as_parsed, override_reason,
                    override_reviewer)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                prepared,
            )

        con.execute("COMMIT")

    except Exception:
        con.execute("ROLLBACK")
        raise

    finally:
        con.close()

    return len(prepared)


def prepare_restatement_rows(rows, tolerance_crore=0.0):
    if tolerance_crore < 0:
        raise ValueError("tolerance_crore cannot be negative")

    rows = list(rows)

    primary = {
        (r["company"], r["financial_year"], r["line_item"]): r
        for r in rows
        if r.get("fact_role", "primary") == "primary"
        and r.get("validation_status") in ALLOWED_STATUSES
    }

    prepared, unresolved = [], []

    for comparative in rows:

        if comparative.get("fact_role", "primary") != "comparative":
            continue

        key = (
            comparative["company"],
            comparative["financial_year"],
            comparative["line_item"],
        )

        if comparative.get("validation_status") not in ALLOWED_STATUSES:
            unresolved.append({
                "company": key[0],
                "financial_year": key[1],
                "line_item": key[2],
                "comparative_document_id": comparative.get("document_id"),
                "reason": "comparative_fact_not_validated",
            })
            continue

        original = primary.get(key)

        if original is None:
            unresolved.append({
                "company": key[0],
                "financial_year": key[1],
                "line_item": key[2],
                "comparative_document_id": comparative["document_id"],
                "reason": "original_primary_fact_not_found",
            })
            continue

        original_value = float(original["value_crore"])
        comparative_value = float(comparative["value_crore"])
        difference = comparative_value - original_value

        prepared.append((
            key[0], key[1], key[2],
            original_value, comparative_value, difference,
            abs(difference) > tolerance_crore,
            original["document_id"],
            comparative["document_id"],
            int(original["pdf_page"]),
            int(comparative["pdf_page"]),
        ))

    return prepared, unresolved


def load_restatements(rows, database_file=DATABASE_FILE, tolerance_crore=0.0):
    prepared, unresolved = prepare_restatement_rows(
        rows, tolerance_crore
    )

    con = initialise_database(database_file)

    try:
        if prepared:
            con.executemany(
                """INSERT INTO fact_restatements
                   (company_id, financial_year, line_item_id,
                    original_value_crore, comparative_value_crore,
                    difference_crore, restated_flag,
                    original_document_id, comparative_document_id,
                    original_pdf_page, comparative_pdf_page)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                prepared,
            )
    finally:
        con.close()

    return {
        "restatements_loaded": len(prepared),
        "unresolved_comparatives": unresolved,
    }


def seed_metric_dimension(rows, database_file=DATABASE_FILE):
    metrics = {}

    for row in rows:
        metric = row["metric"]
        candidate = (
            metric, metric, row["unit"],
            row.get("formula_version", "1.0.0"), None
        )

        if metric in metrics and metrics[metric] != candidate:
            raise ValueError(f"Conflicting metric metadata for {metric}.")

        metrics[metric] = candidate

    con = initialise_database(database_file)

    try:
        if metrics:
            con.executemany(
                """INSERT INTO dim_metric
                   (metric_id, metric_name, unit, formula_version, description)
                   VALUES (?, ?, ?, ?, ?)""",
                list(metrics.values()),
            )
    finally:
        con.close()

    return len(metrics)


def load_ratio_results(rows, database_file=DATABASE_FILE):
    prepared, prepared_inputs = [], []

    for row in rows:
        status = row.get("validation_status", "parsed_unverified")

        if status not in ALLOWED_STATUSES:
            raise ValueError(f"Invalid ratio validation status: {status!r}")

        prepared.append((
            row["company_id"],
            row["financial_year"],
            row["metric"],
            None if row.get("value") is None else float(row["value"]),
            row["unit"],
            row.get("formula_version", "1.0.0"),
            row.get("missing_reason"),
            status,
            bool(row.get("one_off", False)),
        ))

        for input_name, source in (row.get("input_provenance") or {}).items():
            if isinstance(source, dict):
                prepared_inputs.append((
                    row["company_id"],
                    row["financial_year"],
                    row["metric"],
                    input_name,
                    source.get("value"),
                    source.get("document_id"),
                    source.get("pdf_page"),
                ))

    con = initialise_database(database_file)

    try:
        con.execute("BEGIN TRANSACTION")

        if prepared:
            con.executemany(
                """INSERT INTO fact_ratios
                   (company_id, financial_year, metric, value, unit,
                    formula_version, missing_reason, validation_status,
                    one_off_flag_present)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                prepared,
            )

        if prepared_inputs:
            con.executemany(
                """INSERT INTO fact_ratio_inputs
                   (company_id, financial_year, metric, input_name,
                    input_value, document_id, pdf_page)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                prepared_inputs,
            )

        con.execute("COMMIT")

    except Exception:
        con.execute("ROLLBACK")
        raise

    finally:
        con.close()

    return len(prepared)


def load_benchmark_results(rows, database_file=DATABASE_FILE):
    prepared = [
        (
            row["company_id"], row["financial_year"], row["metric"],
            float(row["value"]), row.get("unit"),
            int(row["peer_count"]), row.get("peer_median"),
            row.get("deviation_from_median"), row.get("peer_rank"),
            row.get("rank_direction"), row.get("peer_z_score"),
            row.get("comparability_warning"),
        )
        for row in rows
    ]

    con = initialise_database(database_file)

    try:
        if prepared:
            con.executemany(
                """INSERT INTO fact_benchmarks
                   (company_id, financial_year, metric, value, unit,
                    peer_count, peer_median, deviation_from_median,
                    peer_rank, rank_direction, peer_z_score,
                    comparability_warning)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                prepared,
            )
    finally:
        con.close()

    return len(prepared)


def load_anomaly_results(rows, database_file=DATABASE_FILE):
    prepared = [
        (
            row["company_id"], row["financial_year"], row["metric"],
            row.get("observed"), row.get("unit"),
            row.get("historical_baseline"), row.get("peer_median"),
            row.get("peer_deviation"), row.get("peer_robust_z"),
            row["method"], row.get("historical_robust_z"),
            bool(row.get("historical_flag") or row.get("peer_flag")),
            row.get("historical_missing_reason") or row.get("peer_missing_reason"),
            row.get("source_file"),
            json.dumps(row.get("source_pages") or []),
            row.get("interpretation"),
        )
        for row in rows
    ]

    con = initialise_database(database_file)

    try:
        if prepared:
            con.executemany(
                """INSERT INTO fact_anomalies
                   (company_id, financial_year, metric, observed, unit,
                    baseline, peer_median, peer_deviation, peer_z_score,
                    method, score, flagged, missing_reason, source_file,
                    source_pages, evidence_text)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                prepared,
            )
    finally:
        con.close()

    return len(prepared)


def build_database_from_standardised_csv(
    input_csv,
    *,
    database_file=DATABASE_FILE,
    repo_root=ROOT,
    rebuild=False,
):
    root = Path(repo_root).resolve()
    input_path = Path(input_csv)

    if not input_path.is_absolute():
        input_path = root / input_path

    rows = _read_csv(input_path)

    if not rows:
        raise ValueError(f"No standardised facts found in {input_path}.")

    required = {
        "company", "financial_year", "line_item", "statement_type",
        "value_crore", "value_as_printed", "unit_as_printed",
        "source_file", "document_id", "pdf_page", "reporting_basis",
        "accounting_framework", "validation_status",
        "approved_for_database",
    }

    if not required.issubset(rows[0]):
        raise ValueError(
            f"Standardised facts missing fields: {sorted(required - set(rows[0]))}"
        )

    approved_rows = [
        r for r in rows
        if str(r.get("approved_for_database", "")).strip().lower()
        in {"1", "true", "yes", "y"}
    ]

    if not approved_rows:
        raise ValueError(
            "No facts are explicitly reviewer-approved. "
            "No database was changed."
        )

    rejected_rows = len(rows) - len(approved_rows)
    rows = approved_rows

    db_path = Path(database_file)

    if not db_path.is_absolute():
        db_path = root / db_path

    if db_path.exists():
        if not rebuild:
            raise FileExistsError(
                f"Database already exists: {db_path}. "
                "Use rebuild=True only when you intend a fresh rebuild."
            )
        db_path.unlink()

    with (root / "configs/companies.yaml").open("r", encoding="utf-8") as f:
        company_config = yaml.safe_load(f)

    with (root / "configs/settings.yaml").open("r", encoding="utf-8") as f:
        settings_config = yaml.safe_load(f)

    company_lookup = {
        c["ticker"]: c for c in company_config["companies"]
    }

    tickers = sorted({row["company"] for row in rows})
    unknown = set(tickers) - set(company_lookup)

    if unknown:
        raise ValueError(
            f"Facts contain companies absent from companies.yaml: {sorted(unknown)}"
        )

    companies = [
        {
            "company_id": ticker,
            "ticker": ticker,
            "legal_name": company_lookup[ticker]["legal_name"],
            "nse_symbol": company_lookup[ticker].get("nse_symbol"),
            "sector": company_config.get("defaults", {}).get("sector"),
        }
        for ticker in sorted(company_lookup)
    ]

    manifest_path = root / "reports" / "source_manifest.csv"

    if not manifest_path.exists():
        raise FileNotFoundError(
            "reports/source_manifest.csv is required."
        )

    manifest_rows = _read_csv(manifest_path)

    manifest_by_id = {
        item.get("document_id"): item
        for item in manifest_rows
        if item.get("document_id")
    }

    if len(manifest_by_id) != len([
        item for item in manifest_rows if item.get("document_id")
    ]):
        raise ValueError(
            "Duplicate document_id in reports/source_manifest.csv."
        )

    reporting = settings_config["reporting"]

    years = sorted(
        {
            f"FY{year}"
            for year in range(
                int(reporting["fy_start"]),
                int(reporting["fy_end"]) + 1
            )
        }
        | {row["financial_year"] for row in rows}
        | {
            item["financial_year"]
            for item in manifest_rows
            if item.get("financial_year")
        }
    )

    fiscal_years = []

    for fy in years:
        if not fy.startswith("FY") or not fy[2:].isdigit():
            raise ValueError(f"Invalid financial year: {fy}")

        end_year = int(fy[2:])

        fiscal_years.append({
            "financial_year": fy,
            "start_date": f"{end_year-1}-04-01",
            "end_date": f"{end_year}-03-31",
        })

    line_items_by_name = {}
    documents_by_id = {}

    for row in rows:
        item = row["line_item"]
        statement = row["statement_type"]

        if (
            item in line_items_by_name
            and line_items_by_name[item]["statement_type"] != statement
        ):
            raise ValueError(
                f"Line item {item} has conflicting statement types."
            )

        line_items_by_name[item] = {
            "line_item_id": item,
            "canonical_name": item,
            "statement_type": statement,
            "description": None,
        }

        doc_id = row["document_id"]
        manifest = manifest_by_id.get(doc_id)

        if manifest is None:
            raise ValueError(
                f"Document ID {doc_id} is missing from source manifest."
            )

        manifest_ticker = (manifest.get("ticker") or "").strip()
        document_fy = (manifest.get("financial_year") or "").strip()

        if manifest_ticker != row["company"]:
            raise ValueError(
                f"Source manifest company mismatch for {doc_id}."
            )

        if not document_fy.startswith("FY") or not document_fy[2:].isdigit():
            raise ValueError(
                f"Document {doc_id} has no valid report financial year."
            )

        official_url = (manifest.get("official_url") or "").strip()
        download_date = (manifest.get("download_date") or "").strip()
        sha256 = (manifest.get("sha256") or "").strip().lower()

        # Official URL and download date are optional.
        # If supplied, validate them; never invent missing values.
        if official_url:
            parsed_url = urlparse(official_url)

            if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
                raise ValueError(
                    f"Document {doc_id} has an invalid official URL."
                )

        if download_date:
            try:
                date.fromisoformat(download_date)
            except ValueError as exc:
                raise ValueError(
                    f"Document {doc_id} has an invalid ISO download_date."
                ) from exc

        # Locally verified PDF SHA-256 remains mandatory.
        if not re.fullmatch(r"[0-9a-f]{64}", sha256):
            raise ValueError(
                f"Document {doc_id} has an invalid SHA-256 hash."
            )

        if manifest.get("filename") != row["source_file"]:
            raise ValueError(
                f"Source filename mismatch for {doc_id}."
            )

        metadata = {
            "document_id": doc_id,
            "company_id": manifest_ticker,
            "financial_year": document_fy,
            "source_file": row["source_file"],
            "source_url": official_url,
            "sha256": sha256,
            "reporting_basis": row["reporting_basis"],
            "accounting_framework": row["accounting_framework"],
            "printed_unit": None,
            "download_date": download_date,
        }

        if (
            doc_id in documents_by_id
            and documents_by_id[doc_id] != metadata
        ):
            raise ValueError(
                f"Conflicting document metadata for {doc_id}."
            )

        documents_by_id[doc_id] = metadata

    con = initialise_database(db_path)

    try:
        seed_dimensions(
            con,
            companies,
            fiscal_years,
            list(line_items_by_name.values()),
            list(documents_by_id.values()),
        )
    finally:
        con.close()

    facts_for_db = []

    for row in rows:
        if row.get("fact_role", "primary") != "primary":
            continue

        facts_for_db.append({
            **row,
            "company_id": row["company"],
            "line_item_id": row["line_item"],
        })

    facts_csv = root / "data/interim/database_load_facts.csv"
    _write_csv(facts_for_db, facts_csv)

    fact_count = load_financial_facts(facts_csv, db_path)
    restatement_result = load_restatements(rows, db_path)

    ratio_inputs = build_ratio_inputs(rows)
    ratio_results = calculate_all(ratio_inputs)

    ratio_results = [
        {**row, "company_id": row["company"]}
        for row in ratio_results
    ]

    metric_count = seed_metric_dimension(ratio_results, db_path)
    ratio_count = load_ratio_results(ratio_results, db_path)

    benchmark_rows = benchmark_ratios(ratio_results)

    benchmark_rows = [
        {**row, "company_id": row["company"]}
        for row in benchmark_rows
    ]

    benchmark_count = load_benchmark_results(
        benchmark_rows, db_path
    )

    anomaly_input = []

    for row in ratio_inputs:

        if row.get("validation_status") not in PUBLISHABLE_STATUSES:
            continue

        series = {
            "revenue": row.get("revenue"),
            "receivables": row.get("trade_receivables"),
            "operating_expenses": (
                None
                if row.get("total_expenses") is None
                or row.get("finance_costs") is None
                else row["total_expenses"] - row["finance_costs"]
            ),
            "debt": row.get("total_debt"),
            "cash_flow": row.get("operating_cash_flow"),
            "capex": (
                None
                if row.get("purchase_ppe") is None
                or row.get("purchase_intangibles") is None
                else row["purchase_ppe"] + row["purchase_intangibles"]
            ),
        }

        for metric, value in series.items():
            if value is not None:
                anomaly_input.append({
                    "company": row["company"],
                    "financial_year": row["financial_year"],
                    "metric": metric,
                    "value": value,
                    "unit": "INR crore",
                    "validation_status": row["validation_status"],
                    "source_file": row.get("source_file"),
                    "source_pages": row.get("pdf_pages", []),
                })

    anomaly_rows = detect_anomalies(anomaly_input)

    anomaly_rows = [
        {**row, "company_id": row["company"]}
        for row in anomaly_rows
    ]

    anomaly_count = load_anomaly_results(anomaly_rows, db_path)

    _write_csv(
        ratio_results,
        root / "data/processed/financial_ratios_long.csv"
    )

    _write_csv(
        benchmark_rows,
        root / "data/processed/financial_benchmarks.csv"
    )

    _write_csv(
        anomaly_rows,
        root / "data/processed/financial_anomalies.csv"
    )

    return {
        "database": str(db_path),
        "financial_facts_loaded": fact_count,
        "unapproved_candidate_rows_excluded": rejected_rows,
        **restatement_result,
        "metrics_seeded": metric_count,
        "ratios_loaded": ratio_count,
        "benchmarks_loaded": benchmark_count,
        "anomaly_signals_loaded": anomaly_count,
        "company_years": len(ratio_inputs),
        "companies": tickers,
        "financial_years": years,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "--input",
        default="data/processed/standardised_financial_facts.csv"
    )

    parser.add_argument(
        "--database",
        default=str(DATABASE_FILE)
    )

    parser.add_argument(
        "--rebuild",
        action="store_true"
    )

    args = parser.parse_args()

    result = build_database_from_standardised_csv(
        args.input,
        database_file=args.database,
        rebuild=args.rebuild,
    )

    print(result)


if __name__ == "__main__":
    main()