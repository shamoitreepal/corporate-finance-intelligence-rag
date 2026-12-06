"""Rule-based query classification for the four documented query routes."""
from __future__ import annotations

import re

COMPANY_ALIASES = {
    "TCS": ("tcs", "tata consultancy services"),
    "INFY": ("infosys",),
    "WIPRO": ("wipro",),
    "HCLT": ("hcltech", "hcl technologies", "hcl tech"),
    "TECHM": ("tech mahindra", "techm"),
}
METRIC_ALIASES = {
    "total_debt": ("total debt", "headline debt"),
    "net_debt": ("net debt",),
    "free_cash_flow": ("free cash flow", "fcf"),
    "capital_expenditure": ("capital expenditure", "capex"),
    "ebitda": ("ebitda",),
    "ebit": ("ebit",),
    "gross_profit": ("gross profit",),
    "operating_profit": ("operating profit", "operating earnings"),
    "revenue_growth_pct": ("revenue growth", "sales growth", "growth in revenue"),
    "pbt_margin_pct": ("pbt margin", "profit before tax margin"),
    "pat_margin_pct": ("pat margin", "net profit margin", "profit after tax margin"),
    "gross_margin_pct": ("gross margin",),
    "operating_margin_pct": ("operating margin", "ebit margin"),
    "adjusted_ebitda_margin_pct": ("adjusted ebitda margin",),
    "ebitda_margin_pct": ("ebitda margin",),
    "total_expenses_to_revenue_pct": ("total expenses to revenue", "expense ratio"),
    "employee_cost_to_revenue_pct": ("employee cost to revenue", "employee cost ratio"),
    "finance_cost_to_revenue_pct": ("finance cost to revenue",),
    "depreciation_to_revenue_pct": ("depreciation to revenue",),
    "fcf_margin_pct": ("free cash flow margin", "fcf margin"),
    "current_ratio": ("current ratio",),
    "quick_ratio": ("quick ratio",),
    "cash_ratio": ("cash ratio",),
    "debt_to_equity": ("debt to equity", "debt/equity"),
    "debt_to_assets": ("debt to assets", "debt/assets"),
    "interest_coverage": ("interest coverage",),
    "roe_pct": ("return on equity", "roe"),
    "roa_pct": ("return on assets", "roa"),
    "roce_pct": ("return on capital employed", "roce"),
    "asset_turnover": ("asset turnover",),
    "receivables_turnover": ("receivables turnover",),
    "receivable_days": ("receivable days", "days sales outstanding"),
    "payables_turnover": ("payables turnover",),
    "payable_days": ("payable days", "days payable outstanding"),
    "cfo_margin_pct": ("operating cash flow margin", "cfo margin"),
    "cfo_to_pat": ("cash flow to pat", "cfo to pat"),
    "profit_before_tax": ("profit before tax", "pbt"),
    "profit_for_year": ("profit for the year", "profit after tax", "net profit", "pat"),
    "revenue": ("revenue", "sales", "turnover"),
    "operating_cash_flow": ("operating cash flow", "cash from operations"),
    "total_assets": ("total assets",),
    "borrowings": ("borrowings", "loans and borrowings"),
    "lease_liabilities": ("lease liabilities",),
    "cash_and_cash_equivalents": ("cash and cash equivalents", "cash equivalents"),
    "trade_receivables": ("trade receivables",),
    "trade_payables": ("trade payables",),
    "current_assets": ("current assets",),
    "current_liabilities": ("current liabilities",),
    "inventories": ("inventories", "inventory"),
    "total_equity": ("total equity",),
    "total_liabilities": ("total liabilities",),
    "cost_of_sales": ("cost of sales", "cost of services", "cost of revenue"),
    "employee_costs": ("employee costs", "employee benefits expense"),
    "finance_costs": ("finance costs",),
    "depreciation_amortisation": ("depreciation and amortisation", "depreciation amortisation"),
    "total_expenses": ("total expenses",),
    "other_income": ("other income",),
    "tax_expense": ("tax expense", "income tax expense"),
    "purchase_ppe": ("purchase of property plant and equipment", "purchase of ppe"),
    "purchase_intangibles": ("purchase of intangible assets",),
}
DOCUMENT_TERMS = (
    "risk", "strategy", "outlook", "management", "disclosure", "segment",
    "competition", "liquidity", "capex", "mitigation", "opportunity",
    "business environment", "board report", "annual report",
)
GREETING_TERMS = ("hello", "hi", "hey", "how are you", "thank you")
SUPPORTED_YEARS = set(range(2022, 2027))
OUT_OF_SCOPE_COMPANIES = (
    "accenture", "cognizant", "ibm", "google", "microsoft", "amazon",
    "capgemini", "oracle", "apple", "meta", "lti mindtree", "ltimindtree",
    "persistent systems", "mphasis", "coforge", "kpit", "tata elxsi",
    "l&t technology services", "hpe", "hewlett packard enterprise",
)


