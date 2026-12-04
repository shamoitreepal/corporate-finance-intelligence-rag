
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "data" / "processed" / "extracted_pages.jsonl"

COMPANY = "HCLTech"
FINANCIAL_YEAR = "FY2024"

START_PAGE = 270
END_PAGE = 300

with open(INPUT, "r", encoding="utf-8") as file:
    for line in file:
        record = json.loads(line)

        if (
            record["company"] != COMPANY
            or record["financial_year"] != FINANCIAL_YEAR
        ):
            continue

        page_number = record["page_number"]

        if START_PAGE <= page_number <= END_PAGE:
            text = re.sub(
                r"\s+", " ", record["text"]
            ).strip()

            print("\n" + "=" * 80)
            print(f"HCLTech FY2024 | PDF PAGE {page_number}")
            print("-" * 80)
            print(text[:2500])

print("\nInspection complete.")
