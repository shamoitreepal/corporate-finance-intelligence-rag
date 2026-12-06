# Implementation audit — 2026-12-04

## Validation executed in the authoring environment

- `python -m pytest -q`: **56 passed**.
- `python -m compileall -q src app evaluation tests`: passed.
- Import smoke test: **34 project modules imported successfully**.
- `reports/company_availability_audit.xlsx`: reopened successfully after adding Source Index and Evidence Limitations sheets.
- No `.env`, API key file or annual-report PDF was found in the uploaded source archive.

## Important environment limitations

The authoring runtime did not have these packages installed:

- DuckDB
- FAISS
- Sentence Transformers
- Transformers
- Google GenAI SDK
- Streamlit

Therefore, the following were **not executed**:
- DuckDB schema creation, financial fact loading, restatement loading, ratio persistence, benchmark/anomaly persistence.
- PDF processing over the user's 25 original annual reports.
- Sentence Transformers model download, embedding generation and FAISS index build.
- Persisted BM25 index build against the real corpus.
- Gemini API call, token usage and live answer validation.
- Streamlit runtime and five-page smoke tests.

The uploaded ZIP did not contain the raw annual-report PDFs, processed financial datasets, embedding matrix, FAISS index or DuckDB database. No actual company financial results have been fabricated or claimed as newly verified.

## Phase 1 evidence status

- The supplied `reports/pdf_audit.csv` contains 25 inventory records (five companies × FY2022–FY2026).
- `reports/source_register.csv` maps each inventory filename to its official archive/index page.
- Direct report PDF URLs and download dates remain blank until confirmed against the actual downloaded PDFs.
- The workbook's Source Index sheet records official archive/index pages and the Evidence Limitations sheet records what the inventory does not prove.
- Consolidated Ind AS basis, statement page numbers, printed units and narrative-section coverage still require inspection of the restored PDFs.

## Important implementation safeguards

- The previous hard-coded statement page/unit/value assumptions were removed from the legacy extraction command. The replacement produces candidate pages only.
- Dash symbols are not silently converted to zero.
- Cost/capex sign normalisation preserves the printed value and records `sign_adjusted`.
- Primary annual-report facts and next-year comparative values are stored separately; comparative values do not enter ratios.
- The database build requires direct PDF URLs, ISO download dates and SHA-256 values in the source manifest.
- Reranking remains disabled until a reviewed retrieval gold set demonstrates improvement.
- Anomaly flags are investigation signals, not misconduct claims.

## Release decision

This is a materially extended implementation with passing unit tests. It is **not yet a completed, integrated MVP**. The local PDFs, direct source URLs, model dependencies, database integration, live Gemini API and Streamlit runtime checks are required before release.
