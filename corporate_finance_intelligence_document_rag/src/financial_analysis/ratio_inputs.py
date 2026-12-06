"""Build company-year ratio inputs from validated long-form financial facts."""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable

ALLOWED_STATUSES = {"identity_checked", "hand_verified", "manual_override"}


def _numeric(value):
    if value in (None, ""):
        return None
    return float(value)


BALANCE_OPENING_FIELDS = {
    "total_assets": "opening_total_assets",
    "total_equity": "opening_total_equity",
    "trade_receivables": "opening_trade_receivables",
    "trade_payables": "opening_trade_payables",
    "current_liabilities": "opening_current_liabilities",
}


def build_ratio_inputs(facts: Iterable[dict[str, Any]], *,
                       include_unverified: bool = False) -> list[dict[str, Any]]:
    """Pivot standardised facts and attach prior-year closing balances.

    The function never promotes validation status. FY opening balances are
    sourced from the prior FY's closing facts; FY2022 therefore remains NULL
    unless FY2021 facts were explicitly supplied.
    """
    grouped: dict[tuple[str, str], dict[str, dict]] = defaultdict(dict)
    for fact in facts:
        if fact.get("fact_role", "primary") != "primary":
            continue
        status = fact.get("validation_status", "parsed_unverified")
        if not include_unverified and status not in ALLOWED_STATUSES:
            continue
        key = (fact["company"], fact["financial_year"])
        item = fact["line_item"]
        if item in grouped[key]:
            raise ValueError(f"Duplicate line item {item} for {key}; resolve restatements first.")
        grouped[key][item] = fact

    def year_number(fy: str) -> int:
        if not fy.startswith("FY") or not fy[2:].isdigit():
            raise ValueError(f"Invalid financial year label: {fy!r}")
        return int(fy[2:])

    output = []
    for (company, fy), items in sorted(grouped.items(), key=lambda x: (x[0][0], year_number(x[0][1]))):
        row: dict[str, Any] = {
            "company": company,
            "financial_year": fy,
            "validation_status": (
                "failed" if any(f.get("validation_status") == "failed" for f in items.values())
                else ("manual_override" if any(f.get("validation_status") == "manual_override" for f in items.values())
                else ("hand_verified" if any(f.get("validation_status") == "hand_verified" for f in items.values())
                else "identity_checked"))
            ),
        }
        for item, fact in items.items():
            row[item] = _numeric(fact.get("value_crore"))
        prior_fy = f"FY{year_number(fy)-1}"
        prior = grouped.get((company, prior_fy), {})
        row["prior_revenue"] = (
            None if prior.get("revenue") is None else _numeric(prior["revenue"].get("value_crore"))
        )
        for closing_item, opening_field in BALANCE_OPENING_FIELDS.items():
            prior_fact = prior.get(closing_item)
            row[opening_field] = None if prior_fact is None else prior_fact.get("value_crore")

        # Formula inputs follow D-003/D-004 and D-012. No missing field is zero-filled.
        borrowings = row.get("borrowings")
        leases = row.get("lease_liabilities")
        row["total_debt"] = None if borrowings is None or leases is None else borrowings + leases
        cash_balance = row.get("cash_and_cash_equivalents")
        row["net_debt"] = (
            None if row["total_debt"] is None or cash_balance is None
            else row["total_debt"] - cash_balance
        )
        cfo, ppe, intangibles = (
            row.get("operating_cash_flow"), row.get("purchase_ppe"), row.get("purchase_intangibles")
        )
        row["free_cash_flow"] = (
            None if None in (cfo, ppe, intangibles) else cfo - ppe - intangibles
        )
        row["depreciation"] = row.get("depreciation_amortisation")
        # D-012 EBITDA definition: PBT + finance costs + D&A - other income.
        pbt, finance, da, other_income = (
            row.get("profit_before_tax"), row.get("finance_costs"),
            row.get("depreciation_amortisation"), row.get("other_income")
        )
        row["ebitda"] = (
            None if None in (pbt, finance, da, other_income)
            else pbt + finance + da - other_income
        )
        row["ebit"] = (
            None if None in (pbt, finance, other_income)
            else pbt + finance - other_income
        )
        one_off_rows = [fact for fact in items.values() if fact.get("one_off")]
        row["one_off_present"] = bool(one_off_rows)
        if not one_off_rows:
            row["one_off_adjustment"] = 0.0
        elif any(fact.get("one_off_treatment") not in {"add_back", "subtract"} for fact in one_off_rows):
            row["one_off_adjustment"] = None
        else:
            row["one_off_adjustment"] = sum(
                (1 if fact["one_off_treatment"] == "add_back" else -1)
                * abs(_numeric(fact.get("value_crore")))
                for fact in one_off_rows
            )
        row["adjusted_ebitda"] = (
            None if row["ebitda"] is None or row["one_off_adjustment"] is None
            else row["ebitda"] + row["one_off_adjustment"]
        )
        revenue, cost = row.get("revenue"), row.get("cost_of_sales")
        row["gross_profit"] = None if None in (revenue, cost) else revenue - cost
        row["operating_profit"] = row["ebit"]
        row["source_files"] = sorted({f["source_file"] for f in items.values() if f.get("source_file")})
        row["source_file"] = ";".join(row["source_files"]) or None
        row["pdf_pages"] = sorted({int(f["pdf_page"]) for f in items.values() if f.get("pdf_page")})
        row["pdf_page"] = row["pdf_pages"][0] if len(row["pdf_pages"]) == 1 else None
        row["input_provenance"] = {
            item: {
                "document_id": fact.get("document_id"),
                "value": _numeric(fact.get("value_crore")),
                "source_file": fact.get("source_file"),
                "pdf_page": fact.get("pdf_page"),
                "printed_page": fact.get("printed_page"),
            }
            for item, fact in items.items()
        }
        for closing_item, opening_field in BALANCE_OPENING_FIELDS.items():
            prior_fact = prior.get(closing_item)
            if prior_fact is not None:
                row["input_provenance"][opening_field] = {
                    "document_id": prior_fact.get("document_id"),
                    "value": _numeric(prior_fact.get("value_crore")),
                    "source_file": prior_fact.get("source_file"),
                    "pdf_page": prior_fact.get("pdf_page"),
                    "printed_page": prior_fact.get("printed_page"),
                }
        if prior.get("revenue") is not None:
            prior_fact = prior["revenue"]
            row["input_provenance"]["prior_revenue"] = {
                "document_id": prior_fact.get("document_id"),
                "value": _numeric(prior_fact.get("value_crore")),
                "source_file": prior_fact.get("source_file"),
                "pdf_page": prior_fact.get("pdf_page"),
                "printed_page": prior_fact.get("printed_page"),
            }
        output.append(row)
    return output
