"""Read-only, parameterised DuckDB tools for supported financial questions."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

ALLOWED_VALIDATION = ("identity_checked", "hand_verified", "manual_override")
RATIO_METRICS = {
    "total_debt", "net_debt", "free_cash_flow", "capital_expenditure",
    "ebitda", "ebit", "gross_profit", "operating_profit",
    "gross_margin_pct", "operating_margin_pct", "ebitda_margin_pct",
    "pbt_margin_pct", "pat_margin_pct", "total_expenses_to_revenue_pct",
    "employee_cost_to_revenue_pct", "finance_cost_to_revenue_pct",
    "depreciation_to_revenue_pct", "adjusted_ebitda_margin_pct",
    "cfo_margin_pct", "fcf_margin_pct",
    "current_ratio", "quick_ratio", "cash_ratio", "debt_to_equity",
    "debt_to_assets", "interest_coverage", "asset_turnover",
    "receivables_turnover", "receivable_days", "payables_turnover",
    "payable_days", "net_debt_to_ebitda", "roa_pct", "roe_pct",
    "roce_pct", "cfo_to_pat", "dupont_roe_pct", "revenue_growth_pct",
}
LINE_ITEMS = {
    "revenue": "revenue",
    "profit_before_tax": "profit_before_tax",
    "profit_for_year": "profit_for_year",
    "total_assets": "total_assets",
    "operating_cash_flow": "operating_cash_flow",
    "borrowings": "borrowings",
    "lease_liabilities": "lease_liabilities",
    "cash_and_cash_equivalents": "cash_and_cash_equivalents",
    "trade_receivables": "trade_receivables",
    "trade_payables": "trade_payables",
    "current_assets": "current_assets",
    "current_liabilities": "current_liabilities",
    "inventories": "inventories",
    "total_equity": "total_equity",
    "total_liabilities": "total_liabilities",
    "cost_of_sales": "cost_of_sales",
    "employee_costs": "employee_costs",
    "finance_costs": "finance_costs",
    "depreciation_amortisation": "depreciation_amortisation",
    "total_expenses": "total_expenses",
    "other_income": "other_income",
    "tax_expense": "tax_expense",
    "purchase_ppe": "purchase_ppe",
    "purchase_intangibles": "purchase_intangibles",
}
METRIC_TO_RATIO = {
    "pbt_margin_pct": "pbt_margin_pct",
    "pat_margin_pct": "pat_margin_pct",
    "revenue_growth_pct": "revenue_growth_pct",
}
DERIVED_METRICS = {
    "free_cash_flow": ("operating_cash_flow", "purchase_ppe", "purchase_intangibles"),
    "total_debt": ("borrowings", "lease_liabilities"),
}


class DuckDBFinancialTools:
    """DuckDB query interface. SQL structure is fixed; all user values are parameters."""

    def __init__(self, database_file: str | Path):
        self.database_file = Path(database_file)

    def _connect(self):
        if not self.database_file.exists():
            raise FileNotFoundError(f"Financial database not found: {self.database_file}")
        try:
            import duckdb
        except ImportError as exc:
            raise RuntimeError("Install duckdb from requirements.txt.") from exc
        return duckdb.connect(str(self.database_file), read_only=True)

    @staticmethod
    def _records(cursor) -> list[dict[str, Any]]:
        columns = [d[0] for d in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    @staticmethod
    def _derive_component_metric(ticker: str, financial_year: str, metric: str,
                                 components: tuple[str, ...], parts: list[dict[str, Any]]) -> list[dict]:
        """Derive a whitelisted monetary metric without null-to-zero coercion."""
        by_component = {part["component"]: part for part in parts}
        if any(component not in by_component for component in components):
            return [{
                "company": ticker, "financial_year": financial_year,
                "metric": metric, "value": None, "unit": "INR crore",
                "missing_reason": "missing_component", "components": parts,
            }]
        selected = [by_component[component] for component in components]
        if any(part.get("value") is None for part in selected):
            return [{
                "company": ticker, "financial_year": financial_year,
                "metric": metric, "value": None, "unit": "INR crore",
                "missing_reason": "missing_component_value", "components": selected,
            }]
        values = [float(part["value"]) for part in selected]
        result_value = values[0] - sum(values[1:]) if metric == "free_cash_flow" else sum(values)
        status_order = {"identity_checked": 0, "hand_verified": 1, "manual_override": 2}
        statuses = [part.get("validation_status") for part in selected]
        if any(status not in status_order for status in statuses):
            raise ValueError("Derived metric received a non-publishable component status.")
        result_status = max(statuses, key=status_order.__getitem__)
        return [{
            "company": ticker, "financial_year": financial_year,
            "metric": metric, "value": result_value, "unit": "INR crore",
            "missing_reason": None, "components": selected,
            "source_files": sorted({part["source_file"] for part in selected if part.get("source_file")}),
            "pdf_pages": sorted({part["pdf_page"] for part in selected if part.get("pdf_page") is not None}),
            "validation_status": result_status,
        }]

    @staticmethod
    def _collapse_ratio_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        grouped = {}
        for row in records:
            key = (row["company"], row["financial_year"], row["metric"])
            if key not in grouped:
                grouped[key] = {
                    k: v for k, v in row.items()
                    if k not in {"input_name", "input_value", "input_pdf_page",
                                 "source_file", "source_url", "source_sha256"}
                }
                grouped[key]["input_provenance"] = []
            if row.get("input_name") is not None:
                grouped[key]["input_provenance"].append({
                    "input_name": row["input_name"],
                    "value": row.get("input_value"),
                    "source_file": row.get("source_file"),
                    "source_url": row.get("source_url"),
                    "sha256": row.get("source_sha256"),
                    "pdf_page": row.get("input_pdf_page"),
                })
        return list(grouped.values())

    def company_metric(self, ticker: str, financial_year: str, metric: str) -> list[dict]:
        if metric in DERIVED_METRICS:
            components = DERIVED_METRICS[metric]
            placeholders = ", ".join("?" for _ in components)
            sql = f"""
                SELECT c.ticker AS company, f.financial_year,
                       li.canonical_name AS component, f.value_crore AS value,
                       f.unit_as_printed, f.pdf_page, f.printed_page,
                       d.source_file, d.source_url, d.sha256,
                       f.validation_status
                FROM fact_financials f
                JOIN dim_company c ON c.company_id = f.company_id
                JOIN dim_line_item li ON li.line_item_id = f.line_item_id
                JOIN dim_document d ON d.document_id = f.document_id
                WHERE c.ticker = ? AND f.financial_year = ?
                  AND li.canonical_name IN ({placeholders})
                  AND f.validation_status IN (?, ?, ?)
            """
            con = self._connect()
            try:
                parts = self._records(con.execute(
                    sql, [ticker, financial_year, *components, *ALLOWED_VALIDATION]
                ))
            finally:
                con.close()
            return self._derive_component_metric(
                ticker, financial_year, metric, components, parts
            )
        if metric in METRIC_TO_RATIO:
            metric = METRIC_TO_RATIO[metric]
        if metric in RATIO_METRICS:
            sql = """
                SELECT c.ticker AS company, r.financial_year, r.metric,
                       r.value, r.unit, r.formula_version, r.missing_reason,
                       r.validation_status, i.input_name, i.input_value,
                       i.pdf_page AS input_pdf_page, d.source_file,
                       d.source_url, d.sha256 AS source_sha256
                FROM fact_ratios r
                JOIN dim_company c ON c.company_id = r.company_id
                LEFT JOIN fact_ratio_inputs i
                  ON i.company_id=r.company_id AND i.financial_year=r.financial_year
                 AND i.metric=r.metric
                LEFT JOIN dim_document d ON d.document_id=i.document_id
                WHERE c.ticker = ? AND r.financial_year = ? AND r.metric = ?
                  AND r.validation_status IN (?, ?, ?)
                ORDER BY i.input_name
            """
            params = [ticker, financial_year, metric, *ALLOWED_VALIDATION]
        elif metric in LINE_ITEMS:
            line_item = LINE_ITEMS[metric]
            sql = """
                SELECT c.ticker AS company, f.financial_year, li.canonical_name AS metric,
                       f.value_crore AS value, 'INR crore' AS unit,
                       f.value_as_printed, f.unit_as_printed, f.pdf_page,
                       f.printed_page, d.source_file, d.source_url, d.sha256,
                       f.validation_status
                FROM fact_financials f
                JOIN dim_company c ON c.company_id = f.company_id
                JOIN dim_line_item li ON li.line_item_id = f.line_item_id
                JOIN dim_document d ON d.document_id = f.document_id
                WHERE c.ticker = ? AND f.financial_year = ? AND li.canonical_name = ?
                  AND f.validation_status IN (?, ?, ?)
            """
            params = [ticker, financial_year, line_item, *ALLOWED_VALIDATION]
        else:
            raise ValueError(f"Metric is not whitelisted: {metric!r}")
        con = self._connect()
        try:
            records = self._records(con.execute(sql, params))
            return self._collapse_ratio_records(records) if metric in RATIO_METRICS else records
        finally:
            con.close()

    def company_year(self, ticker: str, financial_year: str) -> list[dict]:
        con = self._connect()
        try:
            cursor = con.execute("""
                SELECT c.ticker AS company, f.financial_year,
                       li.canonical_name AS line_item, f.value_crore,
                       f.value_as_printed, f.unit_as_printed, f.pdf_page,
                       f.printed_page, d.source_file, d.source_url, d.sha256,
                       f.validation_status
                FROM fact_financials f
                JOIN dim_company c ON c.company_id = f.company_id
                JOIN dim_line_item li ON li.line_item_id = f.line_item_id
                JOIN dim_document d ON d.document_id = f.document_id
                WHERE c.ticker = ? AND f.financial_year = ?
                  AND f.validation_status IN (?, ?, ?)
                ORDER BY li.statement_type, li.canonical_name
            """, [ticker, financial_year, *ALLOWED_VALIDATION])
            return self._records(cursor)
        finally:
            con.close()

    def company_trend(self, ticker: str, metric: str) -> list[dict]:
        if metric in METRIC_TO_RATIO:
            metric = METRIC_TO_RATIO[metric]
        if metric in RATIO_METRICS:
            con = self._connect()
            try:
                cursor = con.execute("""
                    SELECT c.ticker AS company, r.financial_year, r.metric,
                           r.value, r.unit, r.formula_version, r.missing_reason,
                           r.validation_status, i.input_name, i.input_value,
                           i.pdf_page AS input_pdf_page, d.source_file,
                           d.source_url, d.sha256 AS source_sha256
                    FROM fact_ratios r
                    JOIN dim_company c ON c.company_id = r.company_id
                    LEFT JOIN fact_ratio_inputs i
                      ON i.company_id=r.company_id AND i.financial_year=r.financial_year
                     AND i.metric=r.metric
                    LEFT JOIN dim_document d ON d.document_id=i.document_id
                    WHERE c.ticker = ? AND r.metric = ?
                      AND r.validation_status IN (?, ?, ?)
                    ORDER BY r.financial_year, i.input_name
                """, [ticker, metric, *ALLOWED_VALIDATION])
                return self._collapse_ratio_records(self._records(cursor))
            finally:
                con.close()
        if metric in LINE_ITEMS:
            con = self._connect()
            try:
                cursor = con.execute("""
                    SELECT c.ticker AS company, f.financial_year,
                           li.canonical_name AS metric, f.value_crore AS value,
                           'INR crore' AS unit, f.value_as_printed,
                           f.unit_as_printed, f.pdf_page, f.printed_page,
                           d.source_file, d.source_url, d.sha256,
                           f.validation_status
                    FROM fact_financials f
                    JOIN dim_company c ON c.company_id = f.company_id
                    JOIN dim_line_item li ON li.line_item_id = f.line_item_id
                    JOIN dim_document d ON d.document_id = f.document_id
                    WHERE c.ticker = ? AND li.canonical_name = ?
                      AND f.validation_status IN (?, ?, ?)
                    ORDER BY f.financial_year
                """, [ticker, metric, *ALLOWED_VALIDATION])
                return self._records(cursor)
            finally:
                con.close()
        if metric in DERIVED_METRICS:
            return [
                result
                for fy in (f"FY{year}" for year in range(2022, 2027))
                for result in self.company_metric(ticker, fy, metric)
            ]
        raise ValueError(f"Trend metric is not whitelisted: {metric!r}")

    def compare_companies(self, tickers: Iterable[str], financial_year: str,
                          metric: str) -> list[dict]:
        tickers = list(dict.fromkeys(tickers))
        if not tickers:
            raise ValueError("At least one company ticker is required.")
        if metric in LINE_ITEMS or metric in DERIVED_METRICS:
            rows = []
            for ticker in tickers:
                rows.extend(self.company_metric(ticker, financial_year, metric))
            return rows
        if metric in METRIC_TO_RATIO:
            metric = METRIC_TO_RATIO[metric]
        if metric not in RATIO_METRICS:
            raise ValueError(f"Comparison metric is not whitelisted: {metric!r}")
        placeholders = ", ".join("?" for _ in tickers)
        sql = f"""
            SELECT c.ticker AS company, r.financial_year, r.metric, r.value,
                   r.unit, r.formula_version, r.missing_reason, r.validation_status,
                   i.input_name, i.input_value, i.pdf_page AS input_pdf_page,
                   d.source_file, d.source_url, d.sha256 AS source_sha256
            FROM fact_ratios r
            JOIN dim_company c ON c.company_id = r.company_id
            LEFT JOIN fact_ratio_inputs i
              ON i.company_id=r.company_id AND i.financial_year=r.financial_year
             AND i.metric=r.metric
            LEFT JOIN dim_document d ON d.document_id=i.document_id
            WHERE c.ticker IN ({placeholders}) AND r.financial_year = ?
              AND r.metric = ? AND r.validation_status IN (?, ?, ?)
            ORDER BY c.ticker, i.input_name
        """
        con = self._connect()
        try:
            records = self._records(con.execute(
                sql, [*tickers, financial_year, metric, *ALLOWED_VALIDATION]
            ))
            return self._collapse_ratio_records(records)
        finally:
            con.close()
