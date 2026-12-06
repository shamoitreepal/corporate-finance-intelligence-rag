
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "data" / "processed" / "extracted_pages.jsonl"

MISSING = {
    ("HCLTech", "FY2024"),
    ("TCS", "FY2023"),
    ("Tech_Mahindra", "FY2024"),
    ("Wipro", "FY2025"),
    ("Wipro", "FY2026"),
}

TERMS = [
    "revenue from operations",
    "other income",
    "total income",
    "total expenses",
    "profit before tax",
    "profit for the year",
    "earnings per share",
]

results = {key: [] for key in MISSING}

with open(INPUT, "r", encoding="utf-8") as f:
    for line in f:
        record = json.loads(line)

        key = (record["company"], record["financial_year"])

        if key not in MISSING:
            continue

        text = re.sub(r"\s+", " ", record["text"]).lower()

        score = sum(term in text for term in TERMS)

        if score >= 3:
            results[key].append(
                (score, record["page_number"], record["text"])
            )

for key, pages in results.items():
    print(f"\n{'=' * 65}")
    print(f"{key[0]} | {key[1]}")

    pages.sort(reverse=True, key=lambda x: x[0])

    for score, page, text in pages[:5]:
        print(f"\nPDF page: {page} | Score: {score}")
        print(re.sub(r"\s+", " ", text)[:650])

print("\nInspection complete.")
