# Release status — 2026-12-05

## Verified in the consolidated workspace

- 25 annual-report PDFs are present under `data/raw/annual_reports/`.
- All 25 PDF SHA-256 hashes match `reports/source_manifest.csv`.
- 11,016 extracted page records are present.
- 5,376 narrative chunks are present.
- 5,376 embedding metadata records align with the 5,376 × 384 float32 embedding matrix.
- FAISS and BM25 index files are present.
- Gemini is configured as `gemini-3.8-flash`; no API key value is stored in this repository.
- The five Windows test failures reported on 2026-12-05 were reproduced as regression cases and their fixes pass in this consolidated source snapshot.
- Consolidated test result in this authoring environment: 68 passed.

## Not yet verified / release blockers

1. `reports/source_register.csv` and `reports/source_manifest.csv` have no exact direct PDF URLs or recorded download dates. Do not infer a download date from a ZIP timestamp.
2. `reports/financial_fact_value_review.csv` contains 365 candidate rows; none is approved for database loading. The candidate evidence audit is not equivalent to human verification.
3. The DuckDB financial database has not been built against reviewer-approved source facts. This authoring environment does not have DuckDB installed, so the actual DuckDB integration build was not executed here.
4. A manually curated retrieval gold set and scored QA gold set are not present; retrieval/QA quality metrics therefore remain unmeasured.
5. A fresh Windows end-to-end run of database loading, Streamlit pages, and live Gemini orchestration is still required after the final consolidated source is installed.

## Safe project claim

The project has a reproducible annual-report corpus and working local narrative retrieval assets, with evidence-constrained Gemini orchestration previously exercised in the user's Windows environment. It is not yet defensible to claim that the structured financial database or company-level financial metrics are fully populated and verified.

## Release decision

Keep unapproved financial facts out of DuckDB and keep unavailable-data states visible in the dashboard. Do not fabricate financial observations, source URLs, download dates, retrieval scores, or validation results.
