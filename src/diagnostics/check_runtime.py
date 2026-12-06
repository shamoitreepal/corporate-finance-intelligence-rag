"""Report local runtime readiness without exposing secrets or making API calls."""
from __future__ import annotations

import importlib.util
import json
import os
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

MODULES = {
    "numpy": "numpy",
    "pandas": "pandas",
    "pyyaml": "yaml",
    "pymupdf": "pymupdf",
    "duckdb": "duckdb",
    "faiss_cpu": "faiss",
    "sentence_transformers": "sentence_transformers",
    "rank_bm25": "rank_bm25",
    "google_genai": "google.genai",
    "streamlit": "streamlit",
    "plotly": "plotly",
    "scikit_learn": "sklearn",
    "pytest": "pytest",
}


def _available(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def build_report(root: Path = ROOT) -> dict:
    modules = {name: _available(module) for name, module in MODULES.items()}
    model_config_path = root / "configs" / "model_config.yaml"
    api_env_name = "GEMINI_API_KEY"
    try:
        import yaml
        config = yaml.safe_load(model_config_path.read_text(encoding="utf-8"))
        api_env_name = config.get("llm", {}).get("api_key_env", api_env_name)
    except Exception:
        pass

    assets = {
        "chunk_jsonl": (root / "data/processed/chunks.jsonl").is_file(),
        "chunk_parquet": (root / "data/processed/indexes/chunks.parquet").is_file(),
        "embedding_matrix": (root / "data/processed/indexes/embeddings.npy").is_file(),
        "embedding_metadata": (root / "data/processed/indexes/embedding_metadata.jsonl").is_file(),
        "faiss_index": (root / "data/processed/indexes/faiss.index").is_file(),
        "bm25_index": (root / "data/processed/indexes/bm25.pkl").is_file(),
        "source_manifest": (root / "reports/source_manifest.csv").is_file(),
        "financial_fact_review": (root / "reports/financial_fact_value_review.csv").is_file(),
        "source_register": (root / "reports/source_register.csv").is_file(),
        "standardised_facts_csv": (root / "data/processed/standardised_financial_facts.csv").is_file(),
        "database_file": (root / "database/finance.duckdb").is_file(),
    }
    approved_fact_rows = 0
    verified_source_rows = 0
    if assets["financial_fact_review"]:
        with (root / "reports/financial_fact_value_review.csv").open(
            "r", encoding="utf-8-sig", newline=""
        ) as handle:
            approved_fact_rows = sum(
                (row.get("approved_for_database") or "").strip().lower() in {"true", "1", "yes"}
                and row.get("validation_status") in {"identity_checked", "hand_verified", "manual_override"}
                for row in csv.DictReader(handle)
            )
    if assets["source_register"]:
        with (root / "reports/source_register.csv").open(
            "r", encoding="utf-8-sig", newline=""
        ) as handle:
            verified_source_rows = sum(
                (row.get("source_verification_status") or "").strip().lower()
                in {"verified", "source_verified"}
                and (row.get("official_url") or "").strip().lower().endswith(".pdf")
                and bool((row.get("download_date") or "").strip())
                for row in csv.DictReader(handle)
            )
    capabilities = {
        "document_keyword_retrieval": assets["bm25_index"] and modules["pyyaml"],
        "local_evidence_answering": assets["bm25_index"] and modules["pyyaml"],
        "document_dense_retrieval": (
            assets["embedding_matrix"] and assets["embedding_metadata"]
            and modules["sentence_transformers"] and modules["numpy"]
        ),
        "duckdb_database_build": modules["duckdb"],
        "document_database_build": (
            modules["duckdb"] and assets["source_manifest"]
            and (assets["chunk_parquet"] or assets["chunk_jsonl"])
        ),
        "financial_database_build": (
            modules["duckdb"] and approved_fact_rows > 0
            and verified_source_rows > 0
        ),
        "gemini_answer_generation": modules["google_genai"] and bool(os.environ.get(api_env_name)),
        "streamlit_dashboard": modules["streamlit"],
        "automated_tests": modules["pytest"],
    }
    return {
        "project_root": str(root),
        "modules": modules,
        "assets": assets,
        "gemini_key_variable_name": api_env_name,
        "gemini_key_present": bool(os.environ.get(api_env_name)),
        "approved_financial_fact_rows": approved_fact_rows,
        "verified_source_register_rows": verified_source_rows,
        "capabilities": capabilities,
        "notes": [
            "This diagnostic does not make network calls and never prints API key values.",
            "BM25 uses the persisted token corpus and does not require NumPy, FAISS, DuckDB or Gemini. Dense retrieval uses NumPy exact search when FAISS is unavailable.",
            "Local evidence-only answering requires the BM25 assets and YAML configuration but makes no LLM API call.",
            "Financial facts remain unavailable until reviewed rows are explicitly approved and source-register entries are verified.",
        ],
    }


def main() -> None:
    print(json.dumps(build_report(), indent=2))


if __name__ == "__main__":
    main()
