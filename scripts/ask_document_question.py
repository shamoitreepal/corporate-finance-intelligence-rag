"""Ask a document-only annual-report question through the full Gemini RAG pipeline.

This uses the existing local assets and does not rebuild embeddings or indexes.
Set GEMINI_API_KEY in .env or the process environment before running.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.orchestration.factory import build_orchestrator
from src.orchestration.query_router import classify_query
from src.utils.config import load_configs, load_local_env, get_gemini_api_key


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", help="A document-focused question about one of the five companies.")
    parser.add_argument("--mode", choices=["bm25", "dense", "hybrid"], default=None)
    parser.add_argument("--answer-mode", choices=["local", "gemini"], default="local")
    args = parser.parse_args()

    load_local_env(ROOT)
    if args.answer_mode == "gemini":
        configs = load_configs(ROOT)
        get_gemini_api_key(configs["model"])
    route = classify_query(args.question)
    if route["route"] not in {"DOCUMENT"}:
        raise SystemExit(
            "This helper accepts document-only questions. "
            f"The router classified this as {route['route']} ({route['reason']}). "
            "Use the full Streamlit assistant after the structured database is ready for numeric/hybrid questions."
        )

    orchestrator = build_orchestrator(ROOT, retrieval_mode=args.mode, answer_mode=args.answer_mode)
    result = orchestrator.answer(args.question)
    print(json.dumps({
        "route": result.get("route"),
        "abstained": result.get("abstained"),
        "answer": result.get("answer"),
        "validation": result.get("validation"),
        "citations": [
            {
                "chunk_id": item.get("chunk_id"),
                "company": item.get("company"),
                "financial_year": item.get("financial_year"),
                "section": item.get("section"),
                "pdf_page": item.get("page_start", item.get("page_number")),
                "source_file": item.get("source_file"),
                "passage_excerpt": (item.get("text") or "")[:1200],
            }
            for item in result.get("document_evidence", [])
        ],
    }, indent=2, ensure_ascii=False))
    return 0 if not result.get("abstained") else 2


if __name__ == "__main__":
    raise SystemExit(main())
