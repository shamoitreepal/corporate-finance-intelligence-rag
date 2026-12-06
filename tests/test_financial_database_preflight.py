import csv
import pytest

from src.financial_analysis.build_database import build_database_from_standardised_csv


FIELDS = [
    "company", "financial_year", "line_item", "statement_type",
    "value_crore", "value_as_printed", "unit_as_printed", "source_file",
    "document_id", "pdf_page", "reporting_basis", "accounting_framework",
    "validation_status", "fact_role",
]


def _write_row(path, **overrides):
    row = {
        "company": "TCS",
        "financial_year": "FY2025",
        "line_item": "revenue",
        "statement_type": "income_statement",
        "value_crore": "25000",
        "value_as_printed": "250000",
        "unit_as_printed": "INR million",
        "source_file": "TCS_FY2025.pdf",
        "document_id": "doc-tcs-2025",
        "pdf_page": "250",
        "reporting_basis": "consolidated",
        "accounting_framework": "Ind AS",
        "validation_status": "hand_verified",
        "fact_role": "primary",
    }
    row.update(overrides)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerow(row)


def test_financial_builder_rejects_unverified_rows_before_database_access(tmp_path):
    source = tmp_path / "facts.csv"
    _write_row(source, validation_status="parsed_unverified")
    with pytest.raises(ValueError, match="not approved for financial loading"):
        build_database_from_standardised_csv(
            source, database_file=tmp_path / "should_not_be_created.duckdb",
            repo_root=tmp_path,
        )
    assert not (tmp_path / "should_not_be_created.duckdb").exists()


def test_financial_builder_rejects_non_consolidated_rows_before_database_access(tmp_path):
    source = tmp_path / "facts.csv"
    _write_row(source, reporting_basis="standalone")
    with pytest.raises(ValueError, match="not explicitly consolidated"):
        build_database_from_standardised_csv(
            source, database_file=tmp_path / "should_not_be_created.duckdb",
            repo_root=tmp_path,
        )
    assert not (tmp_path / "should_not_be_created.duckdb").exists()
