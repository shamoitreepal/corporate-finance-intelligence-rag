
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

INPUT = ROOT / "data/processed/income_statement_data.csv"
OUTPUT = ROOT / "data/processed/financial_ratios.csv"


def number(row, field):
    value = row.get(field, "")
    return float(value) if value not in ("", None) else None


def ratio(numerator, denominator):
    if numerator is None or denominator is None or denominator == 0:
        return None
    return (numerator / denominator) * 100


with open(INPUT, "r", encoding="utf-8-sig", newline="") as file:
    records = list(csv.DictReader(file))

records.sort(key=lambda row: (row["company"], row["financial_year"]))

results = []
previous_revenue = {}

for row in records:
    company = row["company"]
    year = row["financial_year"]

    revenue = number(row, "revenue")
    total_expenses = number(row, "total_expenses")
    profit_before_tax = number(row, "profit_before_tax")
    profit_for_year = number(row, "profit_for_year")
    employee_costs = number(row, "employee_costs")
    finance_costs = number(row, "finance_costs")
    depreciation = number(row, "depreciation")

    prior_revenue = previous_revenue.get(company)

    revenue_growth = None
    if prior_revenue is not None and prior_revenue != 0 and revenue is not None:
        revenue_growth = ((revenue / prior_revenue) - 1) * 100

    results.append({
        "company": company,
        "financial_year": year,
        "revenue_growth_pct": revenue_growth,
        "pbt_margin_pct": ratio(profit_before_tax, revenue),
        "profit_for_year_margin_pct": ratio(profit_for_year, revenue),
        "total_expenses_to_revenue_pct": ratio(total_expenses, revenue),
        "employee_cost_to_revenue_pct": ratio(employee_costs, revenue),
        "finance_cost_to_revenue_pct": ratio(finance_costs, revenue),
        "depreciation_to_revenue_pct": ratio(depreciation, revenue),
    })

    previous_revenue[company] = revenue


fields = [
    "company",
    "financial_year",
    "revenue_growth_pct",
    "pbt_margin_pct",
    "profit_for_year_margin_pct",
    "total_expenses_to_revenue_pct",
    "employee_cost_to_revenue_pct",
    "finance_cost_to_revenue_pct",
    "depreciation_to_revenue_pct",
]

with open(OUTPUT, "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=fields)
    writer.writeheader()

    for row in results:
        output_row = {"company": row["company"], "financial_year": row["financial_year"]}

        for field in fields[2:]:
            value = row[field]
            output_row[field] = round(value, 2) if value is not None else ""

        writer.writerow(output_row)


print("========== RATIO CALCULATION ==========")
print(f"Company-year records: {len(results)}")
print(f"Companies: {len(set(row['company'] for row in results))}")
print(f"Output: {OUTPUT}")
print("=======================================")
