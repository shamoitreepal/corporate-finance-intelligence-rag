"""Legacy command name retained as a safe statement review-queue generator.

The previous implementation embedded company-specific page numbers, assumed
units from company identity and contained inline numeric overrides. Those
shortcuts are not acceptable for the approved provenance-first pipeline.
This module now emits candidate pages for human review; it never emits figures.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from src.extraction.extract_statement_candidates import locate_candidates


def export_review_queue(pdf_root: str | Path, output_csv: str | Path):
    candidates = locate_candidates(pdf_root)
    output = Path(output_csv)
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "document_id", "filename", "relative_path", "pdf_page", "statement_type",
        "unit_evidence", "basis_evidence", "framework_evidence",
        "page_text_excerpt", "review_status",
    ]
    with output.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(candidates)
    return candidates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf-root", default="data/raw/annual_reports")
    parser.add_argument("--output", default="reports/statement_review_queue.csv")
    args = parser.parse_args()
    rows = export_review_queue(args.pdf_root, args.output)
    print(f"Candidate pages written: {len(rows)}")
    print("No financial values or printed units were inferred.")


if __name__ == "__main__":
    main()
