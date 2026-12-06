# Architecture: Corporate Finance Intelligence with RAG

Status: approved (Task 01, 2026-12-04). Changes require an entry in `DECISIONS.md`.

Note: module and directory names in sections 4 to 6 use the original design names. The as-built names are in section 9 (see D-022). Section 9 wins where they differ.

## 1. Purpose and principles

Analyse five Indian IT services companies (TCS, Infosys, Wipro, HCLTech, Tech Mahindra) by joining
**calculated financial findings** with **cited management disclosures**.

1. **Numbers come only from DuckDB and Python.** The LLM never computes, recalls or estimates a figure.
2. **Explanations come only from retrieved annual-report text**, always cited with company, FY, section and page.
3. **Every stored number is traceable** to file, PDF page, printed unit and FY.
4. **No silent mixing** of units, standalone vs consolidated, or Ind AS vs IFRS. Constraints enforce this.
5. **Raw data is immutable.** Derived data is rebuildable from raw plus config.
6. **Simple over clever.** No orchestration frameworks. Every stage is a plain, testable Python module.

## 2. Fixed scope

| Item | Value |
|---|---|
| Companies | TCS, INFY, WIPRO, HCLT, TECHM |
| Period | FY2022 to FY2026 (FY ends 31 March; FY2026 = Apr 2025 to Mar 2026). Fallback FY2021 to FY2025 only if a company's FY2026 report is unobtainable. |
| Basis | Consolidated, Ind AS only. IFRS/USD statements are cross-check only. |
| Currency and unit | Stored as printed, normalised to INR crore in one conversion function. |
| Primary source | Official annual reports (PDF) from company investor-relations sites or NSE/BSE archives. |
| RAG corpus (v1) | MD&A, Board's/Directors' report, risk management, outlook, liquidity/capex discussion. No BRSR/CSR. |

## 3. System diagram

```mermaid
flowchart TD
    A[1 Collection<br/>manifest + hashes] --> R[(data/raw<br/>immutable PDFs)]
    R --> B[2 Statement extraction]
    B --> C[3 Cleaning + standardisation]
    C --> D[(4 DuckDB<br/>fact_financials)]
    D --> E[5 Ratio engine]
    E --> F[6 Benchmarking]
    E --> G[7 Anomaly detection]
    R --> H[8 PDF text processing]
    H --> I[9 Chunks + embeddings + FAISS]
    H --> J[10 BM25]
    I --> K[10 Hybrid retrieval - RRF]
    J --> K
    K --> L[11 Cross-encoder rerank]
    Q[13 Query router] -->|numeric| T[SQL tool templates]
    T --> D
    T --> E
    Q -->|document| K
    L --> M[12 Gemini generation]
    T --> M
    M --> V[13 Answer validator]
    V --> S[14 Streamlit]
    F --> S
    G --> S
    X[15 Evaluation] -.-> D
    X -.-> K
    X -.-> V
```

Two independent tracks share only the raw PDFs: the **structured track** (1 to 7) and the
**document track** (8 to 11). They meet at orchestration (12, 13).

## 4. Component specifications

Module paths are under `src/`. Validation items become pytest tests or evaluation runs.

### 4.1 Financial data collection
- **Purpose:** register every source document reproducibly.
- **In / Out:** `config/sources.yaml` and manually downloaded PDFs → `data/manifest/source_manifest.csv` (URL, download date, SHA-256, pages), `inventory_audit.csv`.
- **Tech:** Python, `hashlib`, PyMuPDF. Downloads are manual (official sites); the code audits, it does not scrape.
- **Module:** `acquisition/`
- **Validation:** 25 expected files present; hashes stable across runs; every file text-extractable.

### 4.2 Financial statement extraction
- **Purpose:** get raw rows of the three consolidated Ind AS statements with page and unit.
- **In / Out:** PDF → `data/interim/raw_statement_rows.parquet`; low-confidence pages → `data/interim/manual_overrides.csv`.
- **Tech:** PyMuPDF text and table finder; keyword page locator; Camelot only as a fallback on failing pages.
- **Module:** `extraction/` (`locate_pages`, `parse_tables`, `manual_overrides`)
- **Design:** semi-automated. Parsed values enter the database only if they pass identity checks; otherwise they are entered by hand with the page recorded.
- **Validation:** printed unit captured for every statement page; Ind AS consolidated confirmed per page; identity checks; hand-verified gold sample.

### 4.3 Data cleaning and standardisation
- **Purpose:** map printed labels to standard line items, convert units, tag flags.
- **In / Out:** raw rows + `config/line_item_map.yaml` + `config/units.yaml` → standard rows (`value_crore`, `value_as_printed`, `unit_as_printed`, flags).
- **Tech:** Pandas, YAML mappings (per company).
- **Module:** `cleaning/`
- **Validation:** every label maps or is logged as unmapped; conversion function tested; no row without a printed unit; one-off and restatement flags populated.

