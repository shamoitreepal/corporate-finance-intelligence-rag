from decimal import Decimal

from src.financial_analysis.standardise_extracted_facts import (
    parse_printed_number,
    standardise_extracted_facts,
)


def test_parse_parentheses_preserves_negative_sign():
    assert parse_printed_number("(1,234.5)") == Decimal("-1234.5")


def test_dash_is_not_coerced_to_zero():
    row = {
        "fact_id": "f1", "company": "TCS", "source_fy": "FY2026",
        "financial_year": "FY2026", "fact_role": "primary",
        "statement_type": "income_statement", "line_item": "revenue",
        "component": "", "matched_label": "Revenue",
        "value_as_printed": "-", "value_kind": "dash",
        "unit_scale": "crore", "unit_evidence": "INR crore",
        "currency_marker": "rupee_marker", "unit_status": "on_page_verified",
        "document_id": "doc1", "source_file": "TCS_FY2026.pdf",
        "pdf_page": "100", "printed_page": "95", "flags": "",
        "confidence": "high", "approval_status": "unreviewed",
    }
    manifest = [{
        "document_id": "doc1", "ticker": "TCS",
        "financial_year": "FY2026", "filename": "TCS_FY2026.pdf",
    }]
    result, checks, restatements, missing = standardise_extracted_facts(
        [row], [], [], manifest, {"income_statement": {"revenue": ["revenue"]}}
    )
    assert result[0]["value_kind"] == "dash"
    assert result[0]["value_crore_candidate"] == ""
    assert result[0]["approved_for_database"] == "false"
    assert result[0]["approval_status"] == "unreviewed"


def test_tech_mahindra_manifest_alias_is_normalised():
    row = {
        "fact_id": "f2", "company": "TECHM", "source_fy": "FY2026",
        "financial_year": "FY2026", "fact_role": "primary",
        "statement_type": "income_statement", "line_item": "revenue",
        "component": "", "matched_label": "Revenue",
        "value_as_printed": "100", "value_kind": "number",
        "unit_scale": "million", "unit_evidence": "INR million",
        "currency_marker": "rupee_marker", "unit_status": "on_page_verified",
        "document_id": "doc2", "source_file": "TechMahindra_FY2026.pdf",
        "pdf_page": "100", "printed_page": "95", "flags": "",
        "confidence": "high", "approval_status": "unreviewed",
    }
    manifest = [{
        "document_id": "doc2", "ticker": "Tech_Mahindra",
        "financial_year": "FY2026", "filename": "TechMahindra_FY2026.pdf",
    }]
    crossyear = [{
        "company": "Tech_Mahindra", "financial_year": "FY2026",
        "statement_type": "income_statement", "line_item": "revenue",
        "component": "", "status": "match",
    }]
    result, *_ = standardise_extracted_facts(
        [row], crossyear, [], manifest,
        {"income_statement": {"revenue": ["revenue"]}}
    )
    assert result[0]["company"] == "TECHM"
    assert Decimal(result[0]["value_crore_candidate"]) == Decimal("10.0")
    assert result[0]["automated_review_status"] == "low_risk_candidate"
    assert result[0]["approved_for_database"] == "false"


def test_marker_unverified_stays_review_required():
    row = {
        "fact_id": "f3", "company": "TCS", "source_fy": "FY2026",
        "financial_year": "FY2026", "fact_role": "primary",
        "statement_type": "income_statement", "line_item": "revenue",
        "component": "", "matched_label": "Revenue",
        "value_as_printed": "100", "value_kind": "number",
        "unit_scale": "crore", "unit_evidence": "crore",
        "currency_marker": "marker_unverified",
        "unit_status": "on_page_currency_marker_unverified",
        "document_id": "doc3", "source_file": "TCS_FY2026.pdf",
        "pdf_page": "100", "printed_page": "95", "flags": "marker_unverified",
        "confidence": "high", "approval_status": "unreviewed",
    }
    manifest = [{
        "document_id": "doc3", "ticker": "TCS",
        "financial_year": "FY2026", "filename": "TCS_FY2026.pdf",
    }]
    result, *_ = standardise_extracted_facts(
        [row], [], [], manifest,
        {"income_statement": {"revenue": ["revenue"]}}
    )
    assert result[0]["currency_status"] == "marker_unverified"
    assert result[0]["automated_review_status"] == "review_required"
    assert result[0]["approved_for_database"] == "false"


def test_cash_outflow_magnitude_is_normalised_but_original_sign_is_retained():
    row = {
        "fact_id": "f4", "company": "TCS", "source_fy": "FY2026",
        "financial_year": "FY2026", "fact_role": "primary",
        "statement_type": "cash_flow", "line_item": "purchase_ppe",
        "component": "", "matched_label": "Purchase of PPE",
        "value_as_printed": "-100", "value_kind": "number",
        "unit_scale": "million", "unit_evidence": "INR million",
        "currency_marker": "rupee_marker", "unit_status": "on_page_verified",
        "document_id": "doc4", "source_file": "TCS_FY2026.pdf",
        "pdf_page": "100", "printed_page": "95", "flags": "",
        "confidence": "high", "approval_status": "unreviewed",
    }
    manifest = [{
        "document_id": "doc4", "ticker": "TCS",
        "financial_year": "FY2026", "filename": "TCS_FY2026.pdf",
    }]
    crossyear = [{
        "company": "TCS", "financial_year": "FY2026",
        "statement_type": "cash_flow", "line_item": "purchase_ppe",
        "component": "", "status": "match",
    }]
    result, *_ = standardise_extracted_facts(
        [row], crossyear, [], manifest,
        {"cash_flow": {"purchase_ppe": ["purchase of PPE"]}}
    )
    assert result[0]["value_crore_as_printed_candidate"] == "-10.0"
    assert result[0]["value_crore_candidate"] == "10.0"
    assert result[0]["sign_adjusted_candidate"] is True
    assert result[0]["approved_for_database"] == "false"
