"""Print a bounded page range for one annual report; import-safe."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "data" / "processed" / "text" / "extracted_pages.jsonl"
COMPANY = "HCLTech"
FINANCIAL_YEAR = "FY2024"
START_PAGE = 270
END_PAGE = 300


def inspect_remaining_statements(
    input_file: str | Path = INPUT,
    company: str = COMPANY,
    financial_year: str = FINANCIAL_YEAR,
    start_page: int = START_PAGE,
    end_page: int = END_PAGE,
) -> list[dict]:
    if start_page < 1 or end_page < start_page:
        raise ValueError("Page range must be positive and end_page >= start_page.")
    path = Path(input_file)
    if not path.is_file():
        raise FileNotFoundError(f"Extracted page JSONL not found: {path}")
    matches = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at line {line_number}: {exc}") from exc
            page = record.get("page_number")
            if (record.get("company") == company
                    and record.get("financial_year") == financial_year
                    and isinstance(page, int) and start_page <= page <= end_page):
                matches.append(record)
    return matches


def main() -> None:
    rows = inspect_remaining_statements()
    for row in rows:
        text = re.sub(r"\\s+", " ", str(row.get("text", ""))).strip()
        print("\\n" + "=" * 80)
        print(f"{COMPANY} | {FINANCIAL_YEAR} | PDF PAGE {row['page_number']}")
        print("-" * 80)
        print(text[:2500])
    print("\\nInspection complete.")


if __name__ == "__main__":
    main()
