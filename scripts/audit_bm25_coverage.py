"""Smoke-test filtered BM25 retrieval for every company/FY slice in the corpus.

This checks metadata filtering and source provenance, not semantic relevance.
Run: python scripts/audit_bm25_coverage.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.rag.bm25_retrieval import retrieve_bm25
TICKERS = ("TCS", "INFY", "WIPRO", "HCLT", "TECHM")
YEARS = tuple(f"FY{year}" for year in range(2022, 2027))
QUERY = "risk management principal risks mitigation liquidity"


def run_coverage_audit(repo_root: str | Path = ROOT) -> dict:
    checks = []
    errors = []
    for ticker in TICKERS:
        for year in YEARS:
            results = retrieve_bm25(
                QUERY, top_k=5, company=ticker, financial_year=year,
                repo_root=repo_root,
            )
            valid = bool(results) and all(
                row.get("ticker") == ticker
                and row.get("financial_year") == year
                and row.get("chunk_id")
                and row.get("source_file")
                and row.get("page_start") is not None
                and str(row.get("text", "")).strip()
                for row in results
            )
            if not valid:
                errors.append(f"{ticker}/{year}: no results or invalid source metadata")
            checks.append({
                "ticker": ticker, "financial_year": year,
                "result_count": len(results), "metadata_valid": valid,
                "top_chunk_ids": [row.get("chunk_id") for row in results[:3]],
            })
    return {
        "status": "passed" if not errors else "failed",
        "query": QUERY, "slices_checked": len(checks),
        "slices_with_results": sum(item["result_count"] > 0 for item in checks),
        "errors": errors, "checks": checks,
        "qualification": "Smoke test validates filter isolation and provenance only; relevance requires a human-reviewed gold set.",
    }


if __name__ == "__main__":
    report = run_coverage_audit()
    output = ROOT / "reports" / "bm25_coverage_smoke_test.json"
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if report["status"] != "passed":
        raise SystemExit(1)
