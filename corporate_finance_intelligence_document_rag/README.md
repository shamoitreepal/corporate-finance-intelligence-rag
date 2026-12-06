# Corporate Finance Intelligence & RAG

**Financial Performance Analysis and Evidence-Grounded Research for Five Indian IT Companies (FY2022–FY2026)**

This release delivers the annual-report document-RAG system and grounded research assistant. A separate structured financial-analysis track is included in the repository but remains gated until financial observations receive source-level human verification.

## Scope

- **Companies:** TCS, Infosys, Wipro, HCLTech and Tech Mahindra.
- **Period:** FY2022–FY2026 (FY2026 ends 31 March 2026).
- **Basis:** consolidated Ind AS only.
- **Currency:** source value and printed unit retained; monetary values normalised to INR crore through one conversion function.
- **Narrative RAG corpus:** MD&A, Board/Directors' report, risk management, outlook, liquidity and capex discussion. BRSR/CSR and financial statement pages are excluded from the v1 narrative index.

The release bundle includes all 25 annual-report PDFs, their SHA-256 manifest, extracted page text, narrative chunks, embedding metadata, embeddings, and FAISS/BM25 indexes. The PDF hashes were checked against the manifest. The manifest currently lacks exact direct PDF URLs and download dates; this provenance gap is documented in `docs/source_register.md` and `docs/data_gaps.md`.

## Release scope (this version)

**Released:** annual-report document retrieval (company/FY filters, dense + BM25 hybrid search), evidence-grounded Gemini answer generation, citation/numeric validation, and the Streamlit research assistant.

**Not released as validated analytics:** financial statement facts, ratios, peer comparisons, and anomaly findings. The financial-analysis code is retained, but the 365 candidate facts remain unapproved and the DuckDB financial database is not populated. The UI must show unavailable-data states rather than fabricate values.

## Architecture

The implementation follows `docs/architecture.md` and `docs/DECISIONS.md`.

### Structured financial track

1. Manually download official annual reports and record their source URLs.
2. Generate a SHA-256/page/text manifest.
3. Locate candidate statement pages; manually verify basis and printed units.
4. Transcribe/review income statement, balance sheet and cash-flow facts.
5. Standardise monetary values to INR crore and run accounting identity checks.
6. Load validated long-form facts into DuckDB.
7. Calculate ratios, DuPont, peer benchmarks and anomaly signals.

### Document/RAG track

1. Extract page-level text and preserve company, FY, PDF page and source file.
2. Chunk only approved narrative sections; exclude BRSR/CSR and financial statements.
3. Build local Sentence Transformers embeddings and a FAISS flat inner-product index.
4. Build BM25 and fuse rankings using configured weighted Reciprocal Rank Fusion.
5. Evaluate dense, hybrid and hybrid-plus-rerank on a manually reviewed retrieval gold set. Reranking remains disabled until it demonstrates a measured improvement.

### Orchestration

- NUMERIC: read-only, parameterised, whitelisted DuckDB tools.
- DOCUMENT: filtered annual-report retrieval.
- HYBRID: both structured outputs and retrieved passages.
- UNSUPPORTED: abstention.
- Every generated number must match numeric tool output; every document citation must resolve to a retrieved chunk.

## Technology

Python, Pandas, NumPy, DuckDB, PyMuPDF, Sentence Transformers, FAISS CPU, rank_bm25, Gemini API, scikit-learn, Streamlit, Plotly, YAML and pytest. No LangChain, LlamaIndex, hosted vector database or Airflow.

## Installation (Windows PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

For a CPU-only machine, install the CPU PyTorch build appropriate to your Python/platform before installing Sentence Transformers if pip attempts to install CUDA packages.

Create `.env` from `.env.example` and set `GEMINI_API_KEY`. Never commit `.env`.

Before using the live Gemini assembler, set a currently supported model name, `max_output_tokens` and `max_calls_per_day` in `configs/model_config.yaml`. These values are intentionally NULL until verified/configured; the app will not silently guess them.

## Local data workflow

Restore original PDFs under:

```text
data/raw/annual_reports/{TICKER}/
```

Use the source naming/folder conventions in `configs/settings.yaml` and ensure each company/FY maps to exactly one PDF.

### 1. Build the manifest

```powershell
python -c "from src.data_collection.build_manifest import build_manifest; build_manifest('data/raw/annual_reports', 'reports/source_manifest.csv', source_register='reports/source_register.csv')"
```

If you have a source-register CSV with `relative_path` or `filename`, `official_url` and `download_date`, pass it as `source_register=` to `build_manifest`. Missing provenance remains blank.

### 2. Locate and review statements

```powershell
python -m src.extraction.extract_statement_candidates --pdf-root data/raw/annual_reports --output reports/statement_page_candidates.csv
```

Candidate pages are not verified statements. Review each page and record the exact printed unit, consolidated basis, Ind AS framework, PDF page and printed page.

