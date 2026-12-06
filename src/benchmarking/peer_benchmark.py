"""Peer benchmarking with directional ranks and explicit comparability warnings."""
from __future__ import annotations

import statistics
from collections import defaultdict
from typing import Any, Iterable

HIGHER_IS_BETTER = {
    "revenue_growth_pct", "gross_margin_pct", "operating_margin_pct",
    "ebitda_margin_pct", "adjusted_ebitda_margin_pct", "pbt_margin_pct",
    "pat_margin_pct", "cfo_margin_pct", "fcf_margin_pct", "current_ratio",
    "quick_ratio", "cash_ratio", "interest_coverage", "asset_turnover",
    "receivables_turnover", "roa_pct", "roe_pct", "roce_pct", "cfo_to_pat",
}
LOWER_IS_BETTER = {
    "total_expenses_to_revenue_pct", "finance_cost_to_revenue_pct",
    "debt_to_equity", "debt_to_assets",
    "net_debt_to_ebitda", "receivable_days",
}


def benchmark_ratios(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    groups = defaultdict(list)
    for row in rows:
        if row.get("value") is None or row.get("missing_reason") is not None:
            continue
        groups[(row["financial_year"], row["metric"], row.get("unit"))].append(row)

    output = []
    for (fy, metric, unit), group in groups.items():
        values = [float(row["value"]) for row in group]
        median = statistics.median(values)
        mean = statistics.mean(values)
        std = statistics.stdev(values) if len(values) > 1 else 0.0
        flags = {
            (row.get("basis", "consolidated"),
             row.get("accounting_framework", "Ind AS"),
             bool(row.get("one_off", row.get("one_off_flag_present", False))))
            for row in group
        }
        if metric in HIGHER_IS_BETTER:
            direction = "higher_is_better"
            rank = lambda value: 1 + sum(other > value for other in values)
        elif metric in LOWER_IS_BETTER:
            direction = "lower_is_better"
            rank = lambda value: 1 + sum(other < value for other in values)
        else:
            direction = "not_interpreted"
            rank = lambda value: None

        for row in group:
            value = float(row["value"])
            output.append({
                "company": row["company"],
                "financial_year": fy,
                "metric": metric,
                "value": value,
                "unit": unit,
                "peer_count": len(group),
                "peer_median": median,
                "deviation_from_median": value - median,
                "peer_rank": rank(value),
                "rank_direction": direction,
                "rank_descending": 1 + sum(other > value for other in values),
                "rank_descending_note": "raw-value ordering only; not a performance rank",
                "peer_z_score": ((value - mean) / std) if std > 0 and len(group) >= 3 else None,
                "comparability_warning": (
                    "peer group has fewer than 5 companies" if len(group) < 5
                    else ("reporting basis/framework/one-off flags differ" if len(flags) > 1
                          else None)
                ),
            })
    return output
