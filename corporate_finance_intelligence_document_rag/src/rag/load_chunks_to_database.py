"""Load section-aware chunks into DuckDB's text_chunks/fact_disclosures tables."""
from __future__ import annotations

import argparse
from pathlib import Path

from src.utils.config import load_configs

ROOT = Path(__file__).resolve().parents[2]


def load_chunks_to_database(repo_root: str | Path = ROOT) -> int:
    root = Path(repo_root).resolve()
    configs = load_configs(root)
    database_file = configs["settings"]["paths"]["database_file"]
    chunks_file = configs["model"]["index"]["chunks_file"]
    if not database_file.exists():
        raise FileNotFoundError(f"Database not found: {database_file}. Build financial facts first.")
    if not chunks_file.exists():
        raise FileNotFoundError(f"Chunk parquet not found: {chunks_file}. Run src.rag.build_chunks first.")
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError("DuckDB is required to load chunks.") from exc

    con = duckdb.connect(str(database_file))
    try:
        escaped = str(chunks_file).replace("'", "''")
        chunks = con.execute(
            f"SELECT * FROM read_parquet('{escaped}')"
        ).fetchdf().to_dict(orient="records")
        if not chunks:
            raise ValueError("Chunk parquet is empty.")
        existing = con.execute("SELECT COUNT(*) FROM text_chunks").fetchone()[0]
        if existing:
            raise RuntimeError(
                f"text_chunks already contains {existing} rows. Rebuild the database or explicitly clear generated document tables."
            )
        chunk_rows = []
        disclosure_rows = []
        for row in chunks:
            ticker = row.get("ticker") or row.get("company")
            fy = row["financial_year"]
            if not ticker or not fy or not row.get("chunk_id") or not row.get("text") or not row.get("document_id"):
                raise ValueError(f"Chunk missing required document/company/FY/text metadata: {row.get('chunk_id')}")
            chunk_rows.append((
                row["chunk_id"], row["document_id"], ticker, fy, row.get("document_type") or "annual_report",
                row.get("section") or "unclassified", int(row.get("page_start") or row.get("page_number")),
                int(row.get("page_end") or row.get("page_number")),
                row.get("printed_page"), row.get("printed_page_end"),
                row["text"], row["source_file"],
            ))
            disclosure_rows.append((
                row["chunk_id"], row["document_id"], ticker, fy, row.get("section") or "unclassified",
                row["chunk_id"], row["source_file"],
                int(row.get("page_start") or row.get("page_number")),
                row.get("section") or "unclassified",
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
