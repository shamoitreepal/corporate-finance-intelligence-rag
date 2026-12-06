"""Read-only DuckDB access shared by Streamlit pages."""
from __future__ import annotations

from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATABASE_FILE = ROOT / "database" / "finance.duckdb"
COMPANIES = ["TCS", "INFY", "WIPRO", "HCLT", "TECHM"]
YEARS = [f"FY{year}" for year in range(2022, 2027)]


def database_rows(query: str, parameters: list[Any] | tuple[Any, ...] | None = None):
    """Run a read-only, parameterised query. Return None when DB/driver is absent."""
    if not DATABASE_FILE.exists():
        return None
    try:
        import duckdb
    except ImportError:
        return None
    connection = duckdb.connect(str(DATABASE_FILE), read_only=True)
    try:
        return connection.execute(query, parameters or []).fetchdf()
    finally:
        connection.close()


def company_options() -> list[str]:
    rows = database_rows("SELECT ticker FROM dim_company ORDER BY ticker")
    return COMPANIES if rows is None or rows.empty else rows["ticker"].tolist()


def financial_facts(company: str | None = None, financial_year: str | None = None):
    clauses = ["f.validation_status IN ('identity_checked','hand_verified','manual_override')"]
    params = []
    if company:
        clauses.append("c.ticker = ?")
        params.append(company)
    if financial_year:
        clauses.append("f.financial_year = ?")
        params.append(financial_year)
    return database_rows(f"""
        SELECT c.ticker AS company, f.financial_year,
               li.statement_type, li.canonical_name AS line_item,
               f.value_crore, f.value_as_printed, f.unit_as_printed,
               f.pdf_page, f.printed_page, d.source_file, d.source_url,
               f.validation_status
        FROM fact_financials f
        JOIN dim_company c ON c.company_id=f.company_id
        JOIN dim_line_item li ON li.line_item_id=f.line_item_id
        JOIN dim_document d ON d.document_id=f.document_id
        WHERE {' AND '.join(clauses)}
        ORDER BY f.financial_year, li.statement_type, li.canonical_name
    """, params)


def ratio_facts(company: str | None = None, financial_year: str | None = None):
    clauses = ["r.validation_status IN ('identity_checked','hand_verified','manual_override')"]
    params = []
    if company:
        clauses.append("c.ticker = ?")
        params.append(company)
    if financial_year:
        clauses.append("r.financial_year = ?")
        params.append(financial_year)
    return database_rows(f"""
        SELECT c.ticker AS company, r.financial_year, r.metric, r.value,
               r.unit, r.formula_version, r.missing_reason, r.validation_status,
               r.one_off_flag_present
        FROM fact_ratios r JOIN dim_company c ON c.company_id=r.company_id
        WHERE {' AND '.join(clauses)}
        ORDER BY r.financial_year, r.metric
    """, params)


def benchmark_facts(financial_year: str, metric: str):
    return database_rows("""
        SELECT c.ticker AS company, b.financial_year, b.metric, b.value, b.unit,
               b.peer_count, b.peer_median, b.deviation_from_median,
               b.peer_rank, b.rank_direction, b.peer_z_score, b.comparability_warning
        FROM fact_benchmarks b JOIN dim_company c ON c.company_id=b.company_id
        WHERE b.financial_year=? AND b.metric=?
        ORDER BY b.peer_rank NULLS LAST, c.ticker
    """, [financial_year, metric])


def anomaly_facts(company: str | None = None):
    if company:
        return database_rows("""
            SELECT c.ticker AS company, a.financial_year, a.metric, a.observed,
                   a.unit, a.baseline, a.peer_median, a.peer_deviation,
                   a.peer_z_score, a.method, a.score, a.flagged,
                   a.missing_reason, a.source_file, a.source_pages, a.evidence_text
            FROM fact_anomalies a JOIN dim_company c ON c.company_id=a.company_id
            WHERE c.ticker=? ORDER BY a.financial_year, a.metric
        """, [company])
    return database_rows("""
        SELECT c.ticker AS company, a.financial_year, a.metric, a.observed,
               a.unit, a.baseline, a.peer_median, a.peer_deviation,
               a.peer_z_score, a.method, a.score, a.flagged, a.missing_reason,
               a.source_file, a.source_pages, a.evidence_text
        FROM fact_anomalies a JOIN dim_company c ON c.company_id=a.company_id
        ORDER BY a.financial_year, c.ticker, a.metric
    """)
