# Technical Decisions

Format: ID, status, decision, rationale, alternatives rejected. Append new decisions; do not rewrite history. Supersede by adding a new entry.

Note on approval: the six scope decisions D-001 to D-006 were proposed in the Phase 0 blueprint. Task 01 instructed that the architecture be saved as "approved", so they are recorded as accepted as proposed. If any was not intended, supersede it here before Phase 1.

## D-001 Reporting period
- Status: accepted (2026-12-04)
- FY2022 to FY2026, five consecutive fiscal years ending 31 March. FY2026 = 1 Apr 2025 to 31 Mar 2026. Fallback to FY2021 to FY2025 only if a company's FY2026 annual report cannot be obtained.
- Rationale: FY2026 is the latest complete year (as of 2026-12-04). FY2022 report also supplies March 2021 closing balances for average-balance ratios.
- Rejected: FY2021 to FY2025 as default (older; FY2021 is a pandemic-distorted base).

## D-002 Statement basis
- Status: accepted
- Consolidated, Ind AS, from annual reports. IFRS/USD statements are not loaded into the main tables.
- Rationale: avoids mixing currency and accounting frameworks. Enforced by CHECK constraints.

## D-003 Debt definition
- Status: accepted
- Headline debt = borrowings + lease liabilities. Borrowings-only is reported alongside.
- Rationale: borrowings are near zero for several of these firms, so a borrowings-only ratio is uninformative; lease liabilities are the main fixed obligation.

## D-004 Free cash flow
- Status: accepted
- FCF = net cash from operating activities minus purchase of PPE and intangibles, calculated by the project. Lease principal repayments shown as a separate line. Company-published FCF figures are not substituted.
- Rationale: company definitions differ, so using them would break comparability.

## D-005 Database
- Status: accepted
- DuckDB, single file at `data/db/finance.duckdb`.
- Rationale: embedded, no server, strong SQL and Parquet support, reproducible from a clone.
- Rejected: PostgreSQL (setup and hosting cost without benefit at this size). Kept as a documented migration path.

## D-006 v1 RAG corpus
- Status: accepted
- MD&A, Board's/Directors' report, risk management, outlook, liquidity and capex discussion. BRSR and CSR sections excluded.
- Rationale: they add noise to financial retrieval. Revisit after the first retrieval evaluation.

## D-007 Extraction approach
- Status: accepted
- Semi-automated: keyword page locator and PyMuPDF table parsing; Camelot as fallback; failing or identity-check-failing pages go to a manual override sheet with page recorded.
- Rationale: PDF table extraction accuracy is not assumed. Cell count is a few thousand, which makes hand verification of the core dataset realistic.

## D-008 Fact table shape
- Status: accepted
- Long-format `fact_financials` (one row per company, FY, line item, basis) with provenance columns; wide statements are views.
- Rationale: provenance per number; mapping changes are data fixes, not schema changes.

## D-009 Validation tiers
- Status: accepted
- `validation_status` in {parsed_unverified, identity_checked, hand_verified, manual_override, failed}. Ratios read only identity_checked, hand_verified, manual_override.

## D-010 Units and FY convention
- Status: accepted
- Printed value and printed unit always stored; `value_crore` derived by one conversion function (1 crore = 10 million). FY label is the ending year (FY2026 = year ending March 2026).
- Note: printed units per company are to be confirmed from the PDFs in the Phase 1 audit, not assumed.

## D-011 Restatement policy
- Status: accepted
- Primary values are as originally reported in each year's own annual report. Prior-year comparatives from the next report are also loaded; differences set `restated_flag`.

## D-012 Metric conventions
- Status: accepted
- Ratios dividing a flow by a balance use average of opening and closing balances; closing-balance variants are a sensitivity check. EBITDA = PBT + finance costs + D&A minus other income; adjusted variant excludes `one_off_flag` items. Missing inputs or zero denominators give NULL with a reason code, never zero.
- Inventory turnover is NA for these companies. Cash conversion cycle is labelled limited-meaning (no inventory).
- Payable days denominator (operating costs excluding employee costs) is a documented assumption.

## D-013 Anomaly detection methods
- Status: accepted
- Primary: robust z-score (MAD) against own history and deviation from peer median. Isolation Forest is an experiment, with the small-sample limitation stated. Output is worded as a signal requiring investigation.

