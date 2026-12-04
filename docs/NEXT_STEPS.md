# Next Steps

## Exact next task: Phase 1 — Company and annual-report data availability audit

Task 05 (configuration loader, paths, logging and smoke tests) is complete.

Before downloading or extracting financial statements:
1. Verify official investor-relations sources for TCS, Infosys, Wipro, HCLTech and Tech Mahindra.
2. Verify availability of the provisional FY2022–FY2026 consolidated annual reports.
3. Confirm exact financial year labels and report publication links.
4. Confirm that each report contains consolidated income statement, balance sheet, cash flow statement and relevant narrative sections.
5. Record reporting units, currency, presentation changes and any unavailable years.
6. Verify NSE symbols and printed units from authoritative sources/reports; do not rely on the current provisional YAML values.
7. Produce a source register and company-year availability matrix.

Expected outputs:
- `reports/company_availability_audit.xlsx`
- `docs/source_register.md`
- `docs/data_gaps.md`

Do not begin PDF extraction until the availability audit is reviewed and the company-year scope is frozen.

## Task 05 verification on the user's Windows machine

The code and 11 tests passed in the working container. After applying the updated project archive locally, activate the project's `.venv` and run:

```powershell
python -m pytest
```

Expected result: 11 passed. Record any environment-specific failures before proceeding.
