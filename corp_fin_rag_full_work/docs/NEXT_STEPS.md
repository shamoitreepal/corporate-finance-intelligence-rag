# Next Steps — Completion Sprint

The document/RAG track is operational and its assets are present. Do not rebuild embeddings or indexes unless the corpus or embedding model changes. Work only on the release blockers below.

## 1. Close source provenance

`reports/source_register.csv` already has 25 report rows and `reports/source_manifest.csv` has matching SHA-256 values and page counts. Fill the exact direct PDF URL and download date for each report. Archive landing-page URLs are not direct PDF URLs. Do not invent a URL or date.

## 2. Close structured financial data

Review files:
- `reports/financial_fact_value_review.csv` (365 candidate facts)
- `reports/financial_fact_review_enriched.csv` (candidate values plus source-page title, line context and unit proposals)

Current triage: 134 proposed value/unit rows remain unverified; 162 need manual row/value review; 69 lack a source-page unit; 0 are approved. Use the source PDF and printed page for verification. Do not set `approved_for_database=True` based only on parser output or arithmetic consistency.

When facts are approved, populate `data/interim/manual_statement_rows.csv`, run:

```powershell
python -m src.preprocessing.standardize_statement_rows --input data/interim/manual_statement_rows.csv
python -m src.financial_analysis.build_database --input data/processed/standardised_financial_facts.csv --rebuild
```

Then reconcile identity checks, ratio fixtures, DuPont, restatements, peer benchmarks and anomaly flags.

## 3. Formal evaluation

The dense/hybrid coverage audit is not a relevance benchmark. Create a small manually reviewed retrieval gold set and QA gold set, including numeric, document, hybrid and unsupported/abstention questions. Run:

```powershell
python -m evaluation.run_retrieval_eval --gold evaluation/gold/retrieval_gold.csv
python -m evaluation.run_qa_eval --gold evaluation/gold/qa_gold.csv
```

Report only metrics from executed runs. Keep cross-encoder reranking disabled unless it measurably improves the gold set.

## 4. Final Windows release check

```powershell
python scripts/final_project_audit.py
python -m pytest -q
python -m streamlit run app/app.py
```

Confirm all five dashboard pages work with the populated database. Do not claim the full MVP is complete while financial facts remain unapproved or the database is empty.

### Immediate next step: financial fact evidence triage
1. Run `python scripts/audit_financial_fact_candidates.py` from the project root.
2. Inspect the generated summary and prioritised statuses in `reports/financial_fact_evidence_audit.csv`.
3. Resolve value/unit conflicts and only then approve source-supported rows for database loading. Do not bulk-approve evidence matches.
