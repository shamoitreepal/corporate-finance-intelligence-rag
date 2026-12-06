"""Load section-aware chunks into DuckDB's text_chunks/fact_disclosures tables."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from src.utils.config import load_configs

ROOT = Path(__file__).resolve().parents[2]


def read_chunk_corpus(parquet_file: Path, jsonl_file: Path) -> list[dict[str, Any]]:
    """Read the configured Parquet corpus, falling back to its JSONL mirror."""
    if parquet_file.is_file():
        try:
            import duckdb
        except ImportError:
            # DuckDB is also required by the caller to write the database; if it
            # is not installed, report a clear dependency error at the entrypoint.
            duckdb = None
        if duckdb is not None:
            con = duckdb.connect(":memory:")
            try:
                escaped = str(parquet_file).replace("'", "''")
                return con.execute(
                    f"SELECT * FROM read_parquet('{escaped}')"
                ).fetchdf().to_dict(orient="records")
            finally:
                con.close()

    if not jsonl_file.is_file():
        raise FileNotFoundError(
            f"Neither chunk Parquet nor JSONL corpus exists: {parquet_file}; {jsonl_file}"
        )
    rows: list[dict[str, Any]] = []
    with jsonl_file.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid chunk JSONL at line {line_number}: {exc}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"Chunk JSONL line {line_number} is not an object.")
            rows.append(row)
    return rows


def load_chunks_to_database(
    repo_root: str | Path = ROOT,
    *,
    database_file: str | Path | None = None,
) -> int:
    root = Path(repo_root).resolve()
    configs = load_configs(root)
    database_file = Path(database_file) if database_file else configs["settings"]["paths"]["database_file"]
    if not database_file.is_absolute():
        database_file = (root / database_file).resolve()
    index_cfg = configs["model"]["index"]
    chunks_file = index_cfg["chunks_file"]
    chunks_jsonl_file = index_cfg["chunks_jsonl_file"]
    if not database_file.exists():
        raise FileNotFoundError(f"Database not found: {database_file}. Build the document database first.")
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError("DuckDB is required to load chunks into the database.") from exc

    chunks = read_chunk_corpus(chunks_file, chunks_jsonl_file)
    if not chunks:
        raise ValueError("Chunk corpus is empty.")

    con = duckdb.connect(str(database_file))
    try:
        existing_ids = [row[0] for row in con.execute("SELECT chunk_id FROM text_chunks").fetchall()]
        disclosure_ids = [row[0] for row in con.execute("SELECT disclosure_id FROM fact_disclosures").fetchall()]
        expected_ids = [row["chunk_id"] for row in chunks]
        if existing_ids or disclosure_ids:
            same_chunks = len(existing_ids) == len(expected_ids) and set(existing_ids) == set(expected_ids)
            same_disclosures = len(disclosure_ids) == len(expected_ids) and set(disclosure_ids) == set(expected_ids)
            if same_chunks and same_disclosures:
                return len(existing_ids)
            raise RuntimeError(
                "Document tables already contain a partial or different corpus. "
                "Refusing to append or overwrite it. Use a fresh database after reviewing the corpus."
            )

        chunk_rows = []
        disclosure_rows = []
        for row in chunks:
            ticker = row.get("ticker") or row.get("company")
            fy = row["financial_year"]
            page_start = row.get("page_start") or row.get("page_number")
            page_end = row.get("page_end") or row.get("page_number")
            if (
                not ticker or not fy or not row.get("chunk_id") or not row.get("text")
                or not row.get("document_id") or not page_start or not page_end
                or not row.get("source_file")
            ):
                raise ValueError(f"Chunk missing required document/company/FY/page/text metadata: {row.get('chunk_id')}")
            chunk_rows.append((
                row["chunk_id"], row["document_id"], ticker, fy,
                row.get("document_type") or "annual_report",
                row.get("section") or "unclassified", int(page_start), int(page_end),
                row.get("printed_page") or row.get("printed_page_start"),
                row.get("printed_page_end"), row["text"], row["source_file"],
            ))
            disclosure_rows.append((
                row["chunk_id"], row["document_id"], ticker, fy,
                row.get("section") or "unclassified", row["chunk_id"],
                row["source_file"], int(page_start), row.get("section") or "unclassified",
            ))

        con.execute("BEGIN TRANSACTION")
        con.executemany(
            """INSERT INTO text_chunks
               (chunk_id, document_id, company_id, financial_year, document_type, section,
                page_start, page_end, printed_page_start, printed_page_end,
                text, source_file)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            chunk_rows,
        )
        con.executemany(
            """INSERT INTO fact_disclosures
               (disclosure_id, document_id, company_id, financial_year, disclosure_type,
                chunk_id, source_file, pdf_page, section)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            disclosure_rows,
        )
        con.execute("COMMIT")
        return len(chunk_rows)
    except Exception:
        try:
            con.execute("ROLLBACK")
        except Exception:
            pass
        raise
    finally:
        con.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(f"Loaded chunks: {load_chunks_to_database()}")


if __name__ == "__main__":
    main()
