# Phase 1 data gaps and audit qualifications

**Last updated:** 2026-12-04  
**Status:** official archive indexes identified; local report-level audit remains open.

## What the supplied inventory establishes

`reports/pdf_audit.csv` contains 25 records: five companies across FY2022–FY2026. Each record is marked `exists=True`, `readable=True`, with balance-sheet, profit-and-loss and cash-flow detection flags set to `True`. The reported page counts sum to 11,016.

These are inventory assertions from the supplied CSV. They are **not independent verification** of the actual PDFs, consolidated reporting basis, Ind AS compliance, exact statement identity, printed units or narrative-section coverage.

## Official source-index review

Official investor-relations archive/index pages have been identified and recorded in `configs/sources.yaml` and `docs/source_register.md`.

- TCS: official IR page and NSE annual-report archive page located.
- Infosys: official annual-report archive lists FY2021–22 through FY2025–26.
- Wipro: official annual-report archive lists FY2021–22 through FY2025–26.
- HCLTech: official annual-report archive lists FY2021–22 through FY2025–26.
- Tech Mahindra: official annual-report material located for FY2023–24 through FY2025–26; exact FY2021–22 and FY2022–23 direct report links remain to be confirmed.

The index-page review is not a substitute for matching each local PDF to its official report URL.

## Missing local evidence

- Underlying annual-report PDFs were not present in the uploaded ZIP (`data/raw` contains only `.gitkeep`).
- Exact direct PDF URL and download date for each local report.
- SHA-256 hashes of the exact local PDFs.
- Exact report title and financial-year coverage.
- Consolidated Ind AS confirmation for each PDF and each statement.
- PDF and printed page numbers for all three statements.
- Printed currency/unit for each statement page.
- Confirmation of statement-level comparative/restatement presentation.
- Narrative-section coverage (MD&A, Board/Directors' report, risk, outlook, liquidity/capex) and BRSR/CSR exclusions.

## Company symbols

The provisional config values are TCS, INFY, WIPRO, HCLTECH and TECHM. HCLTech's project ticker is `HCLT`, while its NSE symbol is `HCLTECH`. Confirm all symbols against the current NSE security master before freezing configuration.

## Scope

The inventory forms a complete 5 × 5 company-year matrix, but the scope remains provisional until exact local PDF/source evidence is reviewed. Do not populate `printed_unit` or mark report records verified merely from inventory flags or archive-page year labels.

## Next local actions

1. Restore the 25 PDFs under `data/raw/annual_reports/{TICKER}/`.
2. Add exact source URLs and download dates to a source-register CSV.
3. Run the manifest builder to create SHA-256 and page/text inventory.
4. Run the statement candidate locator and inspect every candidate PDF page.
5. Record consolidated basis, Ind AS framework, printed unit, PDF page and printed page.
6. Review the workbook, complete the source register and freeze scope only after evidence is complete.
