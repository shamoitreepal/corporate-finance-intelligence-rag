import pytest

from src.preprocessing.standardize_statement_rows import standardise_rows
from src.financial_analysis.ratio_inputs import build_ratio_inputs
from src.financial_analysis.ratio_engine import calculate_company_year


def _fact(item, value, *, statement="income_statement", unit="INR crore", page=10):
    return {
        "company": "TCS",
        "financial_year": "FY2025",
        "statement_type": statement,
        "line_item": item,
        "value_as_printed": str(value),
        "unit_as_printed": unit,
        "source_file": "TCS_FY2025.pdf",
        "document_id": "TCS_FY2025",
        "pdf_page": str(page),
        "printed_page": str(page - 2),
        "reporting_basis": "consolidated",
        "accounting_framework": "Ind AS",
        "validation_status": "hand_verified",
        "restated": "false",
        "one_off": "false",
    }


def test_standardise_rows_converts_units_and_preserves_provenance():
    rows = [
        _fact("revenue", 1000, page=10),
        _fact("profit_before_tax", 250, page=10),
        _fact("tax_expense", 50, page=10),
        _fact("profit_for_year", 200, page=10),
        _fact("total_assets", 1000, statement="balance_sheet", page=20),
        _fact("total_equity", 600, statement="balance_sheet", page=20),
        _fact("total_liabilities", 400, statement="balance_sheet", page=20),
    ]
    # Duplicate page/item identity is rejected, but the same statement page
    # can contain different line items.
    standard, summaries = standardise_rows(rows)
    assert standard[0]["value_crore"] == pytest.approx(1000)
    assert standard[0]["printed_page"] == "8"
    assert summaries[0]["validation_status"] == "hand_verified"


def test_standardise_rejects_nonconsolidated_or_missing_unit():
    row = _fact("revenue", 1000)
    row["reporting_basis"] = "standalone"
    with pytest.raises(ValueError, match="consolidated"):
        standardise_rows([row])
    row = _fact("revenue", 1000)
    row["unit_as_printed"] = ""
    with pytest.raises(ValueError, match="printed unit"):
        standardise_rows([row])


def test_ratio_inputs_uses_prior_year_closing_balances_only():
    facts = [
        {"company":"TCS","financial_year":"FY2024","line_item":"revenue","value_crore":900,
         "validation_status":"hand_verified","source_file":"a.pdf","pdf_page":1,"document_id":"a"},
        {"company":"TCS","financial_year":"FY2024","line_item":"total_assets","value_crore":800,
         "validation_status":"hand_verified","source_file":"a.pdf","pdf_page":2,"document_id":"a"},
        {"company":"TCS","financial_year":"FY2025","line_item":"revenue","value_crore":1000,
         "validation_status":"hand_verified","source_file":"b.pdf","pdf_page":1,"document_id":"b"},
        {"company":"TCS","financial_year":"FY2025","line_item":"total_assets","value_crore":1000,
         "validation_status":"hand_verified","source_file":"b.pdf","pdf_page":2,"document_id":"b"},
        {"company":"TCS","financial_year":"FY2025","line_item":"total_equity","value_crore":500,
         "validation_status":"hand_verified","source_file":"b.pdf","pdf_page":2,"document_id":"b"},
    ]
    result = build_ratio_inputs(facts)
    fy25 = next(row for row in result if row["financial_year"] == "FY2025")
    assert fy25["prior_revenue"] == 900
    assert fy25["opening_total_assets"] == 800
    assert fy25["opening_total_equity"] is None


def test_revenue_growth_ratio_and_unavailable_prior_year():
    base = {
        "company":"TCS","financial_year":"FY2025","revenue":1000,"prior_revenue":800,
        "validation_status":"hand_verified",
    }
    result = {row["metric"]: row for row in calculate_company_year(base)}
    assert result["revenue_growth_pct"]["value"] == pytest.approx(25)
    base["prior_revenue"] = None
    result = {row["metric"]: row for row in calculate_company_year(base)}
    assert result["revenue_growth_pct"]["value"] is None
    assert result["revenue_growth_pct"]["missing_reason"] == "missing_input"


def test_comparative_facts_are_separate_and_not_used_for_ratio_inputs():
    from src.financial_analysis.ratio_inputs import build_ratio_inputs

    original = {
        "company": "TCS", "financial_year": "FY2025", "line_item": "revenue",
        "value_crore": 1000, "validation_status": "hand_verified",
        "fact_role": "primary", "source_file": "FY25.pdf", "pdf_page": 10,
    }
    comparative = {
        **original, "value_crore": 990, "fact_role": "comparative",
        "source_file": "FY26.pdf", "pdf_page": 12,
    }
    result = build_ratio_inputs([original, comparative])
    assert len(result) == 1
    assert result[0]["revenue"] == 1000


