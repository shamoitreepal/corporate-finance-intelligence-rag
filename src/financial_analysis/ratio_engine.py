"""Auditable financial ratio engine.

Input rows are one company/FY each, with monetary values already standardised
to INR crore. Missing inputs remain NULL with an explicit reason; this module
never fills missing values with zero.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any
import math

FORMULA_VERSION = "1.0.0"

# (numerator field, denominator field, use average denominator balance)
AMOUNT_METRICS = {
    "total_debt": "total_debt",
    "net_debt": "net_debt",
    "free_cash_flow": "free_cash_flow",
    "capital_expenditure": "capital_expenditure",
    "ebitda": "ebitda",
    "ebit": "ebit",
    "gross_profit": "gross_profit",
    "operating_profit": "operating_profit",
}

RATIO_SPECS = {
    "gross_margin_pct": ("gross_profit", "revenue", False),
    "operating_margin_pct": ("operating_profit", "revenue", False),
    "ebitda_margin_pct": ("ebitda", "revenue", False),
    "pbt_margin_pct": ("profit_before_tax", "revenue", False),
    "pat_margin_pct": ("profit_for_year", "revenue", False),
    "total_expenses_to_revenue_pct": ("total_expenses", "revenue", False),
    "employee_cost_to_revenue_pct": ("employee_costs", "revenue", False),
    "finance_cost_to_revenue_pct": ("finance_costs", "revenue", False),
    "depreciation_to_revenue_pct": ("depreciation_amortisation", "revenue", False),
    "adjusted_ebitda_margin_pct": ("adjusted_ebitda", "revenue", False),
    "cfo_margin_pct": ("operating_cash_flow", "revenue", False),
    "fcf_margin_pct": ("free_cash_flow", "revenue", False),
    "current_ratio": ("current_assets", "current_liabilities", False),
    "quick_ratio": ("quick_assets", "current_liabilities", False),
    "cash_ratio": ("cash_and_cash_equivalents", "current_liabilities", False),
    "debt_to_equity": ("total_debt", "total_equity", False),
    "debt_to_assets": ("total_debt", "total_assets", False),
    "interest_coverage": ("ebit", "finance_costs", False),
    "asset_turnover": ("revenue", "avg_total_assets", False),
    "receivables_turnover": ("revenue", "avg_trade_receivables", False),
    "receivable_days": ("avg_trade_receivables", "revenue", False),
    "payables_turnover": ("purchases_proxy", "avg_trade_payables", False),
    "payable_days": ("avg_trade_payables", "purchases_proxy", False),
    "net_debt_to_ebitda": ("net_debt", "ebitda", False),
    "roa_pct": ("profit_for_year", "avg_total_assets", False),
    "roe_pct": ("profit_for_year", "avg_total_equity", False),
    "roce_pct": ("ebit", "avg_capital_employed", False),
    "cfo_to_pat": ("operating_cash_flow", "profit_for_year", False),
}

def _num(row: Mapping[str, Any], key: str):
    value = row.get(key)
    if value in (None, ""):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{key} must be numeric or null; received {value!r}")
    if not math.isfinite(result):
        raise ValueError(f"{key} must be finite; received {value!r}")
    return result

def _ratio(numerator, denominator):
    if numerator is None or denominator is None:
        return None, "missing_input"
    if denominator == 0:
        return None, "zero_denominator"
    return numerator / denominator, None

def calculate_company_year(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Calculate ratios and return long-form rows with formula and input provenance."""
    required = ("company", "financial_year")
    if any(not row.get(k) for k in required):
        raise ValueError("Each input row requires company and financial_year.")

    x = dict(row)
    # Derived accounting measures. Inputs must be supplied in INR crore.
    if x.get("quick_assets") in (None, ""):
        ca, inv = _num(x, "current_assets"), _num(x, "inventories")
        x["quick_assets"] = None if ca is None or inv is None else ca - inv
    if x.get("ebitda") in (None, ""):
        pbt, fin, da, other = (_num(x, k) for k in
            ("profit_before_tax", "finance_costs", "depreciation_amortisation", "other_income"))
        x["ebitda"] = None if None in (pbt, fin, da, other) else pbt + fin + da - other
    if x.get("ebit") in (None, ""):
        pbt, fin, other = (_num(x, k) for k in
            ("profit_before_tax", "finance_costs", "other_income"))
        x["ebit"] = None if None in (pbt, fin, other) else pbt + fin - other
    if x.get("total_debt") in (None, ""):
        borrowings, leases = _num(x, "borrowings"), _num(x, "lease_liabilities")
        x["total_debt"] = None if borrowings is None or leases is None else borrowings + leases
    if x.get("net_debt") in (None, ""):
        total_debt, cash = _num(x, "total_debt"), _num(x, "cash_and_cash_equivalents")
        x["net_debt"] = None if total_debt is None or cash is None else total_debt - cash
    if x.get("free_cash_flow") in (None, ""):
        cfo, ppe, intangibles = (
            _num(x, "operating_cash_flow"), _num(x, "purchase_ppe"),
            _num(x, "purchase_intangibles")
        )
        x["free_cash_flow"] = (
            None if None in (cfo, ppe, intangibles) else cfo - ppe - intangibles
        )
    if x.get("capital_expenditure") in (None, ""):
        ppe, intangibles = _num(x, "purchase_ppe"), _num(x, "purchase_intangibles")
        x["capital_expenditure"] = (
            None if ppe is None or intangibles is None else ppe + intangibles
        )
    if x.get("gross_profit") in (None, ""):
        revenue, cost = _num(x, "revenue"), _num(x, "cost_of_sales")
        x["gross_profit"] = None if revenue is None or cost is None else revenue - cost
    if x.get("operating_profit") in (None, ""):
        x["operating_profit"] = x.get("ebit")
    if x.get("adjusted_ebitda") in (None, ""):
        ebitda = _num(x, "ebitda")
        adjustment = _num(x, "one_off_adjustment")
        x["adjusted_ebitda"] = (
            None if ebitda is None or adjustment is None else ebitda + adjustment
        )

    # Average balance calculations require both opening and closing balances.
    for base, opening, closing in (
        ("avg_total_assets", "opening_total_assets", "total_assets"),
        ("avg_total_equity", "opening_total_equity", "total_equity"),
        ("avg_trade_receivables", "opening_trade_receivables", "trade_receivables"),
        ("avg_trade_payables", "opening_trade_payables", "trade_payables"),
        ("avg_current_liabilities", "opening_current_liabilities", "current_liabilities"),
    ):
        a, b = _num(x, opening), _num(x, closing)
        x[base] = None if a is None or b is None else (a + b) / 2
    debt, equity = _num(x, "total_debt"), _num(x, "total_equity")
    x["avg_capital_employed"] = (
        None if x["avg_total_assets"] is None or x["avg_current_liabilities"] is None
        else x["avg_total_assets"] - x["avg_current_liabilities"]
    )
    # D-012 payable-days assumption: operating costs excluding employee costs.
    total_expenses = _num(x, "total_expenses")
    employee_costs = _num(x, "employee_costs")
    finance_costs_for_payables = _num(x, "finance_costs")
    x["purchases_proxy"] = (
        None if None in (total_expenses, employee_costs, finance_costs_for_payables)
        else total_expenses - employee_costs - finance_costs_for_payables
    )
    output = []
    validation_status = x.get("validation_status", "parsed_unverified")
    approved_statuses = {"identity_checked", "hand_verified", "manual_override"}
    for metric, (num_key, den_key, _avg) in RATIO_SPECS.items():
        numerator, denominator = _num(x, num_key), _num(x, den_key)
        value, reason = _ratio(numerator, denominator)
        if validation_status not in approved_statuses:
            value, reason = None, "source_not_validated"
        if value is not None and metric.endswith("_pct"):
            value *= 100
        if metric in ("receivable_days", "payable_days") and value is not None:
            value *= 365
        if metric in ("payables_turnover", "payable_days") and x["purchases_proxy"] is None:
            value, reason = None, "operating_cost_proxy_unavailable"
        output.append({
            "company": x["company"], "financial_year": x["financial_year"],
            "metric": metric, "value": value,
            "unit": ("percent" if metric.endswith("_pct") else
                    ("days" if metric.endswith("_days") else "times")),
            "missing_reason": reason, "formula_version": FORMULA_VERSION,
            "numerator_field": num_key, "numerator_value": numerator,
            "denominator_field": den_key, "denominator_value": denominator,
            "source_file": x.get("source_file"), "pdf_page": x.get("pdf_page"),
            "validation_status": x.get("validation_status", "parsed_unverified"),
            "one_off": bool(x.get("one_off_present", False)),
            "input_provenance": x.get("input_provenance", {}),
        })

    # Absolute derived monetary metrics are stored alongside the ratios.
    for metric, input_name in AMOUNT_METRICS.items():
        value = _num(x, input_name)
        reason = None if value is not None else "missing_input"
        if validation_status not in approved_statuses:
            value, reason = None, "source_not_validated"
        output.append({
            "company": x["company"], "financial_year": x["financial_year"],
            "metric": metric, "value": value, "unit": "INR crore",
            "formula_version": FORMULA_VERSION,
            "missing_reason": reason,
            "validation_status": x.get("validation_status", "parsed_unverified"),
            "one_off": bool(x.get("one_off_present", False)),
            "input_provenance": x.get("input_provenance", {}),
        })

    # Revenue growth is derived from the prior FY's validated revenue.
    prior_revenue = _num(x, "prior_revenue")
    current_revenue = _num(x, "revenue")
    growth, growth_reason = _ratio(
        None if current_revenue is None or prior_revenue is None else current_revenue - prior_revenue,
        prior_revenue,
    )
    if validation_status not in approved_statuses:
        growth, growth_reason = None, "source_not_validated"
    output.append({
        "company": x["company"], "financial_year": x["financial_year"],
        "metric": "revenue_growth_pct",
        "value": None if growth is None else growth * 100,
        "unit": "percent",
        "missing_reason": growth_reason,
        "formula_version": FORMULA_VERSION,
        "numerator_field": "revenue_minus_prior_revenue",
        "numerator_value": None if current_revenue is None or prior_revenue is None else current_revenue - prior_revenue,
        "denominator_field": "prior_revenue",
        "denominator_value": prior_revenue,
        "source_file": x.get("source_file"), "pdf_page": x.get("pdf_page"),
        "validation_status": x.get("validation_status", "parsed_unverified"),
        "one_off": bool(x.get("one_off_present", False)),
        "input_provenance": x.get("input_provenance", {}),
    })

    # DuPont decomposition: PAT margin x asset turnover x equity multiplier.
    pat_margin, _ = _ratio(_num(x, "profit_for_year"), _num(x, "revenue"))
    asset_turnover, _ = _ratio(_num(x, "revenue"), x["avg_total_assets"])
    equity_multiplier, _ = _ratio(x["avg_total_assets"], x["avg_total_equity"])
    dupont = None if None in (pat_margin, asset_turnover, equity_multiplier) else (
        pat_margin * asset_turnover * equity_multiplier * 100
    )
    if validation_status not in approved_statuses:
        dupont = None
    output.append({
        "company": x["company"], "financial_year": x["financial_year"],
        "metric": "dupont_roe_pct", "value": dupont, "unit": "percent",
        "missing_reason": (
            "source_not_validated" if validation_status not in approved_statuses
            else ("missing_input" if dupont is None else None)
        ),
        "formula_version": FORMULA_VERSION,
        "numerator_field": "pat_margin_x_asset_turnover_x_equity_multiplier",
        "numerator_value": dupont, "denominator_field": None, "denominator_value": None,
        "source_file": x.get("source_file"), "pdf_page": x.get("pdf_page"),
        "validation_status": x.get("validation_status", "parsed_unverified"),
        "one_off": bool(x.get("one_off_present", False)),
        "input_provenance": x.get("input_provenance", {}),
    })
    return output

def calculate_all(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    seen = set()
    results = []
    for row in rows:
        key = (row.get("company"), row.get("financial_year"))
        if key in seen:
            raise ValueError(f"Duplicate company/FY input row: {key}")
        seen.add(key)
        results.extend(calculate_company_year(row))
    return results
