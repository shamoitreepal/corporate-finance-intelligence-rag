
from pathlib import Path
import csv
import pymupdf


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

REPORT_DIR = PROJECT_ROOT / "data" / "raw" / "annual_reports"
OUTPUT_FILE = PROJECT_ROOT / "reports" / "pdf_audit.csv"


# --------------------------------------------------
# 2. COMPANY AND YEAR SPECIFICATIONS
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
# 3. AUDIT FUNCTION
# --------------------------------------------------

def audit_report(company, prefix, year):

    filename = f"{prefix}_FY{year}.pdf"
    file_path = REPORT_DIR / company / filename

    row = {
        "company": company,
        "financial_year": f"FY{year}",
        "filename": filename,
        "exists": file_path.exists(),
        "pages": 0,
        "readable": False,
        "balance_sheet": False,
        "profit_loss": False,
        "cash_flow": False,
        "error": "",
    }

    if not file_path.exists():
        row["error"] = "PDF file not found"
        return row

    try:
        with pymupdf.open(file_path) as pdf:

            row["pages"] = len(pdf)

            # Extract text from every page.
            text = " ".join(
                page.get_text() for page in pdf
            ).lower()

            # Normalise whitespace.
            text = " ".join(text.split())

            row["readable"] = bool(text.strip())

            # Check consolidated balance sheet.
            row["balance_sheet"] = (
                "consolidated balance sheet" in text
            )

            # Check consolidated profit and loss statement.
            row["profit_loss"] = any(
                phrase in text
                for phrase in [
                    "consolidated statement of profit and loss",
                    "consolidated statement of profit & loss",
                    "results of operations (consolidated)",
                    "consolidated financial results",
                ]
            )

            # Check consolidated cash flow statement.
            row["cash_flow"] = any(
                phrase in text
                for phrase in [
                    "consolidated cash flow",
                    "consolidated statement of cash flow",
                    "consolidated statement of cash flows",
                    "consolidated cash flow statement",
                ]
            )

    except Exception as exc:
        row["error"] = str(exc)

    return row


# --------------------------------------------------
# 4. AUDIT ALL 25 REPORTS
# --------------------------------------------------

def main():

    results = []

    for company, prefix in COMPANIES.items():

        for year in YEARS:

            row = audit_report(
                company=company,
                prefix=prefix,
                year=year,
            )

            results.append(row)

    # --------------------------------------------------
    # 5. SAVE AUDIT RESULTS
    # --------------------------------------------------

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with OUTPUT_FILE.open(
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=results[0].keys(),
        )

        writer.writeheader()
        writer.writerows(results)

    # --------------------------------------------------
    # 6. PRINT SUMMARY
    # --------------------------------------------------

    total = len(results)

    found = sum(
        row["exists"] for row in results
    )

    readable = sum(
        row["readable"] for row in results
    )

    balance_sheets = sum(
        row["balance_sheet"] for row in results
    )

    profit_loss = sum(
        row["profit_loss"] for row in results
    )

    cash_flows = sum(
        row["cash_flow"] for row in results
    )

    print("\n========== PDF AUDIT SUMMARY ==========")

    print(f"Total reports expected: {total}")
    print(f"PDFs found:             {found}")
    print(f"Readable PDFs:          {readable}")
    print(f"Balance sheets found:   {balance_sheets}")
    print(f"Profit & loss found:    {profit_loss}")
    print(f"Cash flow found:        {cash_flows}")

    print("\nReports with failed checks:")

    failed = [
        row for row in results
        if not (
            row["exists"]
            and row["readable"]
            and row["balance_sheet"]
            and row["profit_loss"]
            and row["cash_flow"]
        )
    ]

    if failed:
        for row in failed:
            print(
                f"{row['company']} | "
                f"{row['financial_year']} | "
                f"Balance Sheet: {row['balance_sheet']} | "
                f"P&L: {row['profit_loss']} | "
                f"Cash Flow: {row['cash_flow']} | "
                f"Error: {row['error']}"
            )
    else:
        print("None")

    print("\nAudit saved to:")
    print(OUTPUT_FILE)

    print("=======================================\n")


if __name__ == "__main__":
    main()
