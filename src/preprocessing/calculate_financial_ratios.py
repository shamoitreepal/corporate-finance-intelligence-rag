"""Legacy income-statement ratio export; import-safe compatibility utility."""
from __future__ import annotations

import argparse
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


def calculate_ratios(records: list[dict]) -> list[dict]:
    records = sorted(records, key=lambda row: (row["company"], row["financial_year"]))
    results = []
    previous_revenue = {}
    for row in records:
        company, year = row["company"], row["financial_year"]
        revenue = number(row, "revenue")
        prior_revenue = previous_revenue.get(company)
        revenue_growth = (
            ((revenue / prior_revenue) - 1) * 100
            if prior_revenue not in (None, 0) and revenue is not None else None
        )
        results.append({
            "company": company, "financial_year": year,
            "revenue_growth_pct": revenue_growth,
            "pbt_margin_pct": ratio(number(row, "profit_before_tax"), revenue),
            "profit_for_year_margin_pct": ratio(number(row, "profit_for_year"), revenue),
            "total_expenses_to_revenue_pct": ratio(number(row, "total_expenses"), revenue),
            "employee_cost_to_revenue_pct": ratio(number(row, "employee_costs"), revenue),
            "finance_cost_to_revenue_pct": ratio(number(row, "finance_costs"), revenue),
            "depreciation_to_revenue_pct": ratio(number(row, "depreciation"), revenue),
        })
        previous_revenue[company] = revenue
    return results


FIELDS = [
    "company", "financial_year", "revenue_growth_pct", "pbt_margin_pct",
    "profit_for_year_margin_pct", "total_expenses_to_revenue_pct",
    "employee_cost_to_revenue_pct", "finance_cost_to_revenue_pct",
    "depreciation_to_revenue_pct",
]


def calculate_financial_ratios(input_file: str | Path = INPUT,
                               output_file: str | Path = OUTPUT) -> list[dict]:
    source = Path(input_file)
    if not source.is_file():
        raise FileNotFoundError(f"Income-statement input CSV not found: {source}")
    with source.open("r", encoding="utf-8-sig", newline="") as handle:
        records = list(csv.DictReader(handle))
    results = calculate_ratios(records)
    output = Path(output_file)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        for row in results:
            writer.writerow({
                key: (round(value, 2) if isinstance(value, (int, float)) else "")
                if key not in {"company", "financial_year"} else value
                for key, value in row.items()
            })
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default=str(INPUT))
    parser.add_argument("--output", default=str(OUTPUT))
    args = parser.parse_args()
    results = calculate_financial_ratios(args.input, args.output)
    print("========== RATIO CALCULATION ==========")
    print(f"Company-year records: {len(results)}")
    print(f"Companies: {len({row['company'] for row in results})}")
    print(f"Output: {args.output}")
    print("=======================================")


if __name__ == "__main__":
    main()
