# Phase 2: Financial Data Extraction

Source: `data/processed/text/extracted_pages.jsonl` (11,016 page records, 25 reports). No PDFs were available in this session, so every statement was read from the text layer, not from page images. Nothing here is approved: every row has `approval_status = unreviewed`.

## Result

| Measure | Value |
|---|---|
| Reports with a usable consolidated statement set | 24 of 25 |
| Candidate fact rows | 1,825 (923 primary-year, 902 comparative-year) |
| By statement | balance sheet 760, income statement 694, cash flow 371 |
| Expected core items found (primary column) | 583 of 650 (90%) |
| Printed dashes kept distinct from numbers | 26 rows (`value_kind = dash`) |
| Rows with value confidence `high` / `review` | 1,087 / 738 |

**Independent accuracy check.** Each year's primary value was compared with the same figure printed as the comparative in the following year's report:

| Cross-year status | Rows |
|---|---|
| match | 589 |
| mismatch, parse risk | 14 |
| restatement candidate (no parse flags, values differ) | 1 |
| no counterpart (FY2026 reports, or item absent next year) | 246 |
| non-numeric | 2 |

Rows with no value-risk flag agree 392 of 394 times (99.5%). Rows flagged `wrapped_label` agree 170 of 179 (95%). Rows flagged `single_value` agree 1 of 5, which is why they are routed to review.

## What the extractor does

`src/extraction/extract_statement_facts.py` (command: `python src/extraction/extract_statement_facts.py`):

1. Selects the consolidated balance sheet, income statement and cash-flow pages of each report by content signature (letters-only matching, immune to the spaced-out text in some PDFs), pairs the income statement with a balance sheet within 8 pages, and excludes standalone statements.
2. Reads current-year and prior-year columns for every recognised line item, with PDF page, printed page and the matched label.
3. Records unit and currency evidence per statement, with a `unit_status` that says whether the unit was printed on the page, inferred from a footnote amount, or inferred from a sibling statement.
4. Keeps printed values as printed. No crore conversion and no sign adjustment happens here.
5. Writes four files: `statement_facts_extracted.csv`, `statement_page_selection.csv`, `statement_extraction_coverage.csv`, `statement_crossyear_check.csv`.

## Findings that matter for Phase 3

**Units (verified from the statements themselves).** Infosys and TCS print in INR crore. Wipro and Tech Mahindra print in INR million. HCLTech prints in INR crore in every year checked, but its statement pages carry no unit line in FY2023, FY2025 and FY2026, so the unit comes from a footnote amount (`inferred_from_footnote`). For Wipro (all years but FY2022) and TCS FY2026 the rupee sign is a damaged glyph ("C", "I", "H"), so the currency marker is `marker_unverified`. The scale (million or crore) is clear; the currency is assumed INR and should be confirmed in Phase 3.

**Damaged text layers.**
- **TCS FY2025:** digit "4" is stored as the glyph U+03F0 (and other digits as neighbouring glyphs in the same block). The extractor repairs only that exact Unicode range and flags every repaired row. All 13 repaired primary values that have a counterpart agree with the FY2026 report's comparative column. The other 11 repaired rows are comparative-column values and await Phase 3 identity checks.
- **HCLTech FY2024:** all three statements use an encoded font and are unreadable (no facts extracted). FY2024 values exist as comparatives in the FY2025 report and as prior-year balances in later reports.
- **TCS FY2023 balance sheet:** most numbers are missing from the text layer (5 of 10 core items found). FY2023 values exist as comparatives in the FY2024 report.
- **HCLTech cash flow, every year:** `operating_cash_flow` and `opening_cash` values are absent from the text layer. They must not be back-solved without review.

**Layout risks.** Where a label wraps over two lines, some reports (notably Tech Mahindra and parts of TCS) print the numbers before the label text, so values can attach to the wrong row. This is concentrated in investing cash flow and capex lines, and it explains most of the 14 parse-risk mismatches. These rows are flagged `wrapped_label` and need the cash-flow identities (operating + investing + financing = net change; opening + net change = closing) in Phase 3.

**Likely restatements to confirm.** Tech Mahindra FY2025 financing cash flow reads -58,343 in its own report and -57,992 as the FY2026 comparative. Wipro FY2023 other income, total income and total expenses each differ by about 89 million between the FY2023 report and the FY2024 comparative; the flagged Wipro rows also carry unverified column order, so Phase 3 should confirm before calling them restatements.

**Absent items are not zero.** Infosys and TCS show no borrowings line in any year (`borrowings` missing in all 10 reports). That is recorded as absent, not as zero. Other gaps: Tech Mahindra `total_equity_and_liabilities` in five reports, Wipro `total_equity` in FY2025 and FY2026, Wipro FY2026 `profit_before_tax`, TCS FY2026 `operating_cash_flow`, HCLTech FY2025 `depreciation_amortisation`, Infosys FY2022 `depreciation_amortisation`.

## Status against the Phase 2 checklist

| Item | Status |
|---|---|
| Extract statements from all 25 reports | 24 done from text; HCLTech FY2024 recoverable only through comparatives |
| Balance sheet, income and cash-flow figures | Done for the core vocabulary (39 canonical items) |
| Metric, value, unit, FY column, PDF page | Done (`line_item`, `value_as_printed`, `unit_scale`, `financial_year`, `pdf_page`, `printed_page`) |
| Consolidated vs standalone | Consolidated only; standalone pages are excluded by rule, matching the schema constraint |
| Comparatives, restatements, presentation changes | Both columns extracted; cross-year check built; restatement review is Phase 3 |
| Provenance | `document_id`, `source_file`, `pdf_page`, `printed_page`, `matched_label` on every row |
| Missing vs zero vs unavailable | Dash vs number vs unparsed in `value_kind`; absent rows listed in the coverage file |

## Carried forward (not changed in Phase 2)

G1 to G5 and G8 to G10 from the Phase 1 gap analysis stand. The unit-conversion and sign work (G2, G3) moves into Phase 3, where standardisation happens, so the extractor deliberately emits printed values only. The extractor introduces canonical items the existing `CANONICAL_ITEMS` list lacks (`purchase_ppe_and_intangibles`, `total_equity_and_liabilities`, `total_liabilities`, `non_current_liabilities`, `profit_before_exceptional_items_and_tax`, billed/unbilled components); reconciling that vocabulary with `line_item_map.yaml` is part of Phase 3.