## D-014 Query orchestration
- Status: accepted
- Rule-based router first; four classes (NUMERIC, DOCUMENT, HYBRID, UNSUPPORTED). Numbers only through whitelisted parameterised SQL templates. No free-form text-to-SQL. Comparative questions decompose into one filtered retrieval per company.
- Rationale: safety, testability, cost.

## D-015 Answer validation and abstention
- Status: accepted
- Post-generation validator: every number must match a tool output; every citation must resolve to a retrieved chunk. Abstain on low rerank score (threshold tuned on the gold set), out-of-scope company or FY, or two validation failures.

## D-016 Retrieval design
- Status: accepted
- Section-aware chunking (about 300 to 500 tokens, no crossing section boundaries); FAISS flat inner product; rank_bm25; reciprocal rank fusion; optional cross-encoder rerank.
- Production retrieval remains dense by default. Hybrid fusion and reranking are evaluation candidates and may be enabled only if they beat the dense baseline on a manually judged gold set.
- Embedding model and chunk size are config values chosen by evaluation. No model is chosen by reputation alone.

## D-017 Chunk identifiers
- Status: accepted
- `{TICKER}_{FY}_{doctype}_{page_start}_{n}`, deterministic so rebuilds reproduce ids.

## D-018 No orchestration frameworks
- Status: accepted
- No LangChain, LlamaIndex, hosted vector database or workflow scheduler.
- Rationale: unnecessary at this scale; plain modules are easier to test and explain.

## D-019 LLM usage controls
- Status: accepted
- Gemini model name, temperature, token and daily call caps live in config; key from environment variable only; responses cached by evidence hash. The current config names `gemini-3.8-flash`; live availability and account access remain a local Phase 9 check.

## D-020 Data handling
- Status: accepted
- PDFs, database, indexes and keys are git-ignored. Manifests and URLs are committed. Raw data is read-only.

## D-021 Execution environment limits
- Status: accepted
- The assistant's sandbox cannot reach company IR sites, NSE/BSE, Hugging Face or the Gemini API. PDFs are downloaded by the user and uploaded. Embedding, reranking and Gemini code is stub-tested in the sandbox and must be run for real by the user locally; results are reported as such.

## D-022 Directory naming and layout
- Status: accepted (2026-12-04, Task 02)
- The repository uses the directory names given in the Task 02 instruction, which differ from the original design names. Full mapping in `architecture.md` section 9. Notable consequences: `configs/` (plural); SQL and the DuckDB file live under top-level `database/`, not `data/db/` and `sql/`; RAG document processing, retrieval and generation all live under `src/rag/`; evaluation code and gold sets live in top-level `evaluation/`; the dashboard is `app/`.
- `.gitkeep` was also added to the empty non-data directories (`configs`, `database`, `notebooks`, `tests`, `evaluation`, `app`, `reports`), beyond the data directories asked for, because Git does not track empty directories.
- `__init__.py` exists only in `src/` and its nine subpackages. `tests/` is not a package (pytest does not need it); `app/` and `evaluation/` become packages only if code needs to import from them.
- Raw PDFs, the DuckDB file, indexes and `.env` still need a `.gitignore`; it is not created in this task.

## D-023 Dependencies
- Status: accepted (2026-12-04, Task 03)
- `requirements.txt` holds only the approved stack: pandas, numpy, duckdb, pymupdf, sentence-transformers, faiss-cpu, rank-bm25, scikit-learn, google-genai, streamlit, plotly, pytest, plus pyyaml (needed to read the YAML configs; not separately listed in the architecture stack table). camelot-py is present but commented out (optional fallback, D-007; needs system dependencies).
- Versions are floors at the PyPI versions current on 2026-12-04 with major-version upper bounds. Exact versions are to be frozen into `requirements.lock` after the first real install. Nothing was installed in Task 03; only a `pip install --dry-run` resolution was run.
- Gemini SDK: `google-genai` chosen over `google-generativeai`. On PyPI the former is at 3.7.0 and the latter at 0.8.6; I did not verify the legacy package's support status, so confirm the SDK and its API at Phase 9 (D-019).
- No `python-dotenv`: not in the approved stack. `.env` loading, if wanted, will be a small loader in `src/utils` or the key is exported in the shell.
- Note: the dry run resolved CUDA-enabled PyTorch wheels (large `nvidia-*` packages) as a dependency of sentence-transformers. On a CPU-only machine, install the CPU build of torch first to avoid a multi-gigabyte download.

