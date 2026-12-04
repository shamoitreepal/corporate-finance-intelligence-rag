# Project Status

Last updated: 2026-12-04 (after Task 04)

## Completed components
- Phase 0: architecture and decisions (Task 01).
- Directory structure (Task 02); configuration and project files (Task 03).
- Development environment and Git repository (Task 04). Still no executable project code.

## Existing files
- Root: `.gitignore`, `.env.example`, `requirements.txt`
- `configs/`: `settings.yaml`, `companies.yaml`, `model_config.yaml`
- `docs/`: `architecture.md`, `DECISIONS.md` (D-001 to D-027), `CHANGELOG.md`, `NEXT_STEPS.md`, `PROJECT_STATUS.md`
- `src/`: empty `__init__.py` in `src` and nine subpackages
- `.gitkeep` in: data/raw, data/interim, data/processed, database, notebooks, tests, evaluation, app, reports
- Git repository on branch `main` with one initial commit; `.venv/` (ignored, sandbox-only)

## Environment (actual, sandbox)
- Before: system Python 3.12.3 at /usr/bin/python3, pip 24.0, no virtual environment, no Git repository, no Git identity configured. Not modified.
- Now: `.venv` at the repo root, Python 3.12.3, git 2.43.0.
- Installed versions: pandas 3.1.2, numpy 2.5.5, PyYAML 6.0.4, duckdb 2.0.1, pymupdf 2.2, sentence-transformers 6.3.0, torch 2.15.0 (CUDA build, CUDA not available in the sandbox), faiss-cpu 1.16.0, rank-bm25 0.2.2, scikit-learn 1.9.1, google-genai 3.7.0, streamlit 1.68.0, plotly 7.2.0, pytest 9.2.0. camelot-py not installed (optional, by design).
- Installation method: because the sandbox had about 7 GB of free disk and the default dependency set includes about 3 GB of CUDA wheels, the torch stack was installed package by package with `--no-deps --no-cache-dir` at the versions from the earlier dry-run, then `pip install -r requirements.txt` completed the remaining dependencies. This is a sandbox workaround; a normal machine uses `pip install -r requirements.txt` (CPU-only torch build recommended).
- Local setup: `python3 -m venv .venv`, activate, `pip install -r requirements.txt`.

## Actual test results (Task 04)
- `pip check`: "No broken requirements found".
- Imports: all 14 modules import (pandas, numpy, yaml, duckdb, pymupdf via `fitz`, sentence_transformers, faiss, rank_bm25, sklearn, google.genai, streamlit, plotly, pytest, torch). `import fitz` printed a FutureWarning (deprecated; use `import pymupdf`).
- Minimal functional checks, 7 of 7 passed: DuckDB in-memory query; FAISS exact self-match; BM25 ranks the relevant document first; Isolation Forest flags a planted outlier; PyMuPDF writes and reads back text; pandas operation; torch CPU tensor operation.
- NOT tested: loading any embedding or reranker model (Hugging Face unreachable from the sandbox), any Gemini API call, Streamlit app startup, Camelot.
- Git: ignore rules verified with dummy files (see below). No pytest suite exists yet; no pytest run.

## Git checks (Task 04)
See "Git verification" in the Task 04 report; summary: `.env`, `data/raw/**/*.pdf`, `.venv/`, `*.duckdb` and `logs/` ignored; `.env.example`, configs, docs and `.gitkeep` files tracked; no ignored or forbidden path appears in the commit.

## Current project configuration
- Period FY2022 to FY2026; consolidated Ind AS; INR crore; debt = borrowings + lease liabilities; FCF = CFO minus capex; average balances; DuckDB at `database/finance.duckdb`.
- Provisional config values and null (undecided) values: see configs and D-025.

## Known issues
- The commit author is a placeholder identity; replace before pushing (D-027).
- The `.venv` and CUDA torch install exist only in the sandbox; reproduce locally.
- No committed lock file (D-027); versions above are floors-plus-latest as of 2026-12-04.
- Configs are not yet loaded or validated by code; `nse_symbol` and `printed_unit` unverified.
- D-001 to D-006 never explicitly confirmed. Sections 4 to 6 of architecture.md use original directory names (see section 9). Mermaid diagrams not rendered.
- Sandbox cannot reach company IR sites, NSE/BSE, Hugging Face or the Gemini API (D-021).

## Remaining work
Phases 1 to 12 per architecture.md section 6. Next: config loader, logging and smoke tests (Task 05).
