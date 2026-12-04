# Next Steps

## Exact next task: Task 05 - Config loader, paths, logging and smoke tests

Using `configs/*.yaml`, the existing layout (D-022, D-024) and the environment from Task 04 (D-027):
- `src/utils/config.py`: load and validate the three YAML files; resolve all relative paths against the repository root; raise clear errors on missing keys; expose `null` values as None and fail loudly when a required-before-use value is read while null.
- `src/utils/paths.py`: repo-root detection and path helpers only if not folded into config.py (no duplication).
- `src/utils/logging_setup.py`: logging driven by the `logging` section of settings.yaml; create `logs/` on demand.
- Environment-variable reader for the Gemini key (name from `llm.api_key_env`), never logging the value.
- `pytest.ini` and `tests/` smoke tests: config loads, five companies, paths resolve inside the repo, null handling, logging writes to a temp file.
- Run pytest inside `.venv` and record actual results; commit.

Prerequisite: upload the current repo zip (it includes `.git`; `.venv` is not in the zip, so recreate it per D-027 if the task needs to run code).

Not in Task 05: downloading PDFs, extraction, database code, RAG code.

After Task 05: Phase 1 data availability audit (needs the user's downloaded PDFs).
