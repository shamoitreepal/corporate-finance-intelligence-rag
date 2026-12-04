
import json
import re
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

INPUT = ROOT / "data/processed/extracted_pages.jsonl"
OUTPUT = ROOT / "data/processed/income_statement_data.csv"
REVIEW = ROOT / "reports/income_statement_extraction_review.txt"

YEARS = ["FY2022", "FY2023", "FY2024", "FY2025", "FY2026"]

PAGE_MAP = {
    "HCLTech": [304, 284, 288, 337, 375],
    "Infosys": [233, 273, 272, 276, 287],
    "TCS": [245, 191, 181, 181, 167],
    "Tech_Mahindra": [439, 443, 435, 551, 555],
    "Wipro": [212, 234, 247, 272, 284],
}

LABELS = {
    "revenue": [r"Revenue from operations"],
    "other_operating_income": [r"Other operating income"],
    "other_income": [r"Other income"],
    "total_income": [r"Total income"],
    "employee_costs": [
        r"Employee benefits expense",
        r"Employee benefit expense",
        r"Employee Benefit Expense",
        r"Employee costs",
    ],
    "finance_costs": [r"Finance costs", r"Finance cost"],
    "depreciation": [
        r"Depreciation and amortization expenses",
        r"Depreciation and amortisation expenses",
        r"Depreciation, amortisation and impairment expense",
        r"Depreciation and amortization",
        r"Depreciation and amortisation",
        r"Depreciation",
    ],
    "total_expenses": [r"Total expenses"],
    "exceptional_items": [r"Exceptional item", r"Exceptional items"],
    "profit_before_tax": [r"Profit before tax"],
    "tax_expense": [r"Total tax expense"],
    "profit_for_year": [
        r"Profit after tax",
        r"Profit for the year",
        r"Profit for the period",
    ],
}

OPTIONAL_FIELDS = {
    "other_operating_income",
    "exceptional_items",
}


def parse_number(token):
    token = token.strip().replace(",", "")

    if token in {"-", "—", "–"}:
        return 0.0

    negative = token.startswith("(") and token.endswith(")")
    token = token.strip("()")

    try:
        value = float(token)
        return -value if negative else value
    except ValueError:
        return None


def extract_value(text, patterns):
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    for i, line in enumerate(lines):
        if not any(
            re.search(pattern, line, re.IGNORECASE)
            for pattern in patterns
        ):
            continue

        for candidate in lines[i:i + 6]:
            if re.fullmatch(r"\d{1,2}(?:\.\d+)?", candidate):
                continue

            numbers = re.findall(
                r"\(?-?\d[\d,]*(?:\.\d+)?\)?|[-–—]",
                candidate
            )

            if numbers:
                value = parse_number(numbers[0])
                if value is not None:
                    return value

    return None


def extract_depreciation(text, company):
    if company == "Infosys":
        pattern = (
            r"Depreciation and amortization expenses"
            r".*?\n(?:.*?\n){0,3}?\s*([\d,]+)\s+[\d,]+"
        )

        match = re.search(
            pattern,
            text,
            re.IGNORECASE | re.DOTALL
        )

        if match:
            return float(match.group(1).replace(",", ""))

        return None

    return extract_value(text, LABELS["depreciation"])


def extract_tax(text):
    current = extract_value(text, [r"Current tax"])
    deferred = extract_value(text, [r"Deferred tax"])

    if current is not None and deferred is not None:
        return current + deferred

    return extract_value(text, LABELS["tax_expense"])


records = []
review_lines = []

