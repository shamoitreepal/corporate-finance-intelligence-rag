# Phase 3–4 implementation notes

## Phase 3: standardisation and validation

Command:

```powershell
python -m src.financial_analysis.standardise_extracted_facts
```

Input files:
- `reports/statement_facts_extracted.csv`
- `reports/statement_crossyear_check.csv`
- `reports/statement_extraction_coverage.csv`
- `reports/source_manifest.csv`
- `configs/line_item_map.yaml`

Outputs:
- `data/processed/standardised_financial_fact_candidates.csv`
- `reports/phase3_statement_identity_checks.csv`
- `reports/phase3_restatement_candidates.csv`
- `reports/phase3_missing_fact_candidates.csv`
- `reports/phase3_standardisation_summary.json`

Rules:
- The existing `src/preprocessing/unit_conversion.py` is the only unit converter.
- Printed values and signs are preserved. A separate candidate value in INR crore is produced.
- Expense and capex magnitude items are normalised to positive values for downstream ratio conventions; the printed-sign candidate remains separately available and `sign_adjusted_candidate` records the transformation.
- Tax, profit attribution, cash-flow totals and other sign-sensitive values retain their printed signs.
- Dash and unparsed values remain distinct from numeric zero.
- Currency-marker uncertainty, inferred units, extractor flags and cross-year mismatches are sent to review.
- Statement identities are run only when required values are unique and unit/evidence conditions permit.
- Comparative facts remain separate from primary-year facts.
- No candidate is automatically approved. All 1,825 rows remain `unreviewed`, with `approved_for_database=false`.

## Phase 3 results on the supplied Phase 2 files

- Candidate rows: 1,825 (923 primary; 902 comparative)
- Low-risk candidates for targeted confirmation: 480
- Review-required candidates: 1,345
- Statement identity checks: 52 (15 pass; 37 inconclusive; none silently treated as a failure or approval)
- Cross-year parse-risk/restatement candidates: 15 (14 parse-risk and 1 restatement candidate, as identified by Phase 2)
- Missing-item candidates: 67
- Approved facts: 0

The 480 low-risk candidates are **not approved facts**. The Phase 2 report says PDFs were not available in the handoff session, so source-page image inspection and any required reviewer confirmation remain outstanding.

## Phase 4: DuckDB candidate database

Command:

```powershell
python -m src.financial_analysis.build_candidate_database
```

The builder:
- Uses the existing `database/schema.sql`.
- Adds staging tables from `database/phase3_candidate_schema.sql`.
- Seeds 5 company, 6 financial-year, 25 document and 38 line-item dimensions.
- Loads all 1,825 primary and comparative candidate rows, 52 identity checks, 67 missing-item records and 15 unresolved cross-year records.
- Keeps source URL/download date nullable; does not fabricate them.
- Marks document source verification as `pending`.
- Does not write any unreviewed row to `fact_financials`, `fact_restatements`, ratio, benchmark or anomaly tables.
- Builds to a temporary database and atomically publishes only after successful inserts.
- Refuses to overwrite an existing database unless `--replace` is explicitly supplied.

To deliberately rebuild an existing database:

```powershell
python -m src.financial_analysis.build_candidate_database --replace
```

`--replace` is destructive to the previous database only after the new database has been built successfully; close any application using the database first.

## Verification performed for this handoff

- Phase 3 was executed against the supplied 1,825-row Phase 2 extraction.
- Focused tests passed: 72 tests across the extractor, standardisation, financial modules and new Phase 3 tests.
- Python compilation passed for the new and modified modules.
- The complete schema plus staging-table insert sequence was exercised in a SQLite-compatible integrity simulation: 5 companies, 6 FYs, 25 documents, 38 line items, 1,825 candidates, 52 checks, 67 missing-item rows and 15 restatement candidates; `fact_financials` and `fact_ratios` remained empty.
- DuckDB itself was not installed in the authoring runtime, so the actual `.duckdb` file was not built or runtime-tested here. The project requirements already declare `duckdb>=2.0,<3`; run the Phase 4 command in the project's installed Windows environment to create it.

## Scope boundary

Phase 4 creates the provenance-aware **candidate staging database**, not a publishable financial database. This is intentional: the supplied Phase 2 data has zero approved facts. Once facts are reviewed and approved, a separate controlled publication step must load only those approved facts into `fact_financials`, resolve restatements, and then enable ratio/benchmark/anomaly calculations.
