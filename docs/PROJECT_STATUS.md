# Project Status

**Last updated:** 2026-12-05

## Scope

Five Indian listed IT companies (TCS, Infosys, Wipro, HCLTech and Tech Mahindra), FY2022–FY2026, consolidated Ind AS, monetary values standardised to INR crore only after source unit verification. The approved architecture and `DECISIONS.md` remain authoritative.

## Verified document/RAG assets

The supplied source and generated-assets archives were combined and audited locally:

- 25 annual-report PDFs are present under `data/raw/annual_reports/`.
- All 25 PDF SHA-256 values match `reports/source_manifest.csv`.
- 11,016 extracted page records are present.
- 5,376 narrative chunks are present.
- Embeddings are aligned at 5,376 × 384; 5,376 metadata records are present.
- FAISS and BM25 index files are present.
- The corpus retains company/FY/page metadata.

The dense/hybrid coverage audit run by the project owner returned results for all 25 company-year slices in both modes (50 execution checks). It verifies mode execution, filters and provenance; it is not a relevance benchmark.

## Verified orchestration / Gemini state

- Gemini is configured as `gemini-3.8-flash`; the API key is supplied through the environment and is not stored in project files.
- A live Infosys FY2025 cybersecurity question completed using hybrid retrieval and Gemini. The deterministic validator returned `valid: true`, zero unmatched numbers, zero invalid citations, and one citation token checked.
- This is a successful end-to-end smoke test only. It does not establish answer quality across the corpus or complete citation coverage for every retrieved passage.
- The citation prompt fix is in `src/orchestration/assemble.py`; `LocalEvidenceAssembler` is present and importable.

## Structured financial track — blocked, not complete

- `reports/financial_fact_value_review.csv` contains 365 candidate rows across income statement, balance sheet and cash-flow statements.
- The enriched review file is `reports/financial_fact_review_enriched.csv`. It contains source-page context for all 365 rows.
- 134 rows have proposed values and units, but those remain unverified candidates. 162 require manual value/row review; 69 lack an established source-page unit. Additional rows have column-order, duplicate-scope or OCR issues.
- **Zero facts are approved for database loading.** No automatic approval is permitted.
- `reports/source_register.csv` has 25 rows, but exact direct PDF URLs and download dates are still blank.
- No populated, validated DuckDB financial database or final ratio outputs are present in the supplied asset bundle.

Therefore no financial fact, ratio, peer comparison or anomaly result should be described as newly verified from the 365-row review queue. The earlier historical 25-row income-statement/ratio results are not included in this current asset bundle and must be reintroduced only with their source evidence.

## Tests and engineering checks

- The project owner previously reported **102 passed** in the active Windows project after the retrieval/Gemini updates.
- The reconstructed source-and-assets snapshot, with the v9–v12.1 updates and final audit helper, passed **71 tests** in the authoring environment.
- Python compilation completed for `src`, `scripts`, `app` and `evaluation`.
- A non-destructive release audit is available as `scripts/final_project_audit.py`; it writes `reports/final_project_audit.json`.

## Release blockers

1. Complete exact direct PDF URLs and download dates in `reports/source_register.csv`.
2. Review and approve the financial facts required for the selected MVP statements; do not bulk-approve candidate values.
3. Standardise approved facts, run accounting identities, and build/populate DuckDB.
4. Generate and validate ratio, benchmark and anomaly outputs from approved facts.
5. Create a manually reviewed retrieval/QA gold set and report Precision@K, Recall@K, MRR, citation accuracy and abstention quality.
6. Run the populated five-page dashboard and fresh-clone workflow on Windows.

## Release decision

The document RAG pipeline and one live Gemini answer path are operational. The full corporate-finance MVP is **not yet complete** because structured financial facts are not approved, source provenance is incomplete, and formal retrieval/QA evaluation plus populated financial dashboard integration remain open.

### Financial fact evidence audit update
An automated PDF-page evidence audit is now available via `python scripts/audit_financial_fact_candidates.py`. It checks all 365 enriched candidate rows against the source PDFs and writes `reports/financial_fact_evidence_audit.csv` plus a JSON summary. The audit is evidence triage only: no rows are approved, and the financial-data gate remains closed until the facts are reviewed and approved under the project's data-governance rules.
