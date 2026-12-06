"""Backward-compatible entry point for statement-page candidate location."""
from __future__ import annotations

from pathlib import Path

from src.extraction.extract_statement_candidates import locate_candidates, write_candidates


def locate_statement_pages(pdf_root: str | Path, output_csv: str | Path):
    rows = locate_candidates(pdf_root)
    write_candidates(rows, output_csv)
    return rows


if __name__ == "__main__":
    rows = locate_statement_pages("data/raw/annual_reports", "reports/statement_page_candidates.csv")
    print(f"Candidate pages: {len(rows)} (human review required)")
