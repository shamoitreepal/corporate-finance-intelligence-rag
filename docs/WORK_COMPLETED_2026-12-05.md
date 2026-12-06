# Engineering work completed — 5 December 2026

This file records changes made after inspecting the supplied source-code and generated-assets archives.

## 1. Restored-asset audit

The read-only audit was run against the supplied project files.

| Check | Result |
|---|---:|
| Annual-report PDFs in manifest | 25 |
| PDFs successfully reopened and hash-checked | 25 |
| PDF pages | 11,016 |
| Pages with extractable text | 10,997 |
| Extracted page records | 11,016 |
| Document chunks | 5,376 |
| Unique chunk IDs | 5,376 |
| Company/FY combinations | 25 |
| Embedding matrix | 5,376 × 384, float32 |
| Embedding values | finite and normalised |
| BM25 stored chunk records | 5,376 |
| Chunk/embedding metadata ordering | aligned |
| Financial fact candidates | 365 |
| Financial facts approved | 0 |

FAISS binary opening and Parquet reading were not executed in this authoring runtime because `faiss-cpu` and `duckdb` are not installed here. Their files are present. The local runtime diagnostic and validation script are included so these checks can be performed in the project's Windows virtual environment.

## 2. Retrieval code hardening

Changes:

- Dense retrieval can read `data/processed/chunks.jsonl` if DuckDB is unavailable, while continuing to prefer the configured Parquet corpus when DuckDB is installed.
- Dense retrieval uses exact NumPy inner-product search if FAISS is unavailable. The existing FAISS index is still checked and used when the library is installed.
- BM25 retrieval now has a dependency-free Okapi BM25 implementation if `rank-bm25` is unavailable.
- `hybrid_retrieve` accepts `mode="bm25"` for a document-retrieval smoke test without a local embedding model or Gemini API.
- Retrieval functions accept an explicit repository root, which improves reproducibility and testability.

The production configured retrieval mode remains `dense`; this change does not silently change the project's retrieval design decision.

## 3. New diagnostics and review outputs

- `src/diagnostics/check_runtime.py`: checks local dependencies, restored assets, Gemini key presence (never prints its value), and available capabilities.
- `src/diagnostics/search_statement_coverage_gaps.py`: scans the eight reported statement-coverage gaps and ranks candidate source pages, including a manually inspected HCLTech FY2024 page where extracted heading text is corrupted. It never approves a statement.
- `reports/statement_gap_search_results.csv`: 57 candidate-page rows from that scan.
- `src/diagnostics/enrich_financial_fact_review.py`: enriches the 365-row review queue with source-page text, label matches, candidate-token presence, unit phrases and consolidated/standalone wording.
- `reports/financial_fact_page_evidence.csv`: evidence-enriched 365-row review file. Source page text, matched labels, local line-item context, numeric tokens after the label, unit phrase candidates, reporting-basis wording, accounting-framework phrase candidates and source-page year-order evidence are recorded. The original approval and validation fields are preserved; no facts were promoted.
- `reports/financial_fact_manual_attention.csv`: the eight rows with fewer than two candidate tokens matched on their source page.
- `reports/financial_fact_review_enrichment_summary.md`: aggregate review-enrichment results.
- `scripts/rag_retrieval_smoke_test.py`: runs BM25, dense or hybrid retrieval and prints source citations.
- `scripts/ask_document_question.py`: runs document-only query routing, retrieval, Gemini answer generation and deterministic citation/number validation; supports a `--mode bm25` option. A real API call still requires the user's local Gemini key and is not claimed as tested here.
- `scripts/run_local_validation.ps1`: runs runtime diagnostics, asset audit, pytest and a BM25 smoke test in sequence.

## 4. Statement coverage findings

The original scan marked eight company-year-statement combinations as gaps. The targeted scan found candidate pages for all eight of them:

| Company | FY | Statement | Candidate PDF page |
|---|---|---|---:|
| HCLTech | FY2024 | Consolidated income statement | 288 |
| Tech Mahindra | FY2022 | Consolidated cash flow | 444 |
| Tech Mahindra | FY2023 | Consolidated cash flow | 448 |
| Wipro | FY2025 | Consolidated income statement | 272 |
| Wipro | FY2025 | Consolidated cash flow | 276 |
| Wipro | FY2026 | Consolidated balance sheet | 282 |
| Wipro | FY2026 | Consolidated income statement | 284 |
| Wipro | FY2026 | Consolidated cash flow | 290 |

These are candidate pages, not approved facts. The search output also includes false-positive candidates (for example, standalone statements and management discussion pages). HCLTech FY2024 page 288 was found by inspecting the consolidated financial-statement section directly; its extracted text has character-encoding corruption, but the page heading, unit phrase and year columns are visible in the extracted text. The values still require manual row-level verification. All eight original coverage gaps now have candidate pages in `reports/statement_gap_search_results.csv`.

## 5. Test results

The full automated test suite was run after the retrieval changes:

**63 passed.**

