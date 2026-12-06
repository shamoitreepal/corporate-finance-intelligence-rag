# Changelog

## 2026-12-04 — Architecture implementation pass

- Added unit conversion, ratio engine, peer benchmarking and robust anomaly modules.
- Added statement-page candidate locator and accounting identity checks.
- Added source-PDF manifest generation with SHA-256 and page/text audit.
- Added DuckDB schema and database initializer/financial-fact loader.
- Added section-aware deterministic chunking and optional cross-encoder reranking.
- Added rule-based query router, injectable orchestrator and answer validator.
- Added retrieval evaluation metrics and corresponding tests.
- Added Phase 1 availability workbook, source-register template and data-gap report.
- Fixed package-relative imports in RAG hybrid retrieval and answer generation.
- Removed the undeclared `python-dotenv` runtime dependency from answer generation; local `.env` values are loaded with the standard library and do not override process environment variables.
- Test result in the implementation environment: 23 passed.
- Not completed: PDF-level source verification, actual three-statement extraction, real-data DuckDB load, reranker evaluation, live Gemini validation and full dashboard integration.


## 2026-12-04 — Architecture implementation hardening

- Added official archive-index source register, 25-row direct-PDF source-register template and workbook source/limitations sheets. Direct report URLs and PDF-level evidence remain pending until raw PDFs are restored.
- Added PDF statement candidate locator and repeated header/footer removal with printed-page capture.
- Removed the previous hard-coded income-statement extractor's embedded page/unit/value assumptions; its legacy command now produces a human-review queue only.
- Added manual-review standardisation with finite numeric checks, printed-unit conversion, consolidated Ind AS enforcement, validation status and explicit one-off treatment.
- Added original/comparative fact roles and `fact_restatements` to preserve D-011 without duplicating primary facts.
- Expanded DuckDB schema and build pipeline for validated facts, ratio-input provenance, ratios, peer benchmarks and anomaly signals.
- Added adjusted EBITDA/expense ratios, full liquidity/leverage/efficiency/cash-flow/return ratios, revenue growth and DuPont.
- Added section-aware model-token chunking, BRSR/CSR and financial-statement exclusion, Sentence Transformers embeddings, FAISS flat-IP, persisted BM25 and configured RRF.
- Added read-only whitelisted SQL tools, four-route orchestration, Gemini evidence-hash cache/cost caps, numerical/citation validation and low-confidence abstention gate.
- Added DuckDB loaders for text chunks/disclosures and evaluation gold sets; added retrieval and human-scored QA evaluation runners.
- Reworked the five Streamlit pages to read validated DuckDB outputs.
- Validation in the authoring environment: 56 pytest tests passed; compileall and 34 module imports passed. DuckDB, FAISS, Sentence Transformers, Streamlit and live Gemini integration remain unexecuted here.


## 2026-12-05 — Database-loader integration fix

- Fixed a missing standard-library `json` import in the anomaly-result DuckDB loader, which otherwise failed when serialising source-page provenance during a financial database build.
- Added a regression test that verifies anomaly rows preserve page provenance and historical robust-score values through the database insert payload.
- This is a code-path fix only; it does not imply that DuckDB is installed or that the database has been built in the current authoring environment.

- Hardened derived SQL-tool metrics: missing statement components no longer trigger `float(None)` or get silently treated as zero, and the derived result now carries the strongest component validation status and its source pages.
- Full suite: 77 passed; restored asset audit passed with warnings and zero integrity errors; HCLTech FY2024 BM25 retrieval smoke test returned five source-linked passages.

## 2026-12-05 — Corpus and evaluation hardening

- Added a strict RAG corpus contract audit: all 25 ticker/FY slices must be represented; chunk IDs must be unique; required provenance metadata and valid page ranges must be present; only the five approved narrative sections are accepted (BRSR/CSR and unknown sections fail the audit).
- Added duplicate-safe Precision@k, Recall@k and MRR calculations so repeated chunk IDs cannot inflate retrieval scores.
- Fixed retrieval-evaluation runners to propagate the selected repository root into hybrid and reranked retrieval; added positive-k validation.
- Added a 25-slice BM25 smoke-test command. Current run returned five source-linked passages for every company/FY slice (25/25). This verifies filtering and metadata, not relevance.
- Expanded the test suite to 82 passing tests. Restored asset audit remains `passed_with_warnings`, with zero integrity errors; FAISS and Parquet runtime checks remain unavailable here.

## 2026-12-05 — Legacy script reliability pass

- Refactored legacy statement-page inspection and income-statement ratio scripts so importing them no longer reads project data or writes output files; file I/O is now behind callable functions and CLI entry points.
- Corrected the legacy inspection scripts to point at the current extracted-page location.
- Restored the missing `write_candidates()` compatibility API used by `locate_statement_pages.py`.
- Added regression tests for import safety, candidate CSV writing and null/zero-denominator handling in the legacy ratio helper.
- Full suite: 85 passed.

