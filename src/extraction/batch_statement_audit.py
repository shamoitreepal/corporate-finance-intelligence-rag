
import re
import csv
from pathlib import Path

import pymupdf

PDF_ROOT = Path("data/raw/annual_reports")
OUTPUT = Path("reports/statement_batch_audit_v2.csv")
TOP_CANDIDATES = 3

STATEMENTS = {
    "balance_sheet": {
        "headings": [
            r"consolidated\s+balance\s+sheet",
            r"balance\s+sheet",
            r"statement\s+of\s+financial\s+position",
        ],
        "items": [
            "total assets", "total equity", "total liabilities",
            "current assets", "non-current assets",
            "equity and liabilities", "total equity and liabilities",
        ],
    },
    "income_statement": {
        "headings": [
            r"consolidated\s+statement\s+of\s+profit\s+and\s+loss",
            r"statement\s+of\s+profit\s+and\s+loss",
            r"statement\s+of\s+profit\s+or\s+loss",
            r"statement\s+of\s+income",
        ],
        "items": [
            "revenue from operations", "total income",
            "profit before tax", "profit for the year",
            "profit for the period", "total expenses",
        ],
    },
    "cash_flow": {
        "headings": [
            r"consolidated\s+statement\s+of\s+cash\s+flows?",
            r"statement\s+of\s+cash\s+flows?",
            r"cash\s+flow\s+statement",
        ],
        "items": [
            "operating activities", "investing activities",
            "financing activities", "cash and cash equivalents",
            "net cash generated", "net cash from operating",
        ],
    },
}

EXCLUDE = [
    "management discussion and analysis",
    "independent auditor",
    "notes to the consolidated financial statements",
    "notes to financial statements",
    "table of contents",
    "contents",
    "directors' report",
    "directors report",
    "business responsibility",
]


def clean(text):
    text = text.lower()
    text = re.sub(r"[\u2010-\u2015]", "-", text)
    return re.sub(r"\s+", " ", text).strip()


def evaluate_page(text, statement_type):
    full = clean(text)
    if not full:
        return None

    # Search for the statement heading near the beginning of the page.
    top = full[:max(1800, int(len(full) * 0.35))]

    heading_match = None
    for pattern in STATEMENTS[statement_type]["headings"]:
        match = re.search(pattern, top)
        if match:
            heading_match = match.group(0)
            break

    if not heading_match:
        return None

    # Reject pages whose opening text identifies another report section.
    opening = full[:700]
    if any(term in opening for term in EXCLUDE):
        return None

    # Require multiple statement-specific line items.
    matched_items = [
        item for item in STATEMENTS[statement_type]["items"]
        if item in full
    ]

    if len(matched_items) < 2:
        return None

    # A primary statement page should contain a meaningful amount of
    # numerical data, not just a heading or table-of-contents reference.
    number_count = len(re.findall(
        r"(?<![a-z])(?:\(?-?\d[\d,]*(?:\.\d+)?\)?)(?![a-z])",
        full
    ))

    if number_count < 8:
        return None

    score = (
        10
        + min(len(matched_items), 6) * 3
        + min(number_count, 40) // 5
    )

    if "consolidated" in opening:
        score += 3

    if re.search(r"(₹|inr|rupees|crores?|lakhs?)", full):
        score += 2

    return {
        "score": score,
        "heading": heading_match,
        "matched_items": "; ".join(matched_items),
        "number_count": number_count,
        "consolidated_indicator": (
            "yes" if "consolidated" in opening else "not detected"
        ),
        "unit_evidence": (
            "yes" if re.search(
                r"(₹|inr|rupees|crores?|lakhs?)", full
            ) else "not detected"
        ),
        "excerpt": re.sub(r"\s+", " ", text)[:1000],
    }


def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    pdfs = sorted(PDF_ROOT.rglob("*.pdf"))

    rows = []

    for pdf in pdfs:
        print(f"Scanning: {pdf.name}")

        try:
            with pymupdf.open(pdf) as document:
                for statement_type in STATEMENTS:
                    candidates = []

                    for page_index, page in enumerate(document):
                        text = page.get_text("text") or ""
                        result = evaluate_page(text, statement_type)

                        if result:
                            candidates.append({
                                "filename": pdf.name,
                                "relative_path": str(
                                    pdf.relative_to(PDF_ROOT)
                                ),
                                "statement_type": statement_type,
                                "pdf_page": page_index + 1,
                                **result,
                            })

                    candidates.sort(
                        key=lambda x: x["score"], reverse=True
                    )

                    if candidates:
                        for rank, candidate in enumerate(
                            candidates[:TOP_CANDIDATES], start=1
                        ):
                            candidate["rank"] = rank
                            candidate["candidate_count"] = len(candidates)
                            candidate["review_status"] = (
                                "TOP CANDIDATE - VERIFY"
                                if rank == 1 else "ALTERNATIVE"
                            )
                            rows.append(candidate)
                    else:
                        rows.append({
                            "filename": pdf.name,
                            "relative_path": str(
                                pdf.relative_to(PDF_ROOT)
                            ),
                            "statement_type": statement_type,
                            "pdf_page": "",
                            "score": 0,
                            "heading": "",
                            "matched_items": "",
                            "number_count": 0,
                            "consolidated_indicator": "",
                            "unit_evidence": "",
                            "excerpt": "",
                            "rank": "",
                            "candidate_count": 0,
                            "review_status": "NO STRONG CANDIDATE",
                        })

        except Exception as exc:
            print(f"ERROR: {pdf.name}: {exc}")

    fields = [
        "filename", "relative_path", "statement_type",
        "pdf_page", "score", "heading", "matched_items",
        "number_count", "consolidated_indicator", "unit_evidence",
        "rank", "candidate_count", "review_status", "excerpt",
    ]

    with OUTPUT.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print("\nBATCH AUDIT COMPLETE")
    print(f"PDFs scanned: {len(pdfs)}")
    print(f"Output rows: {len(rows)}")
    print(f"Saved: {OUTPUT}")


if __name__ == "__main__":
    main()
