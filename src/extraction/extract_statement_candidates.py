
"""Create a focused inventory of likely primary financial statement pages."""
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

import pymupdf

from src.data_collection.build_manifest import document_id_for_file

PATTERNS = {
    "balance_sheet": re.compile(
        r"^(?:consolidated\s+)?(?:balance\s+sheet|statement\s+of\s+financial\s+position)\s*$",
        re.I,
    ),
    "income_statement": re.compile(
        r"^(?:consolidated\s+)?(?:statement\s+of\s+)?profit\s+and\s+loss"
        r"|^statement\s+of\s+profit\s+or\s+loss\s*$",
        re.I,
    ),
    "cash_flow": re.compile(
        r"^(?:consolidated\s+)?(?:statement\s+of\s+)?cash\s+flows?$"
        r"|^cash\s+flow\s+statement\s*$",
        re.I,
    ),
}

UNIT_PATTERN = re.compile(
    r"(?:₹|INR|Rs\.?)\s*(?:in\s+)?(?:crores?|lakhs?|millions?|billions?)"
    r"|(?:amounts?|figures?)\s+in\s+(?:crores?|lakhs?|millions?|billions?)",
    re.I,
)


def locate_candidates(pdf_root: str | Path) -> list[dict]:
    root = Path(pdf_root)
    if not root.is_dir():
        raise FileNotFoundError(f"PDF directory does not exist: {root}")

    results = []

    for pdf in sorted(root.rglob("*.pdf")):
        try:
            document_id = document_id_for_file(pdf)

            with pymupdf.open(pdf) as document:
                for page_number, page in enumerate(document, start=1):
                    text = page.get_text("text") or ""
                    if not text.strip():
                        continue

                    lines = [
                        re.sub(r"\s+", " ", line).strip(" :|-")
                        for line in text.splitlines()
                        if line.strip()
                    ]

                    # Only inspect the first 15 non-empty lines for a heading.
                    heading_text = "\n".join(lines[:15])

                    for statement_type, pattern in PATTERNS.items():
                        matches = [
                            line for line in lines[:15]
                            if pattern.fullmatch(line)
                        ]

                        if not matches:
                            continue

                        consolidated = bool(
                            re.search(r"\bconsolidated\b", heading_text, re.I)
                        )
                        standalone = bool(
                            re.search(r"\bstandalone\b", heading_text, re.I)
                        )

                        results.append({
                            "document_id": document_id,
                            "filename": pdf.name,
                            "relative_path": pdf.relative_to(root).as_posix(),
                            "pdf_page": page_number,
                            "statement_type": statement_type,
                            "heading_evidence": matches[0],
                            "unit_evidence": (
                                UNIT_PATTERN.search(text).group(0)
                                if UNIT_PATTERN.search(text) else ""
                            ),
                            "basis_evidence": (
                                "Consolidated" if consolidated
                                else "Standalone" if standalone else ""
                            ),
                            "page_text_excerpt": " ".join(text.split())[:1200],
                            "review_status": "candidate_not_verified",
                            "error": "",
                        })

        except Exception as exc:
            results.append({
                "document_id": "",
                "filename": pdf.name,
                "relative_path": pdf.relative_to(root).as_posix(),
                "review_status": "pdf_read_error",
                "error": str(exc),
            })

    return results



def write_candidates(rows: list[dict], output_csv: str | Path) -> Path:
    """Write candidate pages with a stable schema; candidates remain unverified."""
    fields = [
        "document_id", "filename", "relative_path", "pdf_page",
        "statement_type", "heading_evidence", "unit_evidence",
        "basis_evidence", "page_text_excerpt", "review_status", "error",
    ]
    output = Path(output_csv)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return output



def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf-root", default="data/raw/annual_reports")
    parser.add_argument(
        "--output", default="reports/statement_page_candidates.csv"
    )
    args = parser.parse_args()

    rows = locate_candidates(args.pdf_root)

    write_candidates(rows, args.output)

    print(f"Candidate pages: {len(rows)}")
    print(f"Output: {args.output}")
    print("Candidates still require human verification.")


if __name__ == "__main__":
    main()
