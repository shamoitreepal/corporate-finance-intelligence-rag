import json
from pathlib import Path

import pymupdf

from src.data_collection.build_manifest import build_manifest
from src.extraction.extract_statement_candidates import locate_candidates
from src.rag.section_chunking import section_aware_chunks


def test_manifest_records_stable_hash_and_page_count(tmp_path):
    pdf_root = tmp_path / "pdfs"
    pdf_root.mkdir()
    pdf = pdf_root / "TCS_FY2025.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Annual Report FY2025")
    document.save(pdf)
    document.close()

    first = build_manifest(pdf_root, tmp_path / "manifest1.csv")
    second = build_manifest(pdf_root, tmp_path / "manifest2.csv")
    assert first[0]["sha256"] == second[0]["sha256"]
    assert first[0]["document_id"] == second[0]["document_id"]
    assert first[0]["pages"] == 1
    assert first[0]["text_extractable"] is True


def test_statement_candidate_locator_never_marks_page_verified(tmp_path):
    pdf_root = tmp_path / "pdfs"
    pdf_root.mkdir()
    pdf = pdf_root / "TCS_FY2025.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Consolidated Balance Sheet\n(₹ in crore)\nTotal assets 100")
    document.save(pdf)
    document.close()

    rows = locate_candidates(pdf_root)
    assert len(rows) == 1
    assert rows[0]["statement_type"] == "balance_sheet"
    assert rows[0]["document_id"]
    assert rows[0]["review_status"] == "candidate_not_verified"


def test_chunker_excludes_brsr_and_uses_project_ticker_ids():
    records = [
        {"company":"TCS","financial_year":"FY2025","source_file":"a.pdf",
         "page_number":1,"document_id":"doc1","text":"Management Discussion and Analysis\n" + "management " * 350},
        {"company":"TCS","financial_year":"FY2025","source_file":"a.pdf",
         "page_number":2,"text":"Business Responsibility and Sustainability Report\n" + "brsr " * 350},
    ]
    chunks = section_aware_chunks(records, min_tokens=300, max_tokens=500, overlap_tokens=50)
    assert chunks
    assert all("BRSR" not in chunk["text"] for chunk in chunks)
    assert all(chunk["chunk_id"].startswith("TCS_FY2025_") for chunk in chunks)
    assert all(chunk["document_id"] == "doc1" for chunk in chunks)


def test_pdf_page_extraction_removes_repeated_headers_and_preserves_printed_page(tmp_path):
    from src.extraction.extract_reports import extract_pdf_pages

    pdf = tmp_path / "sample.pdf"
    document = pymupdf.open()
    for number in range(1, 4):
        page = document.new_page()
        page.insert_text((72, 30), "TCS Annual Report FY2025")
        page.insert_text((72, 120), f"Management Discussion and Analysis page content {number}")
        page.insert_text((72, 810), str(number))
    document.save(pdf)
    document.close()

    pages = extract_pdf_pages(pdf)
    assert len(pages) == 3
    assert all("TCS Annual Report" not in page["text"] for page in pages)
    assert [page["printed_page"] for page in pages] == ["1", "2", "3"]
    assert sum(page["header_footer_lines_removed"] for page in pages) >= 3


def test_report_filename_match_handles_hcltech_nse_symbol():
    from src.extraction.extract_reports import _report_candidates

    company = {
        "ticker": "HCLT",
        "legal_name": "HCL Technologies Limited",
        "nse_symbol": "HCLTECH",
    }
    pdf = Path("annual_reports/HCLTech_FY2025.pdf")
    assert _report_candidates([pdf], company, 2025) == [pdf]
