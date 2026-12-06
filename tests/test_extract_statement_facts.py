from __future__ import annotations

import pytest

from src.extraction import extract_statement_facts as esf


def _page(text, pdf_page=1, printed=None, ticker="TST", fy="FY2025"):
    return {"document_id": f"{ticker}_{fy}_x", "ticker": ticker, "company": ticker, "financial_year": fy,
            "source_file": f"{ticker}_{fy}.pdf", "pdf_page": pdf_page, "printed_page": printed, "text": text}


# ---------------------------------------------------------------- tokens
@pytest.mark.parametrize("token,expected", [
    ("162,990", ("162990", "number")),
    ("(1,272)", ("-1272", "number")),
    ("2,25,458", ("225458", "number")),
    ("2, 59, 286", ("259286", "number")),
    ("-", ("-", "dash")),
    ("0", ("0", "number")),
])
def test_parse_printed(token, expected):
    assert esf.parse_printed(token) == expected


def test_decimal_note_is_never_text():
    assert esf.classify_token("2.18") in ("VALUE", "NOTE")


def test_printed_dash_is_not_zero():
    value, kind = esf.parse_printed("-")
    assert kind == "dash" and value != "0"


def test_unparseable_token_is_kept_unparsed():
    assert esf.parse_printed("12ab") == (None, "unparsed")


@pytest.mark.parametrize("line,kind", [
    ("162,990", "VALUE"), ("(92)", "VALUE"), ("-", "DASH"),
    ("2.2, 2.4.2 and 2.21", "NOTE"), ("15(a)", "NOTE"), ("Revenue from operations", "TEXT"),
])
def test_classify_token(line, kind):
    assert esf.classify_token(line) == kind


# ---------------------------------------------------------------- glyphs
def test_digit_glyph_repair_is_exact_and_reports_change():
    fixed, changed = esf.repair_digits("\u03f08,797")
    assert (fixed, changed) == ("48,797", True)
    assert esf.repair_digits("48,797") == ("48,797", False)


def test_label_key_survives_spaced_out_text():
    assert esf.label_key("TOTAL EX PEN SES") == "totalexpenses"
    assert esf.label_key("(iii) Cash and cash equivalents") == "cashandcashequivalents"
    assert esf.label_key("Profit before tax (A)-(B)+(C)") == "profitbeforetax"
    assert esf.label_key("Total Income (I +II)") == "totalincome"


def test_unusable_text_layer_detected():
    assert esf.page_is_unusable("\u0003\u0014\u000f\u0013 " * 30)
    assert not esf.page_is_unusable("Revenue from operations 100")


# ---------------------------------------------------------------- label mapping
def test_map_label_core_items():
    assert esf.map_label("income_statement", ["Revenue from operations"], None)[:2] == ("revenue", None)
    assert esf.map_label("income_statement", ["Total Income (I +II)"], None)[0] == "total_income"
    assert esf.map_label("balance_sheet", ["Total - Current Assets"], None)[0] == "current_assets"
    assert esf.map_label("cash_flow", ["Net cash generated from operating activities (A)"], None)[0] == "operating_cash_flow"


def test_borrowings_need_a_liability_section():
    assert esf.map_label("balance_sheet", ["Borrowings"], "current")[:2] == ("borrowings", "current")
    assert esf.map_label("balance_sheet", ["Borrowings"], "non_current")[:2] == ("borrowings", "non_current")
    assert esf.map_label("balance_sheet", ["Borrowings"], None) is None


def test_capex_classification_separates_combined_line():
    both = esf.map_label("cash_flow", ["Purchase of property, plant and equipment and intangibles"], None)
    assert both[0] == "purchase_ppe_and_intangibles"
    assert esf.map_label("cash_flow", ["Purchase of intangible assets"], None)[0] == "purchase_intangibles"
    assert esf.map_label("cash_flow", ["Proceeds from sale of property, plant and equipment"], None) is None


