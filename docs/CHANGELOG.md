# Changelog

## 2026-12-04 — Task 05
- Added `src/utils/paths.py` for repository-root discovery, safe relative path resolution and directory creation.
- Added `src/utils/config.py` to load and validate the three YAML configuration files, resolve configured paths, preserve YAML nulls and provide required-value and Gemini environment-variable helpers.
- Added `src/utils/logging_setup.py` for configuration-driven console and optional file logging.
- Added `pytest.ini` and 11 tests across configuration, paths and logging.
- Validation: `python -m pytest` — 11 passed in 0.12s using Python 3.13.5 / pytest 9.0.2 in the working container. Local Windows execution remains to be confirmed.

## 2026-12-04 — Tasks 01–04
- Established project architecture, directory structure, configuration files, dependencies, Git repository and development environment.
- See earlier Git history and `docs/PROJECT_STATUS.md` for details.
