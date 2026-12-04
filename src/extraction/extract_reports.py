
from pathlib import Path
import json
import pymupdf


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

REPORT_DIR = PROJECT_ROOT / "data" / "raw" / "annual_reports"
OUTPUT_FILE = PROJECT_ROOT / "data" / "processed" / "extracted_pages.jsonl"


# --------------------------------------------------
# 2. COMPANY CONFIGURATION
# --------------------------------------------------

COMPANIES = {
    "TCS": "TCS",
    "Infosys": "Infosys",
    "Wipro": "Wipro",
    "HCLTech": "HCLTech",
    "Tech_Mahindra": "TechMahindra",
}

YEARS = range(2022, 2027)


# --------------------------------------------------
# 3. EXTRACT TEXT FROM ALL PDF PAGES
# --------------------------------------------------

def extract_reports():

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    total_pdfs = 0
    total_pages = 0
    empty_pages = 0
    failed_pdfs = []

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8",
    ) as output:

        for company, prefix in COMPANIES.items():

            for year in YEARS:

                filename = f"{prefix}_FY{year}.pdf"
                pdf_path = REPORT_DIR / company / filename

                if not pdf_path.exists():
                    failed_pdfs.append(
                        f"{company} FY{year}: PDF not found"
                    )
                    continue

                try:
                    with pymupdf.open(pdf_path) as pdf:

                        pdf_pages = 0

                        for page_number, page in enumerate(
                            pdf,
                            start=1,
                        ):

                            page_text = page.get_text("text").strip()

                            if not page_text:
                                empty_pages += 1

                            record = {
                                "company": company,
                                "financial_year": f"FY{year}",
                                "source_file": filename,
                                "page_number": page_number,
                                "text": page_text,
                                "character_count": len(page_text),
                            }

                            output.write(
                                json.dumps(
                                    record,
                                    ensure_ascii=False,
                                ) + "\n"
                            )

                            total_pages += 1
                            pdf_pages += 1

                        total_pdfs += 1

                        print(
                            f"Extracted: {company} FY{year} "
                            f"({pdf_pages} pages)"
                        )

                except Exception as exc:
                    failed_pdfs.append(
                        f"{company} FY{year}: {str(exc)}"
                    )

    # --------------------------------------------------
    # 4. EXTRACTION SUMMARY
    # --------------------------------------------------

    print("\n========== EXTRACTION SUMMARY ==========")

    print(f"PDFs successfully processed: {total_pdfs}")
    print(f"Total pages extracted:       {total_pages}")
    print(f"Pages with no text:           {empty_pages}")
    print(f"Failed PDFs:                  {len(failed_pdfs)}")

    if failed_pdfs:
        print("\nFailures:")
        for failure in failed_pdfs:
            print(f"- {failure}")

    print("\nOutput saved to:")
    print(OUTPUT_FILE)

    print("========================================")


# --------------------------------------------------
# 5. RUN
# --------------------------------------------------

if __name__ == "__main__":
    extract_reports()
