"""Persist actually executed evaluation metrics in DuckDB when available."""
from __future__ import annotations

import json
import uuid
from pathlib import Path


def persist_evaluation_run(run: dict, database_file: str | Path) -> dict:
    db = Path(database_file)
    if not db.exists():
        return {"persisted": False, "reason": "database_not_found"}
    try:
        import duckdb
    except ImportError:
        return {"persisted": False, "reason": "duckdb_not_installed"}
    run_id = str(uuid.uuid4())
    con = duckdb.connect(str(db))
    try:
        con.execute("BEGIN TRANSACTION")
        con.execute(
            "INSERT INTO eval_run (run_id, configuration, notes) VALUES (?, ?, ?)",
            (run_id, json.dumps({"k": run["k"], "gold_file": run["gold_file"]}),
             f"Retrieval gold sample size: {run['sample_size']}"),
        )
        rows = []
        for method, result in run["results"].items():
            if result.get("status") != "completed":
                continue
            for key, value in result.items():
                if key in {"status", "sample_size", "latency_ms_samples"} or not isinstance(value, (int, float)):
                    continue
                rows.append((run_id, f"{method}.{key}", float(value),
                             int(result["sample_size"]), json.dumps({"method": method})))
        if rows:
            con.executemany(
                """INSERT INTO eval_result
                   (run_id, metric_name, metric_value, sample_size, details)
                   VALUES (?, ?, ?, ?, ?)""",
                rows,
            )
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()
    return {"persisted": True, "run_id": run_id, "metrics_persisted": len(rows)}
