from src.financial_analysis.prepare_standardised_facts import (
    parse_inr_unit,
    prepare_standardised_facts,
)


def _review_row(**overrides):
    row = {
        "company": "TCS",
        "financial_year": "FY2025",
        "statement_type": "income_statement",
        "line_item": "revenue",
        "source_file": "TCS_FY2025.pdf",
        "document_id": "doc-tcs-2025",
        "pdf_page": "250",
        "printed_page": "241",
        "current_year_value_as_printed": "250000",
        "unit_as_printed": "INR million",
        "reporting_basis": "consolidated",
        "accounting_framework": "Ind AS",
        "validation_status": "hand_verified",
        "approved_for_database": "true",
        "reviewer_decision": "APPROVE",
        "fact_role": "primary",
    }
    row.update(overrides)
    return row


def _manifest_row(**overrides):
    row = {
        "document_id": "doc-tcs-2025",
        "ticker": "TCS",
        "financial_year": "FY2025",
        "filename": "TCS_FY2025.pdf",
    }
    row.update(overrides)
    return row


def test_explicit_inr_unit_conversion():
    assert parse_inr_unit("INR million") == ("INR million", __import__("decimal").Decimal("0.1"))
    assert parse_inr_unit("Rs. in crore") == ("INR crore", __import__("decimal").Decimal("1"))
    assert parse_inr_unit("₹ lakh") == ("INR lakh", __import__("decimal").Decimal("0.01"))


def test_unapproved_rows_are_skipped_without_promotion():
    prepared, rejected = prepare_standardised_facts(
        [_review_row(approved_for_database="false", validation_status="parsed_unverified")],
        [_manifest_row()],
    )
    assert prepared == []
    assert rejected == []


def test_approved_row_is_converted_and_provenance_preserved():
    prepared, rejected = prepare_standardised_facts([_review_row()], [_manifest_row()])
    assert rejected == []
    assert len(prepared) == 1
    assert prepared[0]["value_crore"] == "25000.0"
    assert prepared[0]["value_as_printed"] == "250000"
    assert prepared[0]["unit_as_printed"] == "INR million"
    assert prepared[0]["document_id"] == "doc-tcs-2025"
    assert prepared[0]["validation_status"] == "hand_verified"


def test_foreign_currency_is_rejected_without_fx_inference():
    prepared, rejected = prepare_standardised_facts(
        [_review_row(unit_as_printed="USD million")], [_manifest_row()]
    )
    assert prepared == []
    assert rejected[0]["reason"] == "currency_not_explicitly_inr"


def test_unconfirmed_basis_and_status_are_rejected():
    prepared, rejected = prepare_standardised_facts(
        [_review_row(reporting_basis="consolidated_heading_detected_not_verified")],
        [_manifest_row()],
    )
    assert prepared == []
    assert rejected[0]["reason"] == "reporting_basis_not_explicitly_confirmed_consolidated"


def test_duplicate_primary_fact_is_rejected():
    rows = [_review_row(), _review_row()]
    prepared, rejected = prepare_standardised_facts(rows, [_manifest_row()])
    assert len(prepared) == 1
    assert rejected[0]["reason"] == "duplicate_company_year_line_item_requires_restatement_resolution"


def test_comparative_and_primary_rows_can_coexist_for_restatement_check():
    rows = [
        _review_row(fact_role="primary"),
        _review_row(fact_role="comparative", document_id="doc-tcs-2026", source_file="TCS_FY2026.pdf"),
    ]
    manifest = [
        _manifest_row(),
        _manifest_row(document_id="doc-tcs-2026", financial_year="FY2026", filename="TCS_FY2026.pdf"),
    ]
    prepared, rejected = prepare_standardised_facts(rows, manifest)
    assert len(prepared) == 2
    assert rejected == []
