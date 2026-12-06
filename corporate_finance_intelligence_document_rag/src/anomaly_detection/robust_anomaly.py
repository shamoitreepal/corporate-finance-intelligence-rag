"""Robust historical and peer-deviation flags; flags are investigation signals only."""
from __future__ import annotations

import statistics
from collections import defaultdict
from typing import Any, Iterable

MAD_SCALE = 1.4826
PUBLISHABLE_STATUSES = {"identity_checked", "hand_verified", "manual_override"}


def _robust_z(value: float, history: list[float]):
    if len(history) < 3:
        return None, "insufficient_history"
    median = statistics.median(history)
    mad = statistics.median(abs(x - median) for x in history)
    if mad == 0:
        return (0.0, None) if value == median else (None, "zero_mad_nonzero_deviation")
    return (value - median) / (MAD_SCALE * mad), None


def detect_anomalies(rows: Iterable[dict[str, Any]], threshold: float = 3.5):
    """Detect unusual values only in validated data, grouped by metric and unit."""
    if threshold <= 0:
        raise ValueError("threshold must be positive")
    data = [
        row for row in rows
        if row.get("value") is not None
        and row.get("validation_status", "identity_checked") in PUBLISHABLE_STATUSES
    ]
    by_company_metric = defaultdict(list)
    by_fy_metric = defaultdict(list)
    for row in data:
        unit = row.get("unit")
        by_company_metric[(row["company"], row["metric"], unit)].append(row)
        by_fy_metric[(row["financial_year"], row["metric"], unit)].append(row)

    results = []
    for row in data:
        unit = row.get("unit")
        history = sorted(
            by_company_metric[(row["company"], row["metric"], unit)],
            key=lambda item: item["financial_year"],
        )
        prior = [
            float(item["value"]) for item in history
            if item["financial_year"] < row["financial_year"]
        ]
        z_score, missing_reason = _robust_z(float(row["value"]), prior)
        peers = [
            float(item["value"])
            for item in by_fy_metric[(row["financial_year"], row["metric"], unit)]
            if item["company"] != row["company"]
        ]
        peer_median = statistics.median(peers) if peers else None
        peer_z, peer_reason = _robust_z(float(row["value"]), peers)
        results.append({
            "company": row["company"],
            "financial_year": row["financial_year"],
            "metric": row["metric"],
            "unit": unit,
            "observed": float(row["value"]),
            "historical_baseline": statistics.median(prior) if prior else None,
            "historical_robust_z": z_score,
            "historical_flag": bool((z_score is not None and abs(z_score) >= threshold) or missing_reason == "zero_mad_nonzero_deviation"),
            "historical_missing_reason": missing_reason,
            "peer_median": peer_median,
            "peer_deviation": None if peer_median is None else float(row["value"]) - peer_median,
            "peer_robust_z": peer_z,
            "peer_flag": bool((peer_z is not None and abs(peer_z) >= threshold) or peer_reason == "zero_mad_nonzero_deviation"),
            "peer_missing_reason": peer_reason,
            "method": "historical_MAD_and_peer_MAD",
            "interpretation": "Investigation signal; not evidence of misconduct.",
        })
    return results


def isolation_forest_experiment(rows: Iterable[dict[str, Any]], *,
                                contamination: float = 0.1,
                                random_state: int = 42) -> list[dict[str, Any]]:
    """Experimental cross-sectional detector; never used as the primary flag."""
    data = [dict(row) for row in rows if row.get("value") is not None]
    if len(data) < 5:
        return []
    try:
        from sklearn.ensemble import IsolationForest
    except ImportError as exc:
        raise RuntimeError("scikit-learn is required for the Isolation Forest experiment.") from exc
    model = IsolationForest(
        contamination=contamination, random_state=random_state, n_estimators=200
    )
    predictions = model.fit_predict([[float(row["value"])] for row in data])
    scores = model.decision_function([[float(row["value"])] for row in data])
    return [
        {
            **row,
            "method": "isolation_forest_experimental",
            "score": float(score),
            "flag": int(prediction) == -1,
            "interpretation": "Experimental investigation signal; not evidence of misconduct.",
        }
        for row, prediction, score in zip(data, predictions, scores)
    ]
