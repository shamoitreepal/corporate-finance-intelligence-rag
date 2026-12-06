"""Search annual-report PDFs for candidate pages behind the statement coverage gaps.

This is a discovery aid only. It never marks a statement or financial value as
verified. Candidate pages must be checked for consolidated basis, statement
identity, units and reporting period before use.
"""
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

try:
    import pymupdf
except ImportError as exc:  # pragma: no cover - local runtime dependency
    raise SystemExit("Install PyMuPDF (pymupdf) to scan annual-report PDFs.") from exc

ROOT = Path(__file__).resolve().parents[2]

# HCLTech FY2024 consolidated P&L has character-substitution in extracted text.
# The page was inspected directly; keep it as a candidate, never auto-approve it.
MANUAL_PAGE_OVERRIDES = {
    ("HCLT", "FY2024", "income_statement"): (288, "Consolidated Statement of Profit and Loss heading is text-encoding corrupted; page manually inspected."),
}

TERM_MAP = {
    "income_statement": [
        "revenue from operations", "profit before tax", "profit for the year",
        "total income", "employee benefits expense",
    ],
    "balance_sheet": [
        "total assets", "total equity", "current assets", "current liabilities",
    ],
    "cash_flow": [
        "net cash generated from operating activities",
        "cash flows from operating activities",
        "net cash from operating activities",
        "cash generated from operations",
    ],
}
HEADING_MAP = {
    "income_statement": ["statement of profit", "profit and loss", "income statement"],
    "balance_sheet": ["balance sheet"],
    "cash_flow": ["cash flow", "cash flows"],
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def scan_page(text: str, statement_type: str) -> tuple[int, int]:
    normalized = re.sub(r"\s+", " ", text).lower()
    term_hits = sum(term in normalized for term in TERM_MAP[statement_type])
    heading_hits = sum(term in normalized for term in HEADING_MAP[statement_type])
    return term_hits, heading_hits


def build_gap_candidates(root: Path = ROOT) -> list[dict[str, str]]:
    gaps = read_csv(root / "reports" / "statement_coverage_gaps.csv")
    manifest = read_csv(root / "reports" / "source_manifest.csv")
    by_key = {(r["ticker"], r["financial_year"]): r for r in manifest}
    output: list[dict[str, str]] = []

    for gap in gaps:
        key = (gap["ticker"], gap["financial_year"])
        source = by_key.get(key)
        if source is None:
            output.append({
                "ticker": key[0], "financial_year": key[1],
                "statement_type": gap["missing_statement_type"],
                "candidate_rank": "", "pdf_page": "", "score": "",
                "term_hits": "", "heading_hits": "", "evidence_excerpt": "",
                "review_status": "source_manifest_row_missing",
            })
            continue

        pdf_path = root / "data" / "raw" / "annual_reports" / source["relative_path"]
        ranked = []
        with pymupdf.open(pdf_path) as document:
            for page_number, page in enumerate(document, start=1):
                text = page.get_text("text")
                if not text.strip():
                    continue
                term_hits, heading_hits = scan_page(text, gap["missing_statement_type"])
                if term_hits >= 2 or (term_hits >= 1 and heading_hits >= 1):
                    score = term_hits * 2 + heading_hits
                    excerpt = re.sub(r"\s+", " ", text).strip()[:700]
                    ranked.append((score, page_number, term_hits, heading_hits, excerpt))

        ranked.sort(key=lambda row: (-row[0], row[1]))

        override = MANUAL_PAGE_OVERRIDES.get(
            (gap["ticker"], gap["financial_year"], gap["missing_statement_type"])
        )
        if override:
            override_page, override_reason = override
            with pymupdf.open(pdf_path) as override_doc:
                if 1 <= override_page <= len(override_doc):
                    override_text = re.sub(
                        r"\s+", " ", override_doc[override_page - 1].get_text("text")
                    ).strip()[:700]
                    ranked = [
                        (10_000, override_page, 0, 0, override_text),
                        *[row for row in ranked if row[1] != override_page],
                    ]

        if not ranked:
            output.append({
                "ticker": key[0], "financial_year": key[1],
                "statement_type": gap["missing_statement_type"],
                "candidate_rank": "", "pdf_page": "", "score": "",
                "term_hits": "", "heading_hits": "", "evidence_excerpt": "",
                "review_status": "no_text_candidate_found_targeted_review_required",
            })
        for rank, (score, page_number, term_hits, heading_hits, excerpt) in enumerate(ranked[:12], start=1):
            output.append({
                "ticker": key[0], "financial_year": key[1],
                "statement_type": gap["missing_statement_type"],
                "candidate_rank": str(rank), "pdf_page": str(page_number),
                "score": str(score), "term_hits": str(term_hits),
                "heading_hits": str(heading_hits), "evidence_excerpt": excerpt,
                "review_status": (
                    "candidate_only_manual_page_inspection_consolidated_basis_and_unit_check_required"
                    if score >= 10_000 else
                    "candidate_only_manual_statement_identity_and_unit_check_required"
                ),
            })
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="reports/statement_gap_search_results.csv")
    args = parser.parse_args()
    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    rows = build_gap_candidates(ROOT)
    fields = list(rows[0]) if rows else []
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Candidate page rows written: {len(rows)}")
    print(f"Output: {output}")
    print("No candidate has been approved or promoted to a financial fact.")


if __name__ == "__main__":
    main()
