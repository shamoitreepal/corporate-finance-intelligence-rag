# Project Status — Document-RAG Release

**Release scope:** annual-report document-RAG system for TCS, Infosys, Wipro, HCLTech and Tech Mahindra, FY2022–FY2026.

## Verified in the consolidated release workspace

- 25 annual-report PDFs are included under `data/raw/annual_reports/`.
- All 25 SHA-256 hashes match `reports/source_manifest.csv`.
- 11,016 extracted page records are included.
- 5,376 narrative chunks are included.
- 5,376 embedding metadata records align with the 5,376 × 384 embedding matrix.
- FAISS and BM25 indexes are included.
- Hybrid retrieval applies company and financial-year filters.
- Gemini evidence-grounded answer generation and citation/numerical validation are implemented. A live smoke test previously succeeded in the user's Windows environment.
- Streamlit research assistant is included.
- Consolidated local build-environment tests: 68 passed.

## Explicitly outside this release

- Financial statement facts are not approved for database loading.
- No populated DuckDB financial database is included.
- Financial ratios, peer comparisons and anomaly findings must not be presented as validated results.
- The 365-row fact review queue is evidence triage only; zero rows are approved.

## Remaining limitations

- Direct official PDF URLs and actual download dates are incomplete in the source register. The included PDF hashes establish file integrity against the manifest, not full source provenance.
- A manually curated retrieval/QA gold set has not been completed; no retrieval relevance score is claimed.
- The user must configure `GEMINI_API_KEY` in a local `.env` file for live answer generation. No secret is included in this release.
- A fresh Windows smoke test of the final packaged copy is still recommended.

## Release decision

The document-RAG system is packaged as the current deliverable with the above scope and limitations. The structured financial-analysis module remains a future extension gated on source-level review and approval of financial facts.
