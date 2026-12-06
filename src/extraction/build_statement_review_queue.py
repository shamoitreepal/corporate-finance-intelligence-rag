"""Build a human-review queue of consolidated financial statement pages.

This script deliberately does not turn OCR text into approved financial facts.
It identifies likely statement pages and preserves the extracted source text so
an analyst can verify labels, values, units and PDF page references.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATEMENT_PATTERNS = {
    "balance_sheet": re.compile(r"\bconsolidated\s+balance\s+sheet\b|\bconsolidated\s+statement\s+of\s+financial\s+position\b", re.I),
    "income_statement": re.compile(r"\bconsolidated\s+statement\s+of\s+profit\s+and\s+loss\b|\bconsolidated\s+statement\s+of\s+profit\s+or\s+loss\b", re.I),
    "cash_flow": re.compile(r"\bconsolidated\s+statement\s+of\s+cash\s+flows?\b", re.I),
}
UNIT_PATTERN = re.compile(
    r"(?:₹|INR|Rs\.?|`|\u20b9)\s*(?:in\s*)?(?:crores?|lakhs?|millions?|billions?)|"
    r"(?:in\s*)?(?:₹|INR|Rs\.?|`|\u20b9)\s*(?:crores?|lakhs?|millions?|billions?)",
    re.I,
)


def _normalise_heading_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def build_queue(extracted_jsonl: str | Path, manifest_csv: str | Path) -> list[dict]:
    with Path(manifest_csv).open("r", encoding="utf-8-sig", newline="") as f:
        manifest_rows = list(csv.DictReader(f))
    manifest_by_id = {r.get("document_id"): r for r in manifest_rows}

    records = []
    with Path(extracted_jsonl).open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            text = r.get("text") or ""
            if not text.strip():
                continue
            # Only inspect the heading area; references in notes/TOCs are excluded.
            heading_area = "\n".join(text.splitlines()[:18])
            if re.search(r"\bstandalone\b", heading_area, re.I):
                continue
            for statement_type, pattern in STATEMENT_PATTERNS.items():
                if pattern.search(heading_area):
                    doc = manifest_by_id.get(r.get("document_id"), {})
                    unit_match = UNIT_PATTERN.search(heading_area)
                    records.append({
                        "company": r.get("company", ""),
                        "ticker": doc.get("ticker", r.get("ticker", "")),
                        "financial_year": r.get("financial_year", ""),
                        "statement_type": statement_type,
                        "document_id": r.get("document_id", ""),
                        "source_file": r.get("source_file", ""),
                        "pdf_page": r.get("pdf_page", ""),
                        "printed_page": r.get("printed_page") or "",
                        "unit_evidence": unit_match.group(0) if unit_match else "",
                        "reporting_basis": "consolidated_heading_detected",
                        "accounting_framework": "Ind AS - verify on report",
                        "value_as_printed": "",
                        "line_item": "",
                        "validation_status": "",
                        "review_status": "REVIEW_REQUIRED",
                        "source_text": text,
                    })
                    break
    return sorted(records, key=lambda x: (x["ticker"], x["financial_year"], x["statement_type"], int(x["pdf_page"])))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="data/processed/text/extracted_pages.jsonl")
    parser.add_argument("--manifest", default="reports/source_manifest.csv")
    parser.add_argument("--output", default="reports/statement_page_review_queue.csv")
    args = parser.parse_args()

    rows = build_queue(ROOT / args.input, ROOT / args.manifest)
    out = ROOT / args.output
    out.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0]) if rows else [
        "company", "ticker", "financial_year", "statement_type", "document_id",
        "source_file", "pdf_page", "printed_page", "unit_evidence",
        "reporting_basis", "accounting_framework", "value_as_printed",
        "line_item", "validation_status", "review_status", "source_text",
    ]
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Consolidated statement page candidates: {len(rows)}")
    print(f"Output: {out}")
    print("No financial values were approved or inferred. Human verification is required.")


if __name__ == "__main__":
    main()