def test_billed_requires_parent_label():
    assert esf.map_label("balance_sheet", ["Billed"], "current") is None
    got = esf.map_label("balance_sheet", ["Trade payables Billed"], "current")
    assert got[:2] == ("trade_payables", "billed")


# ---------------------------------------------------------------- units and headers
def test_detect_unit_from_header_line():
    scale, line, marker = esf.detect_unit("Consolidated Balance Sheet\n(In \u20b9 crore)\nParticulars")
    assert (scale, marker) == ("crore", "rupee_marker")
    scale, _, marker = esf.detect_unit("Statements\n(I in millions, except share data)\nNotes")
    assert (scale, marker) == ("million", "marker_unverified")
    assert esf.detect_unit("Revenue 100\nProfit 20")[0] is None


def test_unit_footnote_requires_single_scale():
    assert esf.detect_unit_footnote("taxes paid \u20b94,649 crores (previous year, \u20b94,494 crores)")[0] == "crore"
    assert esf.detect_unit_footnote("\u20b94,649 crores and \u20b9 2,000 million")[0] is None


def test_column_years_in_expected_order():
    text = "Statement\n(In \u20b9 crore)\nYear ended March 31,\n2025\n2024\n"
    assert esf.detect_column_years(text) == [2025, 2024]
    assert esf.detect_column_years("Y ear en d ed\nMarc h 31, 2026\nY ear en d ed\nMarc h 31, 2025") == [2026, 2025]


def test_page_number_footer_is_dropped():
    assert esf.drop_page_number_footer(["Total assets", "1,25,816", "299"], {"pdf_page": 271, "printed_page": 299}) == [
        "Total assets", "1,25,816"]
    assert esf.drop_page_number_footer(["Total assets", "299"], {"pdf_page": 1, "printed_page": "299"}) == ["Total assets"]
    kept = ["Profit", "26,750", "26,248"]
    assert esf.drop_page_number_footer(kept, {"pdf_page": 5, "printed_page": 7}) == kept


# ---------------------------------------------------------------- end to end on a synthetic report
IS_TEXT = """Consolidated Statement of Profit and Loss
(In \u20b9 crore)
Particulars
Note
Year ended March 31,
2025
2024
Revenue from operations
2.18
162,990
153,670
Other income, net
2.19
3,600
4,711
Total income
166,590
158,381
Expenses
Employee benefit expenses
2.22
85,950
82,620
Finance cost
416
470
Total expenses
128,982
122,393
Profit before tax
37,608
35,988
Tax expense:
Current tax
2.17
12,130
8,390
Deferred tax
2.17
(1,272)
1,350
Profit for the year
26,750
26,248
304
"""

BS_TEXT = """Consolidated Balance Sheet
(In \u20b9 crore)
Particulars
Note
As at March 31,
2025
2024
Assets
Non-current assets
Property, plant and equipment
2.2
11,778
12,370
Total non-current assets
51,804
48,382
Current assets
Trade receivables
2.8
31,158
30,193
Cash and cash equivalents
2.9
24,455
14,786
Total current assets
97,099
91,000
Total assets
148,903
139,382
Equity and liabilities
Total equity and liabilities
148,903
139,382
302
"""


@pytest.fixture()
def synthetic_doc():
    return [_page(BS_TEXT, 10, 302), _page(IS_TEXT, 11, 304)]


def test_extract_document_reads_both_columns_with_provenance(synthetic_doc):
    facts, log = esf.extract_document(synthetic_doc)
    by = {(f["statement_type"], f["line_item"], f["component"], f["fact_role"]): f for f in facts}
    rev_cur = by[("income_statement", "revenue", "", "primary")]
    rev_prior = by[("income_statement", "revenue", "", "comparative")]
    assert rev_cur["value_as_printed"] == "162990" and rev_cur["financial_year"] == "FY2025"
    assert rev_prior["value_as_printed"] == "153670" and rev_prior["financial_year"] == "FY2024"
    assert rev_cur["pdf_page"] == 11 and rev_cur["unit_scale"] == "crore"
    assert by[("income_statement", "tax_expense", "deferred", "primary")]["value_as_printed"] == "-1272"
    assert by[("balance_sheet", "total_assets", "", "primary")]["value_as_printed"] == "148903"