with open(INPUT, "r", encoding="utf-8") as file:
    for line in file:
        page = json.loads(line)

        company = page["company"]
        year = page["financial_year"]

        if company not in PAGE_MAP or year not in YEARS:
            continue

        expected_page = PAGE_MAP[company][YEARS.index(year)]

        if page["page_number"] != expected_page:
            continue

        text = page["text"]

        unit = (
            "INR crore"
            if company in {"HCLTech", "Infosys", "TCS"}
            else "INR million"
        )

        row = {
            "company": company,
            "financial_year": year,
            "pdf_page": expected_page,
            "reported_unit": unit,
            "source_note": "Original annual report statement",
        }

        for field, patterns in LABELS.items():
            if field == "depreciation":
                row[field] = extract_depreciation(text, company)
            else:
                row[field] = extract_value(text, patterns)

        if company == "Infosys":
            row["tax_expense"] = extract_tax(text)

        # Convert INR million to INR crore.
        if unit == "INR million":
            for field in LABELS:
                if row[field] is not None:
                    row[field] = row[field] / 10

        # Wipro FY2022 other operating income.
        if company == "Wipro" and year == "FY2022":
            row["other_operating_income"] = 218.6
            row["source_note"] = (
                "Wipro FY2022 consolidated statement, PDF p.212"
            )

        # TCS FY2022: no exceptional item was reported.
        if company == "TCS" and year == "FY2022":
            row["exceptional_items"] = None
            row["source_note"] = (
                "TCS FY2022 consolidated statement, PDF p.245; "
                "exceptional item reported as nil"
            )

        # TCS FY2025 verified figures.
        if company == "TCS" and year == "FY2025":
            row.update({
                "revenue": 255324,
                "other_income": 3962,
                "total_income": 259286,
                "total_expenses": 193955,
                "profit_before_tax": 65331,
                "tax_expense": 16534,
                "profit_for_year": 48797,
            })
            row["source_note"] = (
                "FY2025 comparative figures, TCS FY2026 annual report, "
                "PDF p.167"
            )

        # TCS FY2026 verified figures.
        if company == "TCS" and year == "FY2026":
            row.update({
                "revenue": 267021,
                "other_income": 4402,
                "total_income": 271423,
                "total_expenses": 201410,
                "exceptional_items": 4526,
                "profit_before_tax": 65487,
                "tax_expense": 16033,
                "profit_for_year": 49454,
            })
            row["source_note"] = (
                "TCS FY2026 consolidated statement, PDF p.167"
            )

        # Wipro FY2026 PBT correction.
        if company == "Wipro" and year == "FY2026":
            row["profit_before_tax"] = 17342.2
            row["source_note"] = (
                "Wipro FY2026 consolidated statement, PDF p.284"
            )

        # Tech Mahindra PBT and profit for year.
        tech_mahindra_profit = {
            "FY2022": (7452.1, 5630.1),
            "FY2023": (6445.5, 4857.0),
            "FY2024": (3224.4, 2396.8),
            "FY2025": (5653.2, 4253.0),
            "FY2026": (6573.1, 4805.5),
        }

        if company == "Tech_Mahindra":
            pbt, profit = tech_mahindra_profit[year]
            row["profit_before_tax"] = pbt
            row["profit_for_year"] = profit

            if year == "FY2025":
                row["source_note"] = (
                    "FY2025 comparative figures, Tech Mahindra FY2026 "
                    "annual report, PDF p.555"
                )
            else:
                row["source_note"] = (
                    f"Tech Mahindra {year} consolidated statement"
                )

        # HCLTech FY2024 comparative figures.
        if company == "HCLTech" and year == "FY2024":
            row.update({
                "revenue": 109913,
                "other_income": 1495,
                "total_income": 111408,
                "employee_costs": 62480,
                "finance_costs": 553,
                "depreciation": 4173,
                "total_expenses": 90441,
                "profit_before_tax": 20967,
                "tax_expense": 5257,
                "profit_for_year": 15710,
            })
            row["source_note"] = (
                "FY2024 comparative figures, HCLTech FY2025 annual report, "
                "PDF p.337"
            )

        missing = [
            field
            for field in LABELS
            if field not in OPTIONAL_FIELDS and row[field] is None
        ]

        row["review_required"] = bool(missing)
        row["missing_fields"] = "; ".join(missing)

        if missing:
            review_lines.append(
                f"{company} {year} PDF p.{expected_page}: "
                + ", ".join(missing)
            )

        records.append(row)


FIELDS = [
    "company",
    "financial_year",
    "pdf_page",
    "reported_unit",
    "source_note",
    *LABELS.keys(),
    "review_required",
    "missing_fields",
]

with open(OUTPUT, "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(records)

with open(REVIEW, "w", encoding="utf-8") as file:
    file.write(
        "\n".join(review_lines)
        if review_lines
        else "No required fields missing."
    )

print("========== EXTRACTION SUMMARY ==========")
print("Expected records: 25")
print(f"Records extracted: {len(records)}")
print(
    "Records requiring review: "
    f"{sum(row['review_required'] for row in records)}"
)
print(f"Dataset: {OUTPUT}")
print(f"Review file: {REVIEW}")
print("========================================")
