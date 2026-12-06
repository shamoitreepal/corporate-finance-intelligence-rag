Phase 3–4 implementation patch
=================================

Apply this ZIP from the repository root, preserving paths.

New files:
- src/financial_analysis/standardise_extracted_facts.py
- src/financial_analysis/build_candidate_database.py
- database/phase3_candidate_schema.sql
- tests/test_phase3_standardisation.py
- docs/PHASE3_4_IMPLEMENTATION.md
- Phase 3 generated candidate/evidence outputs under data/processed and reports.

Replaced/updated files:
- configs/line_item_map.yaml
- src/financial_analysis/prepare_standardised_facts.py
- tests/test_prepare_standardised_facts.py
- PROJECT_STATUS.md

Run Phase 3:
    python -m src.financial_analysis.standardise_extracted_facts

Run Phase 4:
    python -m src.financial_analysis.build_candidate_database

The Phase 4 builder requires the DuckDB dependency from requirements.txt.
It creates a candidate-only database. It does not publish any financial facts
because the supplied Phase 2 data has zero approved rows.