### 4.4 DuckDB database
- **Purpose:** single source of truth for numbers.
- **In / Out:** standard rows → `data/db/finance.duckdb`.
- **Tech:** DuckDB, SQL DDL in `sql/schema/`.
- **Module:** `database/`
- **Tables:** `dim_company`, `dim_fy`, `dim_document`, `dim_line_item`, `fact_financials` (long format), `fact_restatements` (original-vs-comparative audit trail), `dim_metric`, `fact_ratios`, `fact_ratio_inputs`, `fact_benchmarks`, `fact_anomalies`, `text_chunks`, `fact_disclosures`, `eval_qa_gold`, `eval_retrieval_gold`, `eval_run`, `eval_result`.
- **Constraints:** unique (company, FY, item, basis); CHECK `basis='consolidated'` and `accounting_framework='Ind AS'`; FKs; `validation_status` in `{parsed_unverified, identity_checked, hand_verified, manual_override, failed}`. Ratios use only `identity_checked`, `hand_verified`, `manual_override`.
- **Validation:** identity checks (assets = equity + liabilities; PBT minus tax = profit; cash flow reconciles to closing cash); no duplicates; FK integrity.

### 4.5 Financial ratio calculations
- **Purpose:** compute every metric with documented formulas.
- **In / Out:** `fact_financials` → `fact_ratios` + `fact_ratio_inputs` (provenance).
- **Tech:** SQL views for averages and growth, Python for ratios.
- **Module:** `features/`, `ratios/` (profitability, liquidity, leverage, efficiency, cashflow, dupont)
- **Rules:** averages of opening and closing balances; NULL with reason code on missing input or zero denominator; `formula_version` stored; formulas in `docs/metric_definitions.md`.
- **Validation:** hand-computed fixtures; DuPont reconstructs ROE; NULL-handling tests.

### 4.6 Financial benchmarking
- **Purpose:** compare companies on identical definitions.
- **In / Out:** `fact_ratios` → rank, peer median, deviation per metric and FY.
- **Tech:** SQL window functions, Pandas.
- **Module:** `benchmarking/`
- **Note:** with five peers, rank and deviation from median are primary; z-scores are secondary.
- **Validation:** rank tests on fixtures; comparability warnings where flags differ.

### 4.7 Anomaly detection
- **Purpose:** flag unusual movements as signals needing investigation.
- **In / Out:** ratios and growth series → `fact_anomalies` (observed, baseline, method, score, evidence text).
- **Tech:** robust z-score (MAD) vs own history; peer-median deviation; Isolation Forest (scikit-learn) as an experiment.
- **Module:** `anomaly/`
- **Series:** receivables, revenue, operating expenses, debt, cash flow, capex.
- **Validation:** synthetic-spike tests (synthetic data used for tests only); known one-offs and acquisitions annotated; output wording never implies misconduct. Small sample size is a documented limitation.

### 4.8 PDF processing
- **Purpose:** page-level text with section tags for the RAG corpus.
- **In / Out:** PDF → `data/processed/text/pages.parquet` (company, FY, page, printed page, section, text).
- **Tech:** PyMuPDF blocks; header/footer removal by repetition; heading heuristics for section tagging.
- **Module:** `documents/`
- **Validation:** page counts match; target sections detected for every document; removed boilerplate logged.

### 4.9 Embeddings and FAISS
- **Purpose:** dense retrieval index.
- **In / Out:** chunks → embeddings → `data/indexes/faiss.index` + row-aligned `chunks.parquet`.
- **Tech:** section-aware chunking (about 300 to 500 tokens, never crossing sections); Sentence Transformers (model set in `config/retrieval.yaml`, chosen by measured retrieval, candidates `BAAI/bge-small-en-v1.5` and `sentence-transformers/all-MiniLM-L6-v2`); FAISS flat inner product on normalised vectors.
- **Module:** `documents/chunking`, `retrieval/embed`, `retrieval/dense`
- **Chunk id:** `{TICKER}_{FY}_{doctype}_{page_start}_{n}`, deterministic.
- **Validation:** every chunk has company, FY, doc type, section, page range; index reload test; row alignment test.

### 4.10 BM25 and hybrid retrieval
- **Purpose:** keyword plus semantic recall.
- **In / Out:** query + optional company/FY filters → fused candidate list.
- **Tech:** `rank_bm25` with finance-aware tokenisation; reciprocal rank fusion with weights in config. Metadata filters applied before scoring.
- **Module:** `retrieval/bm25`, `retrieval/hybrid`
- **Validation:** filters respected; latency logged; compared with dense-only baseline.

