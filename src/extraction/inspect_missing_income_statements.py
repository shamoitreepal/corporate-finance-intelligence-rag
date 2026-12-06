"""Print likely income-statement pages for a fixed review list.

Importing this module is safe; file access occurs only when the function or CLI runs.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "data" / "processed" / "text" / "extracted_pages.jsonl"
MISSING = {
    ("HCLTech", "FY2024"), ("TCS", "FY2023"),
    ("Tech_Mahindra", "FY2024"), ("Wipro", "FY2025"), ("Wipro", "FY2026"),
}
TERMS = (
    "revenue from operations", "other income", "total income",
    "total expenses", "profit before tax", "profit for the year",
    "earnings per share",
)


def inspect_missing_income_statements(input_file: str | Path = INPUT) -> dict:
    path = Path(input_file)
    if not path.is_file():
        raise FileNotFoundError(f"Extracted page JSONL not found: {path}")
    results = {key: [] for key in MISSING}
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at line {line_number}: {exc}") from exc
            key = (record.get("company"), record.get("financial_year"))
            if key not in MISSING:
                continue
            text = re.sub(r"\\s+", " ", str(record.get("text", ""))).lower()
            score = sum(term in text for term in TERMS)
            if score >= 3:
                results[key].append((score, record.get("page_number"), record.get("text", "")))
    for pages in results.values():
        pages.sort(key=lambda item: item[0], reverse=True)
    return results


def main() -> None:
    results = inspect_missing_income_statements()
    for key, pages in results.items():
        print(f"\\n{'=' * 65}\\n{key[0]} | {key[1]}")
        for score, page, text in pages[:5]:
            print(f"\\nPDF page: {page} | Score: {score}")
            print(re.sub(r"\\s+", " ", str(text))[:650])
    print("\\nInspection complete.")


if __name__ == "__main__":
    main()