Fill `data/interim/manual_statement_rows_template.csv` and save it as `data/interim/manual_statement_rows.csv`. Use canonical `line_item` values from `configs/line_item_map.yaml`, copy the exact `document_id` from `reports/source_manifest.csv`, retain source-page evidence, set explicit `fact_role`, and complete one-off flags/treatment. If a parsed value needs correction, record it in `data/interim/manual_overrides.csv` using `manual_overrides_template.csv`; include the original value, replacement, reason and reviewer. Never infer missing values or units.

### 3. Standardise reviewed facts

```powershell
python -m src.preprocessing.standardize_statement_rows --input data/interim/manual_statement_rows.csv
# Add --overrides data/interim/manual_overrides.csv only when corrections exist.
```

Outputs:
- `data/processed/standardised_financial_facts.csv`
- `reports/statement_validation_summary.csv`

Resolve failed/duplicate/unverified observations before publishing ratios.

### 4. Build DuckDB and financial analytics

```powershell
python -m src.financial_analysis.build_database --input data/processed/standardised_financial_facts.csv --rebuild
```

The pipeline builds dimensions and financial facts, then calculates ratios, benchmarks and anomaly signals. `--rebuild` deletes and recreates the generated database; it does not change raw PDFs or reviewed CSVs.

### 5. Build the document corpus and indexes

```powershell
python -m src.extraction.extract_reports
python -m src.rag.build_chunks
python -m src.rag.create_embeddings
python -m src.rag.build_faiss_index
python -m src.rag.build_bm25_index
python -m src.rag.load_chunks_to_database
```

Complete `evaluation/gold/retrieval_gold_template.csv` with manually reviewed relevant chunk IDs, save it as `retrieval_gold.csv`, then run:

```powershell
python -m evaluation.run_retrieval_eval --gold evaluation/gold/retrieval_gold.csv
python -m evaluation.load_gold_sets --retrieval evaluation/gold/retrieval_gold.csv --qa evaluation/gold/qa_gold.csv
python -m evaluation.run_qa_eval --gold evaluation/gold/qa_gold.csv
```

The architecture-approved embedding model is configured in `configs/model_config.yaml`. Rebuild the embeddings and FAISS index after changing the embedding model. Do not mix the historical Gemini embedding vectors with the local Sentence Transformers vector space.

### 6. Tests and dashboard

```powershell
python -m pytest -q
python -m streamlit run app/app.py
```

## Dashboard pages

1. Company Overview.
2. Financial Health.
3. Comparative Analysis.
4. Financial Research Assistant.
5. Anomaly Investigation.

The dashboard reads validated DuckDB outputs; it does not calculate financial ratios in UI code. It displays unavailable-data messages when required validated data is absent.

## Financial metric definitions

See `docs/metric_definitions.md`. Key conventions:
- PBT margin = PBT / revenue; PAT margin = PAT / revenue. Neither is automatically the reported operating margin.
- Total debt = borrowings + lease liabilities.
- FCF = operating cash flow − purchases of PPE − purchases of intangible assets.
- Flow-to-balance ratios use average opening/closing balances.
- Missing inputs and zero denominators return NULL with a reason.
- Payable days uses the documented D-012 operating-cost proxy (total expenses less employee costs and finance costs); disclose this assumption.
- Anomaly flags are investigation signals, not evidence of misconduct.

## Current implementation status

The bundled PDF corpus and prebuilt RAG indexes have been verified against the manifest. The final test snapshot contains 68 passing tests in the build environment. See `docs/FINAL_RELEASE_STATUS.md` for exact release scope, known limitations and verification details.

## Release status and financial-data safety gate

The document-RAG release bundle includes the verified 25-report corpus and prebuilt retrieval assets. A prior live Gemini smoke test succeeded in the user's Windows environment; configure the API key locally to use generation. A manually judged retrieval/QA gold-set evaluation has not yet been completed, so retrieval relevance scores are not claimed. The structured financial track is intentionally marked as pending: the 365-row financial review queue has zero approved facts, and the source register is missing direct PDF URLs/download dates. Do not describe financial ratios, peer comparisons or anomaly findings as validated until generated from approved source facts.

**Reviewer approval is explicit.** The statement standardiser writes `approved_for_database=false` by default. After checking the exact annual-report page, printed unit, consolidated basis, Ind AS framework and value, the reviewer must explicitly set `approved_for_database=true` in the input row. The database builder now refuses unapproved facts and non-publishable statuses (`parsed_unverified` or `failed`); it also refuses an empty approved set before deleting or creating a database. Arithmetic identity checks alone do not constitute reviewer approval.

The evidence audit (`python scripts/audit_financial_fact_candidates.py`) is triage only and never approves facts. The final audit (`python scripts/final_project_audit.py`) reports release blockers without changing project data or exposing API keys.

## Current release status

See [`docs/RELEASE_STATUS_2026-12-05.md`](docs/RELEASE_STATUS_2026-12-05.md) for the verified corpus/index state, the consolidated regression-test result, and the remaining data-dependent release gates. The narrative RAG assets are present; structured financial metrics remain unavailable until source facts are reviewed and approved. The application must not imply otherwise.
