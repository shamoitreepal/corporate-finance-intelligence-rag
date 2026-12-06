"""Smoke-test dense and hybrid retrieval across all 25 company/FY slices.

This verifies retrieval availability, filter isolation and source provenance.
It does NOT establish semantic relevance; that requires a human-reviewed gold set.

Run from the repository root:
    python scripts/audit_dense_hybrid_coverage.py
Optional:
    python scripts/audit_dense_hybrid_coverage.py --mode dense
    python scripts/audit_dense_hybrid_coverage.py --mode hybrid
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TICKERS = ("TCS", "INFY", "WIPRO", "HCLT", "TECHM")
YEARS = tuple(f"FY{year}" for year in range(2022, 2027))
QUERY = "What cybersecurity risks and controls are discussed?"


def dependency_preflight() -> dict:
    required = {"numpy": "numpy", "yaml": "PyYAML", "sentence_transformers": "sentence-transformers"}
    optional = {"faiss": "faiss-cpu", "duckdb": "duckdb"}
    return {
        "required": {name: importlib.util.find_spec(name) is not None for name in required},
        "optional": {name: importlib.util.find_spec(name) is not None for name in optional},
        "install_command": "python -m pip install sentence-transformers",
    }


def run_coverage_audit(mode: str = "both", repo_root: str | Path = ROOT) -> dict:
    if mode not in {"dense", "hybrid", "both"}:
        raise ValueError("mode must be dense, hybrid or both")
    preflight = dependency_preflight()
    missing = [name for name, ok in preflight["required"].items() if not ok]
    if missing:
        return {
            "status": "blocked", "mode": mode, "missing_required_dependencies": missing,
            "preflight": preflight, "slices_checked": 0, "checks": [],
            "qualification": "No retrieval quality claim is made because dense query embedding dependencies are unavailable.",
        }

    from src.rag.hybrid_retrieval import hybrid_retrieve

    modes = ("dense", "hybrid") if mode == "both" else (mode,)
    checks, errors = [], []
    for retrieval_mode in modes:
        for ticker in TICKERS:
            for year in YEARS:
                try:
                    results = hybrid_retrieve(
                        QUERY, company=ticker, financial_year=year, top_k=5,
                        mode=retrieval_mode, repo_root=repo_root,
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
                        errors.append(f"{retrieval_mode} {ticker}/{year}: empty results or invalid source metadata")
                    checks.append({
                        "mode": retrieval_mode, "ticker": ticker, "financial_year": year,
                        "result_count": len(results), "metadata_valid": valid,
                        "top_chunk_ids": [row.get("chunk_id") for row in results[:3]],
                    })
                except Exception as exc:  # record the first operational blocker per slice
                    errors.append(f"{retrieval_mode} {ticker}/{year}: {type(exc).__name__}: {exc}")
                    checks.append({
                        "mode": retrieval_mode, "ticker": ticker, "financial_year": year,
                        "result_count": 0, "metadata_valid": False, "error": f"{type(exc).__name__}: {exc}",
                    })
                    # A missing model/cache or asset is not slice-specific; avoid 49 repeated failures.
                    if len(checks) == 1 or (len(checks) > 1 and checks[-2].get("error") == checks[-1].get("error")):
                        if len(checks) >= 2:
                            break
            if checks and checks[-1].get("error"):
                break
        if checks and checks[-1].get("error"):
            break

    return {
        "status": "passed" if not errors else "failed", "mode": mode, "query": QUERY,
        "slices_checked": len(checks),
        "slices_with_results": sum(item["result_count"] > 0 for item in checks),
        "errors": errors, "preflight": preflight, "checks": checks,
        "qualification": "This smoke test verifies mode execution, company/FY filtering and source provenance only; semantic relevance requires a human-reviewed gold set.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("dense", "hybrid", "both"), default="both")
    args = parser.parse_args()
    report = run_coverage_audit(args.mode)
    output = ROOT / "reports" / "dense_hybrid_coverage_smoke_test.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