### 4.11 Reranking
- **Purpose:** improve precision at the top.
- **In / Out:** top N candidates → top K.
- **Tech:** Sentence Transformers cross-encoder (candidate `cross-encoder/ms-marco-MiniLM-L-6-v2`).
- **Module:** `retrieval/rerank`
- **Validation:** adopted only if it beats hybrid-without-rerank on the measured gold set; latency reported.

### 4.12 Gemini API integration
- **Purpose:** write a grounded answer from supplied evidence.
- **In / Out:** evidence pack (SQL tool outputs with provenance ids + cited passages) → structured answer with three labelled sections: Calculated findings, Management disclosures, Analyst interpretation.
- **Tech:** Gemini API; model name, temperature, token caps, daily call cap in config; key from environment only; response cache keyed by evidence hash.
- **Module:** `generation/`; prompts versioned in `config/prompts/`
- **Validation:** prompt forbids new figures; calls and tokens logged; unit tests run against a stub client (the live API is exercised only locally by the user).

### 4.13 Query orchestration
- **Purpose:** route each question to the right engine, then validate the output.
- **Classes:** NUMERIC (SQL templates only), DOCUMENT (RAG only), HYBRID (both), UNSUPPORTED (abstain).
- **Tech:** rule-based router first (entities, FY, metric keywords), LLM fallback only if needed. Whitelisted tools in `orchestration/tools.py`. **No free-form text-to-SQL.** Comparative questions are decomposed into one filtered retrieval per company.
- **Validator:** every number in the answer must equal a tool output; every citation must resolve to a retrieved chunk; abstain if best rerank score is below a configured threshold, if the company or FY is out of scope, or if validation fails twice.
- **Module:** `orchestration/` (`router`, `tools`, `assemble`, `validator`)
- **Validation:** labelled routing set; numeric reconciliation tests; citation existence tests.

### 4.14 Streamlit dashboard
- **Purpose:** present results; no financial calculation in UI code.
- **Pages:** Company Overview; Financial Health; Comparative Analysis; Financial Research Assistant (retrieved passages, citations, page refs); Anomaly Investigation.
- **Tech:** Streamlit, Plotly, reading DuckDB tables and the orchestrator.
- **Module:** `dashboard/`
- **Validation:** smoke test per page; every displayed ratio traces to `fact_ratios`.

### 4.15 Evaluation
- **Purpose:** measure extraction, retrieval and answer quality honestly.
- **Sets:** extraction gold (hand-verified cells); ratio fixtures; retrieval gold (question, expected chunks); QA gold including abstention cases. Built manually with a written protocol.
- **Metrics:** Precision@K, Recall@K, MRR, retrieval latency; answer faithfulness, citation accuracy, relevance, abstention quality. Configurations compared: dense, hybrid, hybrid plus rerank.
- **Module:** `evaluation/`, results in `evaluation/results/` (dated)
- **Rule:** results are reported only from runs that happened. Gold set size and method are stated with every number.

## 5. Technology stack

| Layer | Choice | Reason |
|---|---|---|
| Language | Python 3.11+ | Ecosystem. |
| Data | Pandas, NumPy | Cleaning, ratios. |
| Database | DuckDB | Embedded, single file, strong SQL and Parquet, reproducible without a server. PostgreSQL is a documented migration path only. |
| PDF | PyMuPDF; Camelot as fallback | Fast text with coordinates and pages; Camelot struggles on whitespace-aligned tables. |
| Embeddings / rerank | Sentence Transformers | Local and free. |
| Vector / keyword | FAISS (CPU), rank_bm25 | Corpus is small; flat index is exact and simple. |
| LLM | Gemini API | Specified; cost capped and cached. |
| ML | scikit-learn | Isolation Forest only. |
| UI | Streamlit, Plotly | Specified. |
| Quality | Pytest, Git, logging stdlib | Standard. |
| Config | YAML | Paths, thresholds, models, prompts. |
| Excluded | LangChain, LlamaIndex, hosted vector DB, Airflow | Abstraction without benefit at this scale; harder to explain and test. |

## 6. Module dependencies and build order

```mermaid
flowchart LR
    common --> acquisition --> extraction --> cleaning --> database
    database --> features --> ratios --> benchmarking
    ratios --> anomaly
    acquisition --> documents --> retrieval
    database --> orchestration
    retrieval --> orchestration
    generation --> orchestration
    benchmarking --> dashboard
    anomaly --> dashboard
    orchestration --> dashboard
    database --> evaluation
    retrieval --> evaluation
    orchestration --> evaluation
```

