"""Validate, standardise and provenance-tag manually reviewed statement rows.

Input is a CSV with one financial line item per row. The module deliberately
does not parse ambiguous PDF tables or infer reporting units. Reviewers must
supply the printed value, printed unit, page, source, basis and framework.
"""
from __future__ import annotations

import argparse
import csv
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

from src.preprocessing.unit_conversion import to_inr_crore
from src.preprocessing.validate_statements import validate_statement_row

ALLOWED_STATEMENTS = {"income_statement", "balance_sheet", "cash_flow"}
ALLOWED_STATUSES = {
    "parsed_unverified", "identity_checked", "hand_verified",
    "manual_override", "failed",
}
CANONICAL_ITEMS = {
    "revenue", "other_operating_income", "other_income", "total_income",
    "employee_costs", "finance_costs", "depreciation_amortisation",
    "total_expenses", "exceptional_items", "profit_before_tax", "tax_expense",
    "profit_for_year", "cost_of_sales", "cash_and_cash_equivalents",
    "trade_receivables", "inventories", "current_assets", "total_assets",
    "borrowings", "lease_liabilities", "trade_payables", "current_liabilities",
    "total_equity", "total_liabilities", "non_current_liabilities",
    "operating_cash_flow", "purchase_ppe", "purchase_intangibles",
    "investing_cash_flow", "financing_cash_flow", "net_change_cash",
    "opening_cash", "closing_cash",
}
SIGN_MAGNITUDE_ITEMS = {
    "cost_of_sales", "employee_costs", "finance_costs",
    "depreciation_amortisation", "total_expenses",
    "purchase_ppe", "purchase_intangibles",
}

REQUIRED_COLUMNS = {
    "company", "financial_year", "statement_type", "line_item",
    "value_as_printed", "unit_as_printed", "source_file", "pdf_page",
    "reporting_basis", "accounting_framework", "validation_status", "document_id",
    "one_off",
}


def _parse_value(value: Any) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    token = str(value).strip().replace(",", "")
    if token in {"-", "—", "–"}:
        raise ValueError(
            "A dash is ambiguous; enter 0 only after confirming it means zero, "
            "or leave the fact out with a documented missing reason."
        )
    negative = token.startswith("(") and token.endswith(")")
    token = token.strip("()")
    try:
        number = float(token)
    except ValueError as exc:
        raise ValueError(f"Invalid financial value: {value!r}") from exc
    number = -number if negative else number
    if not math.isfinite(number):
        raise ValueError(f"Financial value must be finite: {value!r}")
    return number


def _to_bool(value: Any) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def _wide_company_year(rows: list[dict]) -> dict:
    wide: dict[str, Any] = {}
    for row in rows:
        item = row["line_item"]
        if item in wide:
            raise ValueError(
                f"Duplicate line item {item!r} for {row['company']} "
                f"{row['financial_year']}; resolve restatements/duplicates first."
            )
        wide[item] = row["value_crore"]
    return wide


def standardise_rows(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    if not rows:
        return [], []
    missing_columns = REQUIRED_COLUMNS - set(rows[0])
    if missing_columns:
        raise ValueError(f"Input is missing columns: {sorted(missing_columns)}")

    output: list[dict] = []
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    seen: set[tuple] = set()

    for line_no, raw in enumerate(rows, start=2):
        row = dict(raw)
        company = str(row["company"]).strip()
        fy = str(row["financial_year"]).strip()
        statement = str(row["statement_type"]).strip()
        item = str(row["line_item"]).strip()
        if not company or not fy:
            raise ValueError(f"CSV row {line_no}: company and financial_year are required.")
        if statement not in ALLOWED_STATEMENTS:
            raise ValueError(f"CSV row {line_no}: invalid statement_type {statement!r}.")
        if item not in CANONICAL_ITEMS:
            raise ValueError(f"CSV row {line_no}: unknown canonical line_item {item!r}.")
        if row["reporting_basis"] != "consolidated":
            raise ValueError(f"CSV row {line_no}: only consolidated facts are permitted.")
        if row["accounting_framework"] != "Ind AS":
            raise ValueError(f"CSV row {line_no}: only Ind AS facts are permitted.")
        status = str(row["validation_status"]).strip()
        if status not in ALLOWED_STATUSES:
            raise ValueError(f"CSV row {line_no}: invalid validation_status {status!r}.")
        if not str(row["unit_as_printed"]).strip():
            raise ValueError(f"CSV row {line_no}: printed unit is mandatory.")
        if not str(row["source_file"]).strip():
            raise ValueError(f"CSV row {line_no}: source_file is mandatory.")
        if not str(row["document_id"]).strip():
            raise ValueError(f"CSV row {line_no}: document_id is mandatory.")
        try:
            pdf_page = int(row["pdf_page"])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"CSV row {line_no}: pdf_page must be a positive integer.") from exc
        if pdf_page < 1:
            raise ValueError(f"CSV row {line_no}: pdf_page must be positive.")

        printed_value = _parse_value(row["value_as_printed"])
        if printed_value is None:
            raise ValueError(f"CSV row {line_no}: value_as_printed cannot be blank.")
        unit = str(row["unit_as_printed"]).strip()
        converted_value = to_inr_crore(printed_value, unit)
        sign_adjusted = item in SIGN_MAGNITUDE_ITEMS and converted_value < 0
        value_crore = abs(converted_value) if item in SIGN_MAGNITUDE_ITEMS else converted_value
        fact_role = str(row.get("fact_role") or "primary").strip().lower()
        if fact_role not in {"primary", "comparative"}:
            raise ValueError(f"CSV row {line_no}: fact_role must be primary or comparative.")
        identity = (company, fy, item, fact_role, str(row["document_id"]))
        if identity in seen:
            raise ValueError(f"Duplicate source fact at CSV row {line_no}: {identity}")
        seen.add(identity)

        one_off = _to_bool(row.get("one_off", False))
        one_off_treatment = str(row.get("one_off_treatment") or "none").strip().lower()
        if one_off_treatment not in {"none", "add_back", "subtract"}:
            raise ValueError(f"CSV row {line_no}: invalid one_off_treatment {one_off_treatment!r}.")
        standard = {
            **row,
            "company": company,
            "financial_year": fy,
            "statement_type": statement,
            "line_item": item,
            "fact_role": fact_role,
            "value_as_printed": printed_value,
            "unit_as_printed": unit,
            "value_crore": value_crore,
            "sign_adjusted": sign_adjusted,
            "pdf_page": pdf_page,
            "printed_page": str(row.get("printed_page") or "").strip() or None,
            "restated": _to_bool(row.get("restated", False)),
            "one_off": one_off,
            "one_off_treatment": one_off_treatment,
            "validation_status": status,
            # Explicit reviewer gate. Parsing/identity checks never approve a fact.
            "approved_for_database": _to_bool(row.get("approved_for_database", False)),
            "missing_reason": None,
        }
        output.append(standard)
        if fact_role == "primary":
            grouped[(company, fy)].append(standard)

    summaries = []
    for (company, fy), company_rows in sorted(grouped.items()):
        # Comparative facts are kept separately and never replace the original.
        wide = _wide_company_year(company_rows)
        identity_result = validate_statement_row(wide)
        statuses = {r["validation_status"] for r in company_rows}
        if "failed" in statuses or identity_result["validation_status"] == "failed":
            final_status = "failed"
        elif "manual_override" in statuses:
            final_status = "manual_override"
        elif "hand_verified" in statuses:
            final_status = "hand_verified"
        elif identity_result["validation_status"] == "identity_checked":
            final_status = "identity_checked"
        else:
            final_status = "parsed_unverified"

        for row in company_rows:
            row["validation_status"] = final_status
            row["identity_checks"] = identity_result["checks"]
        summaries.append({
            "company": company,
            "financial_year": fy,
            "line_item_count": len(company_rows),
            "validation_status": final_status,
            "identity_checks": identity_result["checks"],
            "review_required": final_status in {"parsed_unverified", "failed"},
        })
    return output, summaries


