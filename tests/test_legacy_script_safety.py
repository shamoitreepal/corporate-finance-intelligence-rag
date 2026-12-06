import importlib
import csv

from src.extraction.extract_statement_candidates import write_candidates
from src.preprocessing.calculate_financial_ratios import calculate_ratios


def test_legacy_inspection_and_ratio_modules_import_without_reading_project_data():
    modules = (
        "src.extraction.inspect_missing_income_statements",
        "src.extraction.inspect_remaining_statements",
        "src.extraction.locate_statement_pages",
        "src.preprocessing.calculate_financial_ratios",
    )
    for name in modules:
        assert importlib.import_module(name) is not None


def test_statement_candidate_writer_creates_stable_header(tmp_path):
    output = tmp_path / "nested" / "candidates.csv"
    write_candidates([], output)
    with output.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == [
            "document_id", "filename", "relative_path", "pdf_page",
            "statement_type", "heading_evidence", "unit_evidence",
            "basis_evidence", "page_text_excerpt", "review_status", "error",
        ]
        assert list(reader) == []


def test_legacy_ratio_calculation_handles_missing_and_zero_denominators():
    rows = calculate_ratios([
        {"company":"TCS","financial_year":"FY2022","revenue":"0",
         "profit_before_tax":"5","profit_for_year":"","total_expenses":"2",
         "employee_costs":"1","finance_costs":"0","depreciation":"0"},
        {"company":"TCS","financial_year":"FY2023","revenue":"10",
         "profit_before_tax":"2","profit_for_year":"1","total_expenses":"7",
         "employee_costs":"3","finance_costs":"1","depreciation":"1"},
    ])
    assert rows[0]["pbt_margin_pct"] is None
    assert rows[0]["revenue_growth_pct"] is None
    assert rows[1]["revenue_growth_pct"] is None  # prior revenue was zero
    assert rows[1]["pbt_margin_pct"] == 20
