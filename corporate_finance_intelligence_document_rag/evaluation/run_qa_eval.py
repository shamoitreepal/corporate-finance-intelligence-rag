"""Aggregate human-scored QA gold cases; does not use an LLM judge."""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime
from pathlib import Path

from evaluation.metrics import evaluate_human_qa

ROOT = Path(__file__).resolve().parents[1]


def run_qa_evaluation(gold_file: str | Path, repo_root: str | Path = ROOT) -> dict:
    root = Path(repo_root).resolve()
    path = Path(gold_file)
    if not path.is_absolute():
        path = root / path
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    scored = [
        row for row in rows
        if any(str(row.get(key, "")).strip() for key in (
            "faithful", "citation_accurate", "relevant", "abstention_correct"
        ))
    ]
    result = {
        "run_timestamp": datetime.now().astimezone().isoformat(),
        "gold_file": str(path),
        **evaluate_human_qa(scored),
    }
    output_dir = root / "evaluation/results"
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f"qa_eval_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    result["output_file"] = str(output)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", default="evaluation/gold/qa_gold.csv")
    args = parser.parse_args()
    print(json.dumps(run_qa_evaluation(args.gold), indent=2))


if __name__ == "__main__":
    main()
