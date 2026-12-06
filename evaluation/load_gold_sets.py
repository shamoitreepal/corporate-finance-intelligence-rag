"""Load manually reviewed retrieval and QA gold CSVs into DuckDB."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "database/finance.duckdb"


def _read(path):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_gold_sets(retrieval_csv, qa_csv, database_file=DATABASE):
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError("DuckDB is required to load gold sets.") from exc
    retrieval = _read(retrieval_csv)
    qa = _read(qa_csv)
    retrieval = [r for r in retrieval if r.get("question") and r.get("relevant_chunk_ids")]
    qa = [r for r in qa if r.get("question") and r.get("expected_route")]
    con = duckdb.connect(str(database_file))
    try:
        con.execute("BEGIN TRANSACTION")
        if retrieval:
            con.executemany(
                """INSERT INTO eval_retrieval_gold
                   (query_id, question, company_id, financial_year, relevant_chunk_ids)
                   VALUES (?, ?, ?, ?, ?)""",
                [(r["query_id"], r["question"], r.get("company") or None,
                  r.get("financial_year") or None, r["relevant_chunk_ids"])
                 for r in retrieval],
            )
        if qa:
            con.executemany(
                """INSERT INTO eval_qa_gold
                   (question_id, question, expected_route, expected_answer_notes,
                    expected_citation_ids)
                   VALUES (?, ?, ?, ?, ?)""",
                [(r["question_id"], r["question"], r["expected_route"],
                  r.get("expected_answer_notes") or None,
                  r.get("expected_citation_ids") or None) for r in qa],
            )
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()
    return {"retrieval_gold_loaded": len(retrieval), "qa_gold_loaded": len(qa)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retrieval", default="evaluation/gold/retrieval_gold.csv")
    parser.add_argument("--qa", default="evaluation/gold/qa_gold.csv")
    args = parser.parse_args()
    print(load_gold_sets(ROOT / args.retrieval, ROOT / args.qa))


if __name__ == "__main__":
    main()
