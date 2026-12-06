from scripts.audit_financial_fact_candidates import number_found, page_unit, norm_text


def test_number_found_handles_pdf_spacing_and_commas():
    assert number_found("48,041", "Total current assets\n48,041")
    assert number_found("48041", "Total current assets 48 041")


def test_number_found_rejects_absent_value():
    assert not number_found("999", "Total current assets 48,041")


def test_page_unit_detects_common_annual_report_formats():
    assert page_unit("All amounts in crores of rupees") == "INR crore"
    assert page_unit("Consolidated Balance Sheet in ₹ crore") == "INR crore"
    assert page_unit("` in Million") == "INR million"
    assert page_unit("(₹ in millions)") == "INR million"


def test_normalisation():
    assert norm_text("Total current assets") == "total current assets"
