# PROJECT_STATUS

Project: Corporate Finance Intelligence and Document-RAG (TCS, INFY, WIPRO, HCLT, TECHM; FY2022-FY2026; 25 annual reports; consolidated, Ind AS, INR crore).
Last updated: 2026-12-06. Current phase: **Phase 2 complete. Next: Phase 3.**

## Completed
- **Phase 1 (audit).** `docs/PHASE1_GAP_ANALYSIS.md`. No source code changed.
- **Phase 2 (extraction).** `docs/PHASE2_EXTRACTION_REPORT.md`. New extractor reads all 25 reports from `data/processed/text/extracted_pages.jsonl`; 1,825 unreviewed candidate rows; 583 of 650 expected core primary items found; 589 cross-year matches against 14 parse-risk mismatches.

## Files changed in Phase 2
- Added `src/extraction/extract_statement_facts.py`
- Added `tests/test_extract_statement_facts.py` (33 tests)
- Added `reports/statement_facts_extracted.csv`, `reports/statement_page_selection.csv`, `reports/statement_extraction_coverage.csv`, `reports/statement_crossyear_check.csv`
- Added `docs/PHASE2_EXTRACTION_REPORT.md`; updated `PROJECT_STATUS.md`
- No existing module was modified.

## Tests run in Phase 2
- New: 33 passed.
- Full suite on the batch-2 layout with the new module: 127 passed, 11 failed, 1 collection error. All 12 are pre-existing: `configs/` and `.env.example` not in the zip (9), stale approval-gate tests (2, G8), `test_prepare_standardised_facts` import mismatch (1, G8). No regression from Phase 2.

## Key Phase 2 findings
- Units: INFY and TCS crore; WIPRO and TECHM million; HCLT crore (unit from footnote in FY2023/25/26). Wipro and TCS FY2026 rupee sign is a damaged glyph, so currency marker is unverified.
- Damaged text: TCS FY2025 digit glyphs (repaired, flagged, 13 of 13 checkable values agree with FY2026 comparatives); HCLT FY2024 statements unreadable (use FY2025 comparatives); TCS FY2023 balance sheet numbers mostly missing (use FY2024 comparatives); HCLT operating cash flow and opening cash missing every year.
- Wrapped-label rows (mainly Tech Mahindra and TCS cash flow) can attach values to the wrong label; they need cash-flow identities in Phase 3.
- Possible restatements to confirm: TECHM FY2025 financing cash flow; WIPRO FY2023 income lines (about 89 million).
- Infosys and TCS have no borrowings line in any year: absent, not zero.

## Assumptions in force
Consolidated/Ind AS only; FY2022 average-balance ratios stay NULL; valuation ratios out of scope without market data; legacy scripts deprecated, not deleted; extractor emits printed values only, standardisation (units, signs) happens in Phase 3.

## Open items from Phase 1 still to do
G1 two fact-prep paths, G2 unit converter duplicate, G3 sign convention, G4/G5 validation weaknesses, G6 missing-fact storage, G7 vocabulary drift (now also 7 new canonical items), G8 stale tests, G9 non-atomic rebuild, G10 schema vs plan, G11 no auto-approval, G12-G16 later phases.

## Phase 3 plan
1. One standardisation path: consume `statement_facts_extracted.csv`; `unit_conversion` as the only converter; one sign convention; vocabulary reconciled with `line_item_map.yaml`.
2. Validation: balance-sheet, profit, subtotal and cash-flow identities per company-year; cross-year agreement; unit-magnitude check for inferred units; resolve wrapped-label rows through identities.
3. Auto-approve only rows that pass every applicable check; queue the rest (expected: HCLT FY2024, TCS FY2023 balance sheet, HCLT cash-flow gaps, flagged cash-flow rows).
4. Missing-fact representation (`missing_reason`), restatement records from cross-year differences.

## Remaining dependencies for Phase 3
None blocking. PDFs for HCLT FY2024, TCS FY2023 and the HCLT cash-flow pages would let the review queue be cleared directly instead of through comparatives.

## Phase sequence
3 Validation and standardisation -> 4 DuckDB atomic rebuild -> 5 Ratios -> 6 Benchmark/anomaly -> 7 Financial RAG -> 8 Streamlit -> 9 QA -> 10 Docs/deploy.