def test_restatement_comparison_flags_changed_comparative():
    from src.financial_analysis.build_database import prepare_restatement_rows

    rows = [
        {"company":"TCS","financial_year":"FY2025","line_item":"revenue",
         "value_crore":1000,"fact_role":"primary","document_id":"orig","pdf_page":100,
         "validation_status":"hand_verified"},
        {"company":"TCS","financial_year":"FY2025","line_item":"revenue",
         "value_crore":990,"fact_role":"comparative","document_id":"next","pdf_page":110,
         "validation_status":"hand_verified"},
    ]
    prepared, unresolved = prepare_restatement_rows(rows)
    assert not unresolved
    assert prepared[0][5] == -10
    assert prepared[0][6] is True


def test_unit_conversion_accepts_printed_report_unit_labels_and_rejects_foreign_currency():
    from src.preprocessing.unit_conversion import to_inr_crore

    assert to_inr_crore(100, "₹ in crores") == pytest.approx(100)
    assert to_inr_crore(100, "Rs. in lakhs") == pytest.approx(1)
    assert to_inr_crore(100, "INR million") == pytest.approx(10)
    assert to_inr_crore(100, "INR thousand") == pytest.approx(0.01)
    with pytest.raises(ValueError, match="Non-INR"):
        to_inr_crore(100, "USD million")
    with pytest.raises(ValueError, match="finite"):
        to_inr_crore(float("nan"), "INR crore")


def test_one_off_adjustment_requires_explicit_review_treatment():
    facts = [
        {"company":"TCS","financial_year":"FY2025","line_item":"profit_before_tax",
         "value_crore":-10,"validation_status":"hand_verified","one_off":True,
         "one_off_treatment":"none"},
        {"company":"TCS","financial_year":"FY2025","line_item":"finance_costs",
         "value_crore":5,"validation_status":"hand_verified"},
        {"company":"TCS","financial_year":"FY2025","line_item":"depreciation_amortisation",
         "value_crore":10,"validation_status":"hand_verified"},
        {"company":"TCS","financial_year":"FY2025","line_item":"other_income",
         "value_crore":2,"validation_status":"hand_verified"},
        {"company":"TCS","financial_year":"FY2025","line_item":"revenue",
         "value_crore":200,"validation_status":"hand_verified"},
    ]
    from src.financial_analysis.ratio_inputs import build_ratio_inputs
    from src.financial_analysis.ratio_engine import calculate_company_year
    ratio_input = build_ratio_inputs(facts)[0]
    ratios = {row["metric"]: row for row in calculate_company_year(ratio_input)}
    assert ratios["adjusted_ebitda_margin_pct"]["value"] is None
    facts[0]["one_off_treatment"] = "add_back"
    ratio_input = build_ratio_inputs(facts)[0]
    ratios = {row["metric"]: row for row in calculate_company_year(ratio_input)}
    assert ratios["adjusted_ebitda_margin_pct"]["value"] is not None
    assert ratio_input["one_off_adjustment"] == 10


def test_standardiser_keeps_comparative_facts_separate():
    primary = _fact("revenue", 1000)
    comparative = _fact("revenue", 990, page=20)
    comparative["fact_role"] = "comparative"
    comparative["source_file"] = "TCS_FY2026.pdf"
    comparative["document_id"] = "TCS_FY2026"
    standard, summaries = standardise_rows([primary, comparative])
    assert len(standard) == 2
    assert len(summaries) == 1
    assert summaries[0]["line_item_count"] == 1


def test_dash_financial_value_is_not_silently_zero_filled():
    from src.preprocessing.standardize_statement_rows import _parse_value

    with pytest.raises(ValueError, match="dash is ambiguous"):
        _parse_value("—")


def test_manual_override_preserves_original_value_and_reviewer_reason(tmp_path):
    import csv
    from src.preprocessing.standardize_statement_rows import _apply_manual_overrides

    fact = _fact("revenue", 1000)
    overrides_path = tmp_path / "overrides.csv"
    fields = [
        "company", "financial_year", "statement_type", "line_item",
        "source_file", "pdf_page", "original_value_as_parsed",
        "override_value_as_printed", "unit_as_printed", "reason", "reviewer",
    ]
    with overrides_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerow({
            "company":"TCS", "financial_year":"FY2025",
            "statement_type":"income_statement", "line_item":"revenue",
            "source_file":"TCS_FY2025.pdf", "pdf_page":10,
            "original_value_as_parsed":"1000", "override_value_as_printed":"1001",
            "unit_as_printed":"INR crore", "reason":"Corrected OCR digit",
            "reviewer":"analyst",
        })
    result = _apply_manual_overrides([fact], overrides_path)
    assert result[0]["value_as_printed"] == "1001"
    assert result[0]["validation_status"] == "manual_override"
    assert result[0]["original_value_as_parsed"] == 1000
    assert result[0]["override_reason"] == "Corrected OCR digit"