def extract_companies(question: str) -> list[str]:
    q = question.lower()
    return [
        ticker for ticker, aliases in COMPANY_ALIASES.items()
        if any(re.search(r"\b" + re.escape(alias) + r"\b", q) for alias in aliases)
    ]


def extract_year(question: str) -> str | None:
    match = re.search(r"\bFY\s?(20\d{2})\b", question, re.I)
    return f"FY{match.group(1)}" if match else None


def extract_metric(question: str) -> str | None:
    q = question.lower()
    # Longest phrase first prevents "revenue" masking "revenue growth".
    candidates = sorted(
        ((alias, metric) for metric, aliases in METRIC_ALIASES.items() for alias in aliases),
        key=lambda pair: len(pair[0]),
        reverse=True,
    )
    for alias, metric in candidates:
        if re.search(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", q):
            return metric
    return None


def classify_query(question: str) -> dict:
    raw = question.strip()
    q = raw.lower()
    companies = extract_companies(raw)
    year = extract_year(raw)
    metric = extract_metric(raw)
    unsupported_company = next(
        (name for name in OUT_OF_SCOPE_COMPANIES
         if re.search(r"\b" + re.escape(name) + r"\b", q)),
        None,
    )

    base = {
        "reason": "rule_based",
        "companies": companies,
        "financial_year": year,
        "metric": metric,
        "out_of_scope": False,
        "unsupported_company": unsupported_company,
    }
    if not q:
        return {**base, "route": "UNSUPPORTED", "reason": "empty_query"}
    if any(q == term or q.startswith(term + " ") for term in GREETING_TERMS):
        return {**base, "route": "UNSUPPORTED", "reason": "greeting_or_pleasantry"}
    if unsupported_company:
        return {**base, "route": "UNSUPPORTED", "reason": "company_out_of_scope",
                "out_of_scope": True}
    if year and int(year[2:]) not in SUPPORTED_YEARS:
        return {**base, "route": "UNSUPPORTED", "reason": "financial_year_out_of_scope",
                "out_of_scope": True}

    has_document_intent = any(term in q for term in DOCUMENT_TERMS)
    has_numeric_intent = metric is not None or bool(re.search(
        r"\b(compare|trend|growth|margin|ratio|how much|what was|how many|rank|highest|lowest)\b", q
    ))
    if has_numeric_intent and metric is None:
        return {**base, "route": "UNSUPPORTED", "reason": "numeric_metric_not_identified"}
    if has_numeric_intent and has_document_intent:
        route = "HYBRID"
    elif has_numeric_intent:
        route = "NUMERIC"
    elif has_document_intent:
        route = "DOCUMENT"
    else:
        route = "UNSUPPORTED"
    return {**base, "route": route,
            "reason": "rule_based" if route != "UNSUPPORTED" else "unsupported_intent"}
