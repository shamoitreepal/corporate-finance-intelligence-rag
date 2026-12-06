import pytest
from src.preprocessing.unit_conversion import to_inr_crore
from src.financial_analysis.ratio_engine import calculate_company_year, calculate_all
from src.benchmarking.peer_benchmark import benchmark_ratios
from src.anomaly_detection.robust_anomaly import detect_anomalies
from src.orchestration.query_router import classify_query
from src.orchestration.answer_validator import validate_answer

def sample():
    return {
        "company": "TCS", "financial_year": "FY2025",
        "revenue": 1000, "profit_before_tax": 250, "profit_for_year": 180,
        "finance_costs": 10, "depreciation_amortisation": 20, "other_income": 5,
        "operating_cash_flow": 200, "purchase_ppe": 30, "purchase_intangibles": 10,
        "current_assets": 400, "inventories": 0, "current_liabilities": 200,
        "borrowings": 20, "lease_liabilities": 30, "total_equity": 500,
        "total_assets": 1000, "opening_total_assets": 900,
        "opening_total_equity": 450, "opening_current_liabilities": 180,
        "trade_receivables": 100, "opening_trade_receivables": 90,
        "trade_payables": 80, "opening_trade_payables": 70,
        "cost_of_sales": 600, "validation_status": "hand_verified",
        "source_file": "TCS_FY2025.pdf", "pdf_page": 250,
    }

def test_unit_conversion_explicit():
    assert to_inr_crore(10, "INR million") == pytest.approx(1)
    assert to_inr_crore(10, "INR crore") == 10
    with pytest.raises(ValueError):
        to_inr_crore(10, "unknown")

def test_ratio_engine_and_dupont():
    rows = calculate_company_year(sample())
    lookup = {r["metric"]: r for r in rows}
    assert lookup["pbt_margin_pct"]["value"] == pytest.approx(25)
    assert lookup["pat_margin_pct"]["value"] == pytest.approx(18)
    assert lookup["fcf_margin_pct"]["value"] == pytest.approx(16)
    assert lookup["dupont_roe_pct"]["value"] == pytest.approx(37.8947368421)
    assert lookup["current_ratio"]["value"] == pytest.approx(2)

def test_ratio_missing_and_zero_denominator():
    row = sample()
    row["revenue"] = 0
    lookup = {r["metric"]: r for r in calculate_company_year(row)}
    assert lookup["pbt_margin_pct"]["value"] is None
    assert lookup["pbt_margin_pct"]["missing_reason"] == "zero_denominator"

def test_duplicate_company_year_rejected():
    with pytest.raises(ValueError):
        calculate_all([sample(), sample()])

def test_benchmark_peer_median():
    rows = [
        {"company":"A","financial_year":"FY2025","metric":"m","value":10,"unit":"percent"},
        {"company":"B","financial_year":"FY2025","metric":"m","value":20,"unit":"percent"},
        {"company":"C","financial_year":"FY2025","metric":"m","value":30,"unit":"percent"},
    ]
    result = benchmark_ratios(rows)
    assert all(r["peer_median"] == 20 for r in result)
    assert next(r for r in result if r["company"]=="C")["rank_descending"] == 1

def test_anomaly_requires_history_and_flags_signal():
    rows = [
        {"company":"A","financial_year":f"FY{y}","metric":"m","value":v}
        for y,v in [(2022,10),(2023,10),(2024,10),(2025,100)]
    ]
    result = detect_anomalies(rows)
    assert result[-1]["historical_flag"] is True
    assert "not evidence" in result[-1]["interpretation"]

def test_query_router_routes():
    assert classify_query("What was TCS revenue in FY2025?")["route"] == "NUMERIC"
    assert classify_query("What risks did TCS identify in FY2025?")["route"] == "DOCUMENT"
    assert classify_query("What was TCS revenue and what risks did management discuss?")["route"] == "HYBRID"
    assert classify_query("hello")["route"] == "UNSUPPORTED"