- `common/` (config loader, paths, logging, schemas) is a dependency of everything and is built first.
- After `acquisition`, the structured track and the document track are independent.
- Dashboard pages 1 to 3 and 5 need only the structured track; page 4 needs orchestration.

Roadmap phases (gated; each passes its tests before the next starts): 0 Architecture, 1 Universe and audit, 2 Collection, 3 Extraction and cleaning, 4 Database, 5 Analytics, 6 Anomaly and benchmarking, 7 RAG processing, 8 Retrieval and rerank, 9 LLM and orchestration, 10 Evaluation, 11 Dashboard, 12 Docs and release.

## 7. MVP scope

**In MVP**
- 5 companies, FY2022 to FY2026, consolidated Ind AS.
- Income statement, balance sheet and cash flow line items needed for all ratios in section 4.5, hand-verified or identity-checked.
- Full ratio set, DuPont, benchmarking, statistical anomaly flags (Isolation Forest as experiment).
- MD&A, Board's report, risk and outlook text indexed; dense, hybrid and hybrid plus rerank compared on a manual gold set.
- Router, grounded generation, numeric and citation validators, abstention.
- Streamlit with the five pages.
- Tests, documentation, reproducible build from a fresh clone plus the user's downloaded PDFs.

**After MVP**
- Table-aware retrieval of MD&A tables, more companies or sectors, quarterly data, IFRS reconciliation, automated multi-section research reports, LLM-assisted (human-reviewed) gold set expansion, deployment.

## 8. Principal risks

| Risk | Mitigation |
|---|---|
| Table extraction errors (highest) | Semi-automated extraction, identity checks, manual overrides, gold sample |
| Cross-company comparability | Per-company label maps, flags for one-offs and acquisitions, decision records |
| Restated comparatives | Store original and comparative values, flag differences |
| Wrong company or year retrieved | Mandatory filters, per-company decomposition, citation check |
| LLM invents numbers | Numbers via tools only; validator blocks unmatched figures |
| Small anomaly sample | Statistical thresholds first, limitation stated |
| Weak evaluation | Manual gold set, baselines, uncertainty reported |
| API cost and limits | Cache, caps, retrieval before generation, verify current limits at Phase 9 |
| PDF redistribution | PDFs and keys never committed; commit manifests and URLs |

## 9. Repository layout (as built, Task 02)

```
.
├── configs/            # YAML configuration (was config/)
├── data/
│   ├── raw/            # immutable source PDFs (git-ignored contents)
│   ├── interim/        # raw extracted rows, manual override sheets
│   └── processed/      # clean statements, ratios, chunks, indexes
├── database/           # DuckDB file and SQL (schema, queries) when created
├── src/
│   ├── data_collection/    # manifest, hashing, inventory audit
│   ├── extraction/         # statement page location and table parsing
│   ├── preprocessing/      # label mapping, unit conversion, flags
│   ├── financial_analysis/ # features and ratio modules
│   ├── benchmarking/
│   ├── anomaly_detection/
│   ├── rag/                # PDF text, chunking, embeddings, FAISS, BM25, hybrid, rerank, generation
│   ├── orchestration/      # router, tools, assembler, validator
│   └── utils/              # config loader, paths, logging
├── notebooks/          # exploration only
├── tests/
├── evaluation/         # gold sets, runners, dated results
├── app/                # Streamlit dashboard
├── reports/
└── docs/
```

Mapping from the original design names:

| Original | As built |
|---|---|
| `config/` | `configs/` |
| `data/db/`, `sql/` | `database/` |
| `src/acquisition/` | `src/data_collection/` |
| `src/cleaning/` | `src/preprocessing/` |
| `src/features/`, `src/ratios/` | `src/financial_analysis/` |
| `src/anomaly/` | `src/anomaly_detection/` |
| `src/documents/`, `src/retrieval/`, `src/generation/` | `src/rag/` |
| `src/common/` | `src/utils/` |
| `src/evaluation/` | `evaluation/` (top level) |
| `dashboard/` | `app/` |

Configuration files as built (D-024): `configs/settings.yaml`, `configs/companies.yaml`, `configs/model_config.yaml`. `sources.yaml` and `line_item_map.yaml` are added in Phases 1 to 3.

Notes:
- `src/database/` does not exist as a package. Database loading code, when written, goes in `src/preprocessing/` (loading) or `src/utils/` (connection helpers); SQL files go under `database/`.
- Only the `src/` packages have `__init__.py`. `app/`, `evaluation/`, `tests/` and `notebooks/` are not packages yet.
- Empty directories carry a `.gitkeep` so Git preserves them. Delete a `.gitkeep` once the directory holds real files.
