"""Enrich the financial fact review queue with source-page evidence.

The script extracts page-level text, unit phrases, reporting-basis phrases and
candidate-token matches from the supplied annual-report PDFs. It does NOT
approve facts, infer units, or change validation_status.
"""
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

try:
    import pymupdf
except ImportError as exc:  # pragma: no cover
    raise SystemExit("Install PyMuPDF (pymupdf) to enrich the review queue.") from exc

ROOT = Path(__file__).resolve().parents[2]
UNIT_RE = re.compile(
    r"(?:₹|rs[.]?|inr|rupees?|\bI\b|\bH\b|\bK\b)\s*(?:in\s*)?(?:crores?|millions?|lakhs?|thousands?)"
    r"|\b(?:in\s+)?(?:crores?|millions?|lakhs?|thousands?)\b",
    re.I,
)
BASIS_RE = re.compile(r"\b(consolidated|standalone)\b", re.I)
STATEMENT_RE = re.compile(
    r"(balance sheet|statement of profit and loss|statement of cash flows?|cash flow statement)",
    re.I,
)
DATE_RE = re.compile(r"(?:march\s+31|31\s+march)[,\s]+(20\d{2})", re.I)
NUMBER_RE = re.compile(r"(?<![A-Za-z])\(?-?\d[\d,]*(?:\.\d+)?\)?")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def normalize_number(token: str) -> str:
    return re.sub(r"[^0-9.()-]", "", token).replace(",", "")


def enrich(root: Path = ROOT) -> list[dict[str, str]]:
    rows = read_csv(root / "reports" / "financial_fact_value_review.csv")
    manifest = read_csv(root / "reports" / "source_manifest.csv")
    by_key = {(r["ticker"], r["financial_year"]): r for r in manifest}
    page_cache: dict[tuple[str, int], str] = {}
    pdf_cache = {}

    enriched = []
    for row in rows:
        key = (row["ticker"], row["financial_year"])
        source = by_key.get(key)
        page_text = ""
        page_number = int(float(row["pdf_page"])) if row.get("pdf_page") else 0
        if source and page_number > 0:
            relative = source["relative_path"]
            if relative not in pdf_cache:
                pdf_cache[relative] = pymupdf.open(
                    root / "data" / "raw" / "annual_reports" / relative
                )
            document = pdf_cache[relative]
            if page_number <= len(document):
                page_text = document[page_number - 1].get_text("text")

        normalized = re.sub(r"\s+", " ", page_text)
        unit_lines = [
            re.sub(r"\s+", " ", line).strip()
            for line in page_text.splitlines()
            if UNIT_RE.search(line)
        ]
        basis_lines = [
            re.sub(r"\s+", " ", line).strip()
            for line in page_text.splitlines()
            if BASIS_RE.search(line) and (STATEMENT_RE.search(line) or len(line) < 180)
        ]
        label = row.get("matched_label", "")
        label_start = normalized.casefold().find(label.casefold()) if label else -1
        label_found = label_start >= 0
        line_item_context = normalized[label_start:label_start + 500] if label_found else ""
        tokens_after_label = NUMBER_RE.findall(line_item_context) if line_item_context else []

        header_years = [int(value) for value in DATE_RE.findall(normalized[:1600])[:2]]
        expected_year = int(row["financial_year"][2:])
        if len(header_years) >= 2 and header_years[:2] == [expected_year, expected_year - 1]:
            source_year_order = "current_year_first_confirmed_from_page_text"
        elif len(header_years) >= 2 and header_years[:2] == [expected_year - 1, expected_year]:
            source_year_order = "comparative_year_first_confirmed_from_page_text"
        else:
            source_year_order = "year_order_not_resolved_from_text"

        framework_terms = [
            term for term in ("Ind AS", "IFRS", "International Financial Reporting Standards")
            if term.casefold() in normalized.casefold()
        ]

        tokens = [
            part.strip() for part in (row.get("candidate_tokens") or "").split("|")
            if part.strip()
        ]
        normalized_page = normalize_number(normalized)
        token_matches = [
            token for token in tokens
            if normalize_number(token) and normalize_number(token) in normalized_page
        ]

        record = dict(row)
        record.update({
            "source_page_text_available": "yes" if page_text.strip() else "no",
            "matched_label_found_on_source_page": "yes" if label_found else "no",
            "candidate_tokens_found_on_source_page": " | ".join(token_matches),
            "candidate_token_match_count": str(len(token_matches)),
            "line_item_context_from_pdf": line_item_context,
            "numeric_tokens_after_matched_label": " | ".join(tokens_after_label),
            "source_page_header_years": " | ".join(str(value) for value in header_years),
            "source_page_year_order_check": source_year_order,
            "accounting_framework_phrase_candidates": " | ".join(framework_terms),
            "unit_phrase_candidates": " || ".join(unit_lines[:8]),
            "consolidated_standalone_evidence": " || ".join(basis_lines[:8]),
            "source_page_excerpt": normalized[:2200],
            "reviewer_instruction": (
                "Evidence enriched only; confirm consolidated statement, period columns, printed unit, "
                "sign and value against PDF before approval. Do not treat token presence as validation."
            ),
        })
        # Preserve the original review status exactly; never auto-promote.
        enriched.append(record)

    for document in pdf_cache.values():
        document.close()
    return enriched


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="reports/financial_fact_page_evidence.csv")
    args = parser.parse_args()
    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    rows = enrich(ROOT)
    fields = list(rows[0]) if rows else []
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Evidence-enriched rows: {len(rows)}")
    print(f"Output: {output}")
    print("Approved rows unchanged: 0 facts promoted.")


if __name__ == "__main__":
    main()