def test_duckdb_schema_contains_documented_dimensions_and_fact_tables():
    from pathlib import Path

    schema = (Path(__file__).resolve().parents[1] / "database/schema.sql").read_text()
    for table in (
        "dim_company", "dim_fy", "dim_document", "dim_line_item", "dim_metric",
        "fact_financials", "fact_restatements", "fact_ratios", "fact_ratio_inputs",
        "fact_benchmarks", "fact_anomalies", "text_chunks", "fact_disclosures",
        "eval_qa_gold", "eval_retrieval_gold", "eval_run", "eval_result",
    ):
        assert f"CREATE TABLE IF NOT EXISTS {table}" in schema


def test_expense_and_capex_signs_are_normalised_but_printed_sign_is_preserved():
    expense = _fact("finance_costs", -25)
    capex = _fact("purchase_ppe", -100, statement="cash_flow", page=30)
    standard, _ = standardise_rows([expense, capex])
    by_item = {row["line_item"]: row for row in standard}
    assert by_item["finance_costs"]["value_as_printed"] == -25
    assert by_item["finance_costs"]["value_crore"] == 25
    assert by_item["finance_costs"]["sign_adjusted"] is True
    assert by_item["purchase_ppe"]["value_crore"] == 100
    assert by_item["purchase_ppe"]["sign_adjusted"] is True


def test_ratio_engine_emits_absolute_derived_financial_metrics():
    from src.financial_analysis.ratio_engine import calculate_company_year

    row = {
        "company":"TCS", "financial_year":"FY2025",
        "revenue":1000, "cost_of_sales":400,
        "profit_before_tax":200, "finance_costs":10,
        "depreciation_amortisation":20, "other_income":5,
        "borrowings":100, "lease_liabilities":20,
        "cash_and_cash_equivalents":30,
        "operating_cash_flow":150, "purchase_ppe":40, "purchase_intangibles":10,
        "validation_status":"hand_verified",
    }
    result = {r["metric"]: r for r in calculate_company_year(row)}
    assert result["total_debt"]["value"] == 120
    assert result["net_debt"]["value"] == 90
    assert result["free_cash_flow"]["value"] == 100
    assert result["ebitda"]["value"] == 225
    assert result["gross_profit"]["value"] == 600


def test_anomaly_detection_uses_historical_and_peer_mad_flags():
    from src.anomaly_detection.robust_anomaly import detect_anomalies

    rows = []
    for company in ["TCS", "INFY", "WIPRO", "HCLT", "TECHM"]:
        for year, value in [(2022,10),(2023,10),(2024,10),(2025,10)]:
            rows.append({
                "company":company,"financial_year":f"FY{year}",
                "metric":"revenue","value":value,"unit":"INR crore",
                "validation_status":"hand_verified",
            })
    for company in ["INFY", "WIPRO", "HCLT", "TECHM"]:
        rows.append({
            "company":company,"financial_year":"FY2026","metric":"revenue",
            "value":10,"unit":"INR crore","validation_status":"hand_verified",
        })
    rows.append({
        "company":"TCS","financial_year":"FY2026","metric":"revenue",
        "value":100,"unit":"INR crore","validation_status":"hand_verified",
    })
    result = [
        row for row in detect_anomalies(rows)
        if row["company"]=="TCS" and row["financial_year"]=="FY2026"
    ][0]
    assert result["historical_flag"] is True
    assert result["peer_flag"] is True


def test_benchmark_ranks_respect_metric_direction_and_warn_on_one_off_flags():
    from src.benchmarking.peer_benchmark import benchmark_ratios

    rows = []
    for company, margin, debt, one_off in [
        ("TCS", 25, 0.5, False), ("INFY", 20, 0.8, True),
        ("WIPRO", 15, 1.0, False), ("HCLT", 10, 1.2, False),
        ("TECHM", 8, 1.5, False),
    ]:
        rows.extend([
            {"company":company,"financial_year":"FY2025","metric":"pbt_margin_pct",
             "value":margin,"unit":"percent","one_off_flag_present":one_off},
            {"company":company,"financial_year":"FY2025","metric":"debt_to_equity",
             "value":debt,"unit":"times","one_off_flag_present":one_off},
            {"company":company,"financial_year":"FY2025","metric":"total_debt",
             "value":debt*100,"unit":"INR crore","one_off_flag_present":one_off},
        ])
    result = benchmark_ratios(rows)
    lookup = {(r["metric"],r["company"]):r for r in result}
    assert lookup[("pbt_margin_pct","TCS")]["peer_rank"] == 1
    assert lookup[("debt_to_equity","TCS")]["peer_rank"] == 1
    assert lookup[("total_debt","TCS")]["peer_rank"] is None
    assert lookup[("pbt_margin_pct","TCS")]["comparability_warning"]


def test_database_approval_is_explicit_and_never_inferred():
    row = _fact("revenue", 1000)
    standard, _ = standardise_rows([row])
    assert standard[0]["approved_for_database"] is False

    row["approved_for_database"] = "true"
    standard, _ = standardise_rows([row])
    assert standard[0]["approved_for_database"] is True