## 2026-12-05 — API-free local evidence mode

- Added `LocalEvidenceAssembler`, a deterministic no-LLM answer mode that reports only structured evidence values and retrieved source IDs; it does not paraphrase report text or invent analyst interpretation.
- Added an answer-mode selector to the Streamlit Financial Research Assistant.
- Added `--answer-mode local|gemini` to the document-question CLI; local mode requires neither Gemini credentials nor DuckDB for document-only questions.
- Corrected the numeric token boundary in the grounding validator and document-number extractor so a label such as `FY2025` is not misread as the partial number `025`.
- End-to-end CLI smoke test passed for an Infosys FY2025 cybersecurity-risk question: DOCUMENT route, five retrieved passages, five valid citations, no numeric grounding errors.

- Persisted the local evidence smoke-test result and runtime capability report under `reports/`.


## v8 — cybersecurity evidence tiers

- Replaced the broad cybersecurity cue bonus with a tiered evidence policy.
- Direct threat/attack/breach and business-consequence passages rank ahead of
  committee/governance disclosures.
- Incidental innovation/opportunity mentions are excluded from focused results.
- Added TCS-style risk, committee, consequence and opportunity regression tests.
- Focused tests: 11 passed. Full five-company corpus validation remains pending
  because the corpus/index is only available on the user's local machine.


## v9 — Cybersecurity retrieval noise suppression
- Added content-based detection for forward-looking disclaimers and glossary-style definitions in cybersecurity retrieval.
- Boilerplate is suppressed only when substantive cybersecurity evidence is available; it remains a fallback when the corpus has no better evidence.
- No source documents, chunks, embeddings, or indexes are rebuilt.

## 2026-12-05 — Dense/Hybrid validation tooling
- Added an all-25-slice smoke audit for Dense and Hybrid retrieval.
- Added dependency preflight and concise installation guidance.
- Documented integrity checks on the restored embedding bundle.
- No embeddings, chunks, FAISS index, or BM25 index are rebuilt or modified.


## 2026-12-05 — Completion sprint audit

- Restored the 25 annual-report PDFs and generated RAG assets from the supplied assets archive.
- Verified all 25 PDF SHA-256 hashes against the source manifest.
- Verified 11,016 extracted pages, 5,376 chunks, 5,376 aligned embedding rows and metadata records, plus FAISS/BM25 index presence.
- Recorded the project owner's dense/hybrid coverage result (25/25 company-year slices per mode) and one live, validator-passing Gemini document-QA smoke test.
- Added `scripts/final_project_audit.py` for repeatable, non-destructive local release checks.
- Added audit tests; corrected a stale config test so null handling is tested independently of the configured live model.
- Updated README, project status and next steps to distinguish operational document RAG from the still-blocked structured financial track.
- Financial fact candidates remain unapproved; no financial data was auto-approved or loaded into DuckDB.

## Financial fact evidence audit (v14)
- Added `scripts/audit_financial_fact_candidates.py` to compare each of the 365 proposed financial facts with its annual-report PDF page and adjacent page indices.
- Produces an evidence CSV and summary JSON with label, current/comparative value, and unit checks.
- Evidence matches remain review candidates; the script explicitly never approves facts or loads them into the database.

## 2026-12-05 — Final safety and evaluation patch
- Added a small `evaluation.metrics` module for retrieval and human-reviewed QA metrics that were imported by the test suite but absent from the supplied source archive.
- Corrected a stale configuration test: the repository currently has `gemini-3.8-flash` explicitly configured, so the test now checks that actual value instead of expecting YAML null.
- Added an explicit `approved_for_database` flag to standardised facts. It defaults to false and is never inferred from parser output or accounting identity checks.
- Hardened DuckDB loading: only explicitly approved rows with publishable validation statuses can be loaded; an empty approved set fails before any database file is removed or created.
- Switched the evidence-audit script to `import pymupdf as fitz` to avoid the deprecated `fitz` import warning.
- Verification on the reconstructed source snapshot: `python -m pytest -q` — 63 passed; `python -m compileall -q src app scripts evaluation` — passed.

## 2026-12-05 — Document-RAG release freeze

- Fixed duplicate-aware retrieval precision calculation.
- Fixed financial database preflight validation order and safe default approval handling.
- Added missing JSON import for anomaly provenance serialisation.
- Added root `.env.example` template.
- Verified 112 tests pass in the release build environment; Python source compilation succeeds.
- Frozen release scope to Document RAG; financial analytics explicitly deferred pending approved facts and complete provenance.