def _apply_manual_overrides(rows: list[dict], override_csv: str | Path) -> list[dict]:
    with Path(override_csv).open("r", encoding="utf-8-sig", newline="") as f:
        overrides = list(csv.DictReader(f))
    required = {
        "company", "financial_year", "statement_type", "line_item",
        "source_file", "pdf_page", "original_value_as_parsed",
        "override_value_as_printed", "reason", "reviewer",
    }
    if overrides and not required.issubset(overrides[0]):
        raise ValueError(f"Manual override CSV missing columns: {sorted(required - set(overrides[0]))}")
    updated = [dict(row) for row in rows]
    used = set()
    for override in overrides:
        key_fields = ("company", "financial_year", "statement_type", "line_item", "source_file", "pdf_page")
        key = tuple(str(override[field]).strip() for field in key_fields)
        matches = [i for i, row in enumerate(updated)
                   if tuple(str(row.get(field, "")).strip() for field in key_fields) == key]
        if len(matches) != 1:
            raise ValueError(f"Manual override must match exactly one source fact; key={key}, matches={len(matches)}")
        index = matches[0]
        if index in used:
            raise ValueError(f"Multiple manual overrides target the same source fact: {key}")
        used.add(index)
        current = _parse_value(updated[index].get("value_as_printed"))
        expected = _parse_value(override["original_value_as_parsed"])
        if current != expected:
            raise ValueError(
                f"Manual override original value mismatch for {key}: "
                f"CSV has {current}, override expects {expected}."
            )
        replacement_value = str(override["override_value_as_printed"]).strip()
        if not replacement_value:
            raise ValueError(f"Manual override replacement value is blank: {key}")
        if not str(override["reason"]).strip() or not str(override["reviewer"]).strip():
            raise ValueError(f"Manual override requires a non-empty reason and reviewer: {key}")
        updated[index]["value_as_printed"] = replacement_value
        updated[index]["unit_as_printed"] = (
            override.get("unit_as_printed") or updated[index].get("unit_as_printed")
        )
        updated[index]["validation_status"] = "manual_override"
        updated[index]["override_reason"] = override["reason"].strip()
        updated[index]["override_reviewer"] = override["reviewer"].strip()
        updated[index]["original_value_as_parsed"] = current
    return updated


def standardise_csv(input_csv: str | Path, output_csv: str | Path,
                    summary_csv: str | Path,
                    overrides_csv: str | Path | None = None) -> tuple[list[dict], list[dict]]:
    with Path(input_csv).open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if overrides_csv is not None:
        rows = _apply_manual_overrides(rows, overrides_csv)
    standard, summaries = standardise_rows(rows)
    _write_csv(standard, output_csv)
    _write_csv(summaries, summary_csv)
    return standard, summaries


def _write_csv(rows: list[dict], path: str | Path) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        target.write_text("", encoding="utf-8")
        return
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with target.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="data/interim/manual_statement_rows.csv")
    parser.add_argument("--output", default="data/processed/standardised_financial_facts.csv")
    parser.add_argument("--summary", default="reports/statement_validation_summary.csv")
    parser.add_argument("--overrides", default=None,
                        help="Optional manual override CSV with reviewer/reason/provenance.")
    args = parser.parse_args()
    _, summaries = standardise_csv(args.input, args.output, args.summary, args.overrides)
    print(f"Company-year groups: {len(summaries)}")
    print(f"Requiring review: {sum(x['review_required'] for x in summaries)}")


if __name__ == "__main__":
    main()
