"""Run a local retrieval smoke test without calling Gemini.

Examples:
  python scripts/rag_retrieval_smoke_test.py --mode bm25 --company HCLT --year FY2024
  python scripts/rag_retrieval_smoke_test.py --mode dense --company INFY --year FY2025
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.rag.hybrid_retrieval import hybrid_retrieve


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--question", default="What does the annual report say about revenue growth and business outlook?")
    parser.add_argument("--company", choices=["TCS", "INFY", "WIPRO", "HCLT", "TECHM"])
    parser.add_argument("--year", choices=[f"FY{year}" for year in range(2022, 2027)])
    parser.add_argument("--mode", choices=["bm25", "dense", "hybrid"], default="bm25")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()

    results = hybrid_retrieve(
        args.question,
        company=args.company,
        financial_year=args.year,
        top_k=args.top_k,
        mode=args.mode,
        repo_root=ROOT,
    )
    payload = {
        "query": args.question,
        "mode": args.mode,
        "company": args.company,
        "financial_year": args.year,
        "result_count": len(results),
        "results": [
            {
                "rank": rank,
                "chunk_id": item.get("chunk_id"),
                "company": item.get("company"),
                "financial_year": item.get("financial_year"),
                "section": item.get("section"),
                "pdf_page": item.get("page_start", item.get("page_number")),
                "source_file": item.get("source_file"),
                "score": item.get("score", item.get("rrf_score")),
                "text_preview": (item.get("text") or "")[:500],
            }
            for rank, item in enumerate(results, start=1)
        ],
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if results else 2


if __name__ == "__main__":
    raise SystemExit(main())