def test_extract_document_never_approves_and_flags_nothing_when_clean(synthetic_doc):
    facts, _ = esf.extract_document(synthetic_doc)
    assert facts and {f["approval_status"] for f in facts} == {"unreviewed"}
    clean = [f for f in facts if f["statement_type"] == "income_statement" and f["line_item"] == "revenue"]
    assert all(f["confidence"] == "high" and not f["flags"] for f in clean)


def test_absent_cash_flow_is_logged_not_invented(synthetic_doc):
    facts, log = esf.extract_document(synthetic_doc)
    cf = [r for r in log if r["statement_type"] == "cash_flow"][0]
    assert cf["pages"] == "" and cf["note"] == "no_consolidated_candidate"
    assert not [f for f in facts if f["statement_type"] == "cash_flow"]


def test_standalone_statements_are_ignored():
    standalone = IS_TEXT.replace("Consolidated Statement", "Standalone Statement")
    facts, _ = esf.extract_document([_page(BS_TEXT, 10, 302), _page(standalone, 11, 304)])
    assert not [f for f in facts if f["statement_type"] == "income_statement"]


def test_crossyear_check_detects_match_and_restatement():
    def fact(fy, role, source_fy, value, flags=""):
        return {"company": "TST", "financial_year": fy, "statement_type": "income_statement", "line_item": "revenue",
                "component": "", "fact_role": role, "value_as_printed": value, "value_kind": "number",
                "unit_scale": "crore", "flags": flags, "source_fy": source_fy, "pdf_page": 1}
    facts = [fact("FY2024", "primary", "FY2024", "100"), fact("FY2024", "comparative", "FY2025", "100"),
             fact("FY2023", "primary", "FY2023", "90"), fact("FY2023", "comparative", "FY2024", "95")]
    status = {r["financial_year"]: r["status"] for r in esf.crossyear_check(facts)}
    assert status == {"FY2024": "match", "FY2023": "restatement_candidate"}
    risky = [fact("FY2023", "primary", "FY2023", "90", "wrapped_label"), fact("FY2023", "comparative", "FY2024", "95")]
    assert esf.crossyear_check(risky)[0]["status"] == "mismatch_parse_risk"


def test_unit_flags_do_not_lower_value_confidence():
    facts = [{"flags": "marker_unverified", "unit_scale": "crore", "currency_marker": "marker_unverified"},
             {"flags": "wrapped_label", "unit_scale": "crore", "currency_marker": "rupee_marker"},
             {"flags": "glyph_repaired_digit_U+03EC_family", "unit_scale": "crore", "currency_marker": "rupee_marker"},
             {"flags": "", "unit_scale": "", "currency_marker": "no_unit_line"}]
    esf.finalise_confidence(facts)
    assert [f["confidence"] for f in facts] == ["high", "review", "review", "high"]
    assert [f["unit_status"] for f in facts] == [
        "on_page_currency_marker_unverified", "on_page_verified", "on_page_verified", "missing"]


def test_missing_unit_is_filled_only_from_a_single_sibling_scale():
    a = {"unit_scale": "crore", "unit_evidence": "(In crore)", "currency_marker": "rupee_marker", "flags": ""}
    b = {"unit_scale": "", "unit_evidence": "", "currency_marker": "no_unit_line", "flags": "unit_missing_on_page"}
    esf.fill_units_from_siblings([a, b])
    assert b["unit_scale"] == "crore" and "unit_from_sibling_statement" in b["flags"]
    c = {"unit_scale": "million", "unit_evidence": "x", "currency_marker": "rupee_marker", "flags": ""}
    d = {"unit_scale": "", "unit_evidence": "", "currency_marker": "no_unit_line", "flags": ""}
    esf.fill_units_from_siblings([a, c, d])
    assert d["unit_scale"] == ""
