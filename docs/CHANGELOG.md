# Changelog

## 2026-12-04 - Task 04: Development environment and Git
- Created `.venv` (Python 3.12.3), installed all approved dependencies, verified imports and minimal functional checks (no files changed in the repository for this; `.venv` is ignored).
- Initialised Git on branch `main` and made the initial commit (placeholder identity, see D-027).
- Added D-027 to DECISIONS.md; updated PROJECT_STATUS.md and NEXT_STEPS.md.
- No source code or configuration changes.

## 2026-12-04 - Task 03: Configuration and project files
- Added `.gitignore`, `.env.example` (placeholder only), `requirements.txt`.
- Added `configs/settings.yaml`, `configs/companies.yaml`, `configs/model_config.yaml`.
- Removed `configs/.gitkeep` (directory no longer empty).
- Added D-023 to D-026 to DECISIONS.md; added a configuration note to architecture.md section 9.
- Updated PROJECT_STATUS.md and NEXT_STEPS.md.
- Fixed during the task: `.gitignore` initially did not cover `logs/`, which `settings.yaml` writes to.
- No Python code added.

## 2026-12-04 - Task 02: Directory structure
- Created `configs`, `data/{raw,interim,processed}`, `database`, `src/{data_collection,extraction,preprocessing,financial_analysis,benchmarking,anomaly_detection,rag,orchestration,utils}`, `notebooks`, `tests`, `evaluation`, `app`, `reports`; moved the five docs files into `docs/`.
- Added `__init__.py` to `src` and its nine subpackages; `.gitkeep` to empty directories.
- Added D-022 (directory naming) and architecture.md section 9 (as-built layout and name mapping).
- Updated PROJECT_STATUS.md and NEXT_STEPS.md.
- No code, configuration or data added.

## 2026-12-04 - Task 01: Technical architecture
- Added `docs/architecture.md` (15 component specifications, diagrams, stack, dependencies, MVP scope, risks).
- Added `docs/DECISIONS.md` (D-001 to D-021).
- Added `docs/PROJECT_STATUS.md`, `docs/NEXT_STEPS.md`.
- No code, configuration or data added.
