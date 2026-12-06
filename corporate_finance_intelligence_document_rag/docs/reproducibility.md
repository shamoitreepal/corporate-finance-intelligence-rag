# Reproducibility and local execution

## Environment

Use Python 3.11+ (the original development decision recorded Python 3.12.3). Create a project-local virtual environment and install the approved requirements.

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

For CPU-only local embedding, install the CPU PyTorch build appropriate to your platform before installing `sentence-transformers` if pip attempts to pull CUDA packages.

## Restore source PDFs

Place the manually downloaded official annual-report PDFs under:

```text
data/raw/annual_reports/{TICKER}/
```

Keep original PDFs immutable. Do not commit PDFs or API keys.

## Phase 2 — Manifest

```powershell
python -c "from src.data_collection.build_manifest import build_manifest; build_manifest('data/raw/annual_reports', 'reports/source_manifest.csv', source_register='reports/source_register.csv')"
```

The manifest records relative path, hash, page count, readable pages and file size. Supply official URL/download-date metadata via a CSV source register when available. The manifest builder does not download files.

## Phase 3 — Candidate pages and manual review

```powershell
python -m src.extraction.extract_statement_candidates --pdf-root data/raw/annual_reports --output reports/statement_page_candidates.csv
```

Candidate page hits are not verified statements. Review each PDF page, its reporting basis/framework and printed unit. Transcribe/approve facts into `data/interim/manual_statement_rows.csv` using the header in `data/interim/manual_statement_rows_template.csv`.

## Standardise facts

```powershell
python -m src.preprocessing.standardize_statement_rows --input data/interim/manual_statement_rows.csv
# Add --overrides data/interim/manual_overrides.csv only when corrections exist.
```

This writes:
- `data/processed/standardised_financial_facts.csv`
- `reports/statement_validation_summary.csv`

Rows with missing provenance, units, unsupported basis/framework or duplicate facts fail. Values are not inferred. Optional overrides must match exactly one source fact and include the original parsed value, replacement value, reason and reviewer; original values and reviewer metadata are retained.

## Structured analytics and DuckDB

After `standardised_financial_facts.csv` has been reviewed:

```powershell
python -m src.financial_analysis.build_database --input data/processed/standardised_financial_facts.csv --rebuild
```

The build creates dimensions, original primary financial facts, separate restatement comparisons, ratio results and their input provenance, peer benchmarks and statistical anomaly signals. Comparative observations are excluded from ratio inputs. `--rebuild` replaces the generated database; it does not alter source PDFs or reviewed CSVs.

## RAG pipeline

1. Extract page-level text to `data/processed/text/extracted_pages.jsonl`:

```powershell
python -m src.extraction.extract_reports
```

2. Run `python -m src.rag.build_chunks` to create deterministic `chunks.jsonl` and the approved `chunks.parquet` index corpus. Production chunking uses the configured embedding model tokenizer and excludes BRSR/CSR and financial-statement pages.
3. Configure the selected Sentence Transformers model in `configs/model_config.yaml`.
4. Run `python -m src.rag.create_embeddings`.
5. Run `python -m src.rag.build_faiss_index`.
6. Run `python -m src.rag.build_bm25_index`.
7. Run `python -m src.rag.load_chunks_to_database` after the structured database exists, to populate `text_chunks` and `fact_disclosures`.
8. Complete the manually reviewed retrieval gold set, then run:

```powershell
python -m evaluation.run_retrieval_eval --gold evaluation/gold/retrieval_gold.csv
```

The evaluation compares dense, BM25, hybrid and hybrid-plus-rerank, and records actual metrics/latency in a dated JSON file and DuckDB when available. Reranking remains disabled until the measured results justify adoption.

The old Gemini-embedding index is not dimension/model-compatible with the Sentence Transformers architecture. Rebuild embeddings and FAISS after restoring chunks; do not mix old and new embedding spaces.

## QA evaluation

After manually scoring QA gold cases, load the gold tables and aggregate the human rubric:

```powershell
python -m evaluation.load_gold_sets --retrieval evaluation/gold/retrieval_gold.csv --qa evaluation/gold/qa_gold.csv
python -m evaluation.run_qa_eval --gold evaluation/gold/qa_gold.csv
```

This is a human-scored rubric, not an LLM judge.

## Tests and app

```powershell
python -m pytest -q
python -m streamlit run app/app.py
```

The complete live flow also requires DuckDB, FAISS, Sentence Transformers, the restored PDF/data assets and a configured Gemini model/API key. A successful unit-test run alone does not establish end-to-end readiness.
