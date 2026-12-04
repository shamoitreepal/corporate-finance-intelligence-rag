
import json
import re
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = ROOT / "data" / "processed" / "extracted_pages.jsonl"

HEADING_PATTERNS = [
    r"consolidated statement of profit and loss",
    r"consolidated statement of profit or loss",
    r"consolidated income statement",
    r"consolidated statement of operations",
]

FINANCIAL_TERMS = [
    "revenue from operations",
    "total income",
    "total expenses",
    "profit before tax",
    "profit for the year",
    "earnings per share",
]


def score_page(text):

    text = re.sub(r"\s+", " ", text.lower())

    score = 0
    heading_found = False

    for pattern in HEADING_PATTERNS:
        if re.search(pattern, text):
            score += 15
            heading_found = True
            break

    if not heading_found:
        return 0

    for term in FINANCIAL_TERMS:
        if term in text:
            score += 2

    if "notes forming part" in text:
        score -= 10

    if "independent auditor" in text:
        score -= 10

    if "expense recognized in the consolidated statement" in text:
        score -= 10

    return score


def main():

    reports = defaultdict(list)

    with open(INPUT_FILE, "r", encoding="utf-8") as file:

        for line in file:

            if not line.strip():
                continue

            record = json.loads(line)

            score = score_page(record["text"])

            if score > 0:

                reports[
                    (record["company"], record["financial_year"])
                ].append({
                    "page": record["page_number"],
                    "score": score,
                    "text": re.sub(
                        r"\s+", " ", record["text"]
                    )[:450],
                })

    print("\n========== CONSOLIDATED INCOME STATEMENT AUDIT ==========\n")

    for company in sorted({key[0] for key in reports}):

        for year in sorted(
            {key[1] for key in reports if key[0] == company}
        ):

            candidates = sorted(
                reports[(company, year)],
                key=lambda x: (-x["score"], x["page"])
            )

            print(f"\n{company} | {year}")

            for candidate in candidates[:3]:

                print(
                    f"\nPDF page: {candidate['page']} "
                    f"| Score: {candidate['score']}"
                )

                print(candidate["text"])

    print("\n========== SUMMARY ==========")

    print(f"Reports with candidate pages: {len(reports)} / 25")

    missing = []

    companies = [
        "TCS", "Infosys", "Wipro",
        "HCLTech", "Tech_Mahindra"
    ]

    years = [
        "FY2022", "FY2023", "FY2024",
        "FY2025", "FY2026"
    ]

    for company in companies:
        for year in years:
            if (company, year) not in reports:
                missing.append(f"{company} {year}")

    print("Reports requiring manual inspection:")

    for item in missing:
        print("-", item)

    print("\nNote: These are ranked candidates, not verified statements.")


if __name__ == "__main__":
    main()
