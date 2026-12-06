"""Accounting identity checks. A pass supports, but does not replace, source review."""
from __future__ import annotations

def _close(a, b, abs_tol=1.0, rel_tol=0.005):
    if a is None or b is None:
        return None
    return abs(float(a)-float(b)) <= max(abs_tol, rel_tol * max(abs(float(a)), abs(float(b))))

def validate_statement_row(row: dict, abs_tol=1.0, rel_tol=0.005):
    checks = {
        "balance_sheet_identity": _close(
            row.get("total_assets"),
            None if row.get("total_equity") is None or row.get("total_liabilities") is None
            else float(row["total_equity"]) + float(row["total_liabilities"]),
            abs_tol, rel_tol),
        "profit_identity": _close(
            row.get("profit_before_tax"),
            None if row.get("tax_expense") is None or row.get("profit_for_year") is None
            else float(row["tax_expense"]) + float(row["profit_for_year"]),
            abs_tol, rel_tol),
        "cash_reconciliation": _close(
            row.get("closing_cash"),
            None if row.get("opening_cash") is None or row.get("net_change_cash") is None
            else float(row["opening_cash"]) + float(row["net_change_cash"]),
            abs_tol, rel_tol),
    }
    statuses = [v for v in checks.values() if v is not None]
    passed = bool(statuses) and all(statuses)
    failed = any(v is False for v in checks.values())
    return {
        "checks": checks,
        "validation_status": "identity_checked" if passed and not failed else
                             ("failed" if failed else "parsed_unverified"),
    }