## D-024 Configuration layout
- Status: accepted
- Three config files exist: `configs/settings.yaml` (paths, reporting period, definitions, validation tiers, anomaly, evaluation, logging), `configs/companies.yaml` (the five companies), `configs/model_config.yaml` (embeddings, chunking, indexes, retrieval, rerank, abstention, LLM).
- The files named in the original design (`sources.yaml`, `units.yaml`, `retrieval.yaml`, `anomaly_thresholds.yaml`) are not created: retrieval sits in `model_config.yaml`, anomaly and unit settings in `settings.yaml`. `sources.yaml` (URLs) is created in Phase 1/2 and `line_item_map.yaml` in Phase 3, when there is verified content for them.
- All paths are relative to the repository root; the loader resolves them. No absolute paths.
- `companies.yaml` leaves `printed_unit` and per-year report status null; they are filled from the PDFs in the Phase 1 audit. `nse_symbol` values were written from general knowledge, not checked against NSE in this task (TCS is consistent with the TCS press release seen earlier); confirm in Phase 1.

## D-025 Convention for undecided values
- Status: accepted
- In config files, `null` means undecided and must be set before use (for example the Gemini model name, call cap and abstention threshold). The comment `PROVISIONAL` marks a working default to be replaced by evaluation or audit results (embedding and reranker model names, chunk overlap, retrieval top-N, RRF constant, anomaly z threshold, evaluation K values). Provisional values are starting points, not findings.

## D-026 Git ignore policy
- Status: accepted
- Contents of `data/raw`, `data/interim`, `data/processed`, DuckDB files, FAISS/index files, `.env`, `logs/` and Python/tool caches are ignored; `.gitkeep` files, `.env.example` and all configs are tracked. `configs/.gitkeep` was removed because the directory now has files.

## D-027 Development environment and Git (Task 04)
- Status: accepted (2026-12-04)
- Virtual environment: `.venv/` at the repository root (git-ignored), created with `python3 -m venv` from the system Python 3.12.3. The system Python was not modified. A venv is machine-specific; recreate it locally with `python3 -m venv .venv`, activate it, and run `pip install -r requirements.txt`.
- Python version in use: 3.12.3. No `requires-python` is declared yet; add it to the project metadata when a `pyproject.toml` exists.
- Exact versions are recorded in PROJECT_STATUS.md, not in a committed `requirements.lock`: the sandbox install resolved CUDA PyTorch wheels, which a lock file would force onto CPU-only machines. Generate a lock locally after installing a CPU torch build.
- Code must use `import pymupdf`, not `import fitz`: with pymupdf 2.2 the `fitz` name emits a FutureWarning saying it is deprecated.
- Git: repository initialised on branch `main`. The sandbox had no Git identity, so the initial commit uses a repo-local placeholder identity (`corp-fin-rag setup <setup@localhost.invalid>`). Replace it with your own (`git config user.name`, `git config user.email`, then `git commit --amend --reset-author --no-edit`) before pushing anywhere.
- Raw annual reports, `.env`, `.venv/`, the DuckDB file and logs are ignored (D-026) and were verified as ignored with dummy files.



## D-028 Restatement comparison storage
- Status: accepted (2026-12-04 implementation clarification)
- Original values from each year's own annual report remain the primary rows in `fact_financials`. Next-year comparative values are stored separately in `fact_restatements`, keyed to the original company/FY/line item and linked to both source documents/pages.
- Rationale: preserve the D-008 unique primary fact key while implementing D-011's requirement to retain comparative values and flag differences. Comparative rows are excluded from ratio calculations.
- Rejected: overwrite the original value with a next-year comparative, or store duplicate primary facts that violate the unique company/FY/line-item key.

## D-029 Benchmark result storage
- Status: accepted (2026-12-04 implementation clarification)
- Store peer ranks, medians, deviations, peer count, optional peer z-score and comparability warning in `fact_benchmarks`.
- Rationale: benchmark statistics are derived outputs and should not overwrite source ratios in `fact_ratios`.

## D-030 Reranker activation gate
- Status: accepted (2026-12-04 implementation clarification)
- Cross-encoder reranking remains disabled in runtime configuration until a manually reviewed retrieval gold set shows improvement over hybrid retrieval without reranking.
- Rationale: applies D-016's measured-adoption rule; no retrieval benchmark result is present in the supplied archive.