def test_answer_validator_rejects_unmatched_number_and_citation():
    result = validate_answer("Revenue was 100 [S1]. Source: [TCS, FY2025, p. 4]", [100], ["S1", "TCS, FY2025, p. 4"])
    assert result["valid"] is True
    result = validate_answer("Revenue was 101 [S9].", [100], ["S1"])
    assert result["valid"] is False


def test_unverified_source_does_not_produce_publishable_ratios():
    row = sample()
    row["validation_status"] = "parsed_unverified"
    lookup = {r["metric"]: r for r in calculate_company_year(row)}
    assert lookup["pbt_margin_pct"]["value"] is None
    assert lookup["pbt_margin_pct"]["missing_reason"] == "source_not_validated"


def test_statement_identity_checks():
    from src.preprocessing.validate_statements import validate_statement_row
    row = {
        "total_assets": 1000, "total_equity": 600, "total_liabilities": 400,
        "profit_before_tax": 200, "tax_expense": 50, "profit_for_year": 150,
        "opening_cash": 100, "net_change_cash": 25, "closing_cash": 125,
    }
    assert validate_statement_row(row)["validation_status"] == "identity_checked"
    row["total_assets"] = 1200
    assert validate_statement_row(row)["validation_status"] == "failed"


def test_anomaly_database_loader_serialises_page_provenance(monkeypatch):
    import json
    import src.financial_analysis.build_database as builder

    class FakeConnection:
        def __init__(self):
            self.calls = []
            self.closed = False
        def executemany(self, sql, rows):
            self.calls.append((sql, list(rows)))
        def close(self):
            self.closed = True

    fake = FakeConnection()
    monkeypatch.setattr(builder, "initialise_database", lambda _path: fake)
    count = builder.load_anomaly_results([{
        "company_id": "TCS", "financial_year": "FY2025",
        "metric": "revenue", "observed": 100.0, "unit": "INR crore",
        "historical_baseline": 50.0, "peer_median": 60.0,
        "peer_deviation": 40.0, "peer_robust_z": 4.0,
        "method": "historical_MAD_and_peer_MAD",
        "historical_robust_z": 5.0, "historical_flag": True,
        "peer_flag": False, "source_pages": [12, 13],
        "interpretation": "Investigation signal only.",
    }], database_file="ignored.duckdb")

    assert count == 1
    assert fake.closed is True
    inserted = fake.calls[0][1][0]
    assert inserted[14] == json.dumps([12, 13])
    assert inserted[10] == 5.0



def test_derived_financial_metric_does_not_treat_missing_values_as_zero():
    from src.orchestration.tools import DuckDBFinancialTools
    parts = [
        {"component": "operating_cash_flow", "value": 100.0, "validation_status": "hand_verified"},
        {"component": "purchase_ppe", "value": None, "validation_status": "hand_verified"},
        {"component": "purchase_intangibles", "value": 10.0, "validation_status": "identity_checked"},
    ]
    result = DuckDBFinancialTools._derive_component_metric(
        "TCS", "FY2025", "free_cash_flow",
        ("operating_cash_flow", "purchase_ppe", "purchase_intangibles"), parts
    )[0]
    assert result["value"] is None
    assert result["missing_reason"] == "missing_component_value"


def test_derived_financial_metric_preserves_strongest_validation_status():
    from src.orchestration.tools import DuckDBFinancialTools
    parts = [
        {"component": "borrowings", "value": 20.0, "validation_status": "hand_verified", "source_file": "TCS.pdf", "pdf_page": 10},
        {"component": "lease_liabilities", "value": 5.0, "validation_status": "manual_override", "source_file": "TCS.pdf", "pdf_page": 11},
    ]
    result = DuckDBFinancialTools._derive_component_metric(
        "TCS", "FY2025", "total_debt", ("borrowings", "lease_liabilities"), parts
    )[0]
    assert result["value"] == 25.0
    assert result["validation_status"] == "manual_override"
    assert result["pdf_pages"] == [10, 11]