The test suite verifies code-level behaviour. It does not constitute a live Gemini API test, a DuckDB database-build test, a FAISS binary-open test, a full Streamlit browser test, or approval of financial facts.

## 6. Still outstanding

1. Run the included local validation script in the Windows `.venv` to verify the user's installed DuckDB, FAISS and Sentence Transformers runtimes.
2. Build `database/finance.duckdb` from document metadata and text chunks.
3. Run dense retrieval smoke tests and compare with BM25.
4. Run live Gemini question-answering with the user's local API key.
5. Complete consolidated-statement page review and printed-unit verification.
6. Validate financial facts before loading them; no candidate is currently approved.
7. Populate ratios, benchmarks and anomaly tables only after validated facts exist.
8. Test all five Streamlit pages against the populated database.

## Safety of the generated changes

No annual-report PDFs, extracted text, chunks, embeddings, FAISS index, BM25 index, original review queue, or approval flags were overwritten. New review evidence and diagnostic outputs were added as separate files.


## 7. Additional implementation — integrated database and financial-fact gates

After the initial engineering update, further code was added to close the gap between the narrative RAG database and the financial analytics database.

### Explicit financial-fact preparation

- Added `src/financial_analysis/prepare_standardised_facts.py`.
- It converts only explicitly approved rows from the manual review CSV.
- Required conditions include an approved validation status, explicit `approved_for_database=true`, consolidated basis, Ind AS, a printed value, an explicit INR printed unit, valid PDF page and matching source-manifest document identity.
- Supports explicit INR crore, million, lakh, thousand and billion units; conversion uses Decimal arithmetic.
- Foreign currency is rejected; no exchange rate is inferred.
- Comparative facts must be sourced from the next financial-year report and are retained for restatement checks.
- Duplicate company/FY/line-item/role rows are rejected.
- The script produced zero prepared facts from the supplied review queue because all 365 rows remain unapproved. This is the intended safety result.

### Integrated database build

- Updated `src/financial_analysis/build_database.py` so the full financial build first creates/validates the document database and preserves its text chunks and disclosure rows.
- The financial build now rejects unapproved statuses, unconfirmed basis/framework, missing values/units, invalid fact roles, malformed FY labels, and duplicate facts before database loading.
- Comparative facts must match the following year's source report.
- Direct PDF URLs, ISO download dates, source hashes and explicit `verified` source-register status are required before financial facts are loaded.
- Existing document-only databases can be extended with approved financial facts; existing populated financial databases cannot be silently appended to.
- `--rebuild` explicitly replaces the generated DuckDB file, after which the document corpus is restored before financial facts are added.

### Retrieval and dashboard integration

- `src/rag/load_chunks_to_database.py` now reads Parquet first and falls back to the portable JSONL corpus if DuckDB cannot read Parquet. It also validates page/source metadata before insert.
- The Financial Research Assistant UI now exposes BM25, Dense and Hybrid retrieval modes and displays retrieved source passages in a readable evidence table.

### New commands

- `scripts/build_document_database.ps1`: build the document-only database after asset audit.
- `scripts/prepare_and_build_financial_database.ps1`: prepare approved facts and then build the integrated database; stops if the approval/source gates are not met.

### Additional tests

The complete test suite now reports **74 passed**. New tests cover INR unit conversion, rejection of unapproved/foreign-currency facts, source-manifest identity, comparative-period handling, duplicate facts, JSONL chunk loading and preflight rejection of unverified facts.

### Current execution boundary

The authoring runtime does not have DuckDB, Streamlit, Sentence Transformers, FAISS, or the Gemini SDK installed, and it has no Gemini API key. Therefore the code-level tests, Python compilation, BM25 retrieval smoke test and source-asset checks were run, but a real DuckDB build, Streamlit browser run, dense retrieval run and live Gemini API call could not be executed here.

The supplied project also currently has zero approved financial facts and zero source-register entries marked verified with a direct PDF URL and download date. The document database build is the next executable database task once DuckDB is installed locally; the structured financial database correctly remains gated until the source/review conditions are met.


## 8. Additional database and orchestration hardening

- Fixed the missing `json` import used when persisting anomaly source-page provenance. Added a regression test for the exact DuckDB insert payload.
- Hardened SQL-tool derivation of free cash flow and total debt: absent components now return an explicit missing-value reason rather than raising or being treated as zero. Derived outputs retain the strongest component validation status and source-page provenance.
- Current full test suite: **77 passed**. Python compilation and AST parsing: **77 Python files, zero syntax errors**.
- Restored-asset audit: **passed_with_warnings**, with zero integrity errors; all 25 PDFs, 11,016 pages, 5,376 chunks, embedding rows and BM25 rows passed their portable checks.
- BM25 filtered retrieval smoke test: passed for HCLTech FY2024 and returned five source-linked passages.
- DuckDB, FAISS runtime, Sentence Transformers, Gemini SDK and Streamlit remain unavailable in this authoring runtime. A `pip install` attempt could not reach the package index, so no live database build, dense retrieval, Gemini call or dashboard run is claimed.
