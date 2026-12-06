# Data dictionary

## Standardised fact CSV

`data/processed/standardised_financial_facts.csv` is long-form, one line item per company/FY/source fact.

| Field | Meaning |
|---|---|
| company | Project ticker (TCS, INFY, WIPRO, HCLT, TECHM) |
| financial_year | FY label, e.g. FY2025 |
| statement_type | income_statement, balance_sheet or cash_flow |
| line_item | Canonical item in `configs/line_item_map.yaml` |
| value_as_printed | Numeric value with the source sign preserved; parentheses are parsed as negative |
| unit_as_printed | Unit stated on the source statement page |
| value_crore | Value converted to INR crore; selected expense/capex items are stored as positive magnitudes and flagged by `sign_adjusted` |
| document_id | Stable ID from the filename stem and first 12 SHA-256 characters; copied from the source manifest |
| source_file | Exact local source PDF |
| pdf_page | 1-based PDF page |
| printed_page | Printed page label when visible |
| reporting_basis | Must be consolidated |
| source_url / sha256 / download_date | Stored in `dim_document` from the verified source manifest |
| accounting_framework | Must be Ind AS |
| validation_status | parsed_unverified, identity_checked, hand_verified, manual_override or failed |
| restated | Flag for an original fact only when applicable; comparative facts are stored separately using `fact_role` |
| one_off | Whether the item is identified as exceptional/one-off |
| sign_adjusted | True when a reported negative expense/capex is stored as a positive magnitude for formula consistency; `value_as_printed` preserves the reported sign |
| one_off_treatment | Reviewer decision: `add_back`, `subtract` or `none`; required for adjusted EBITDA when `one_off=true` |
| fact_role | `primary` or `comparative`; comparative facts are excluded from ratio inputs |
| original_value_as_parsed | Original parsed amount retained when a manual override replaces it |
| override_reason | Human explanation for a manual correction |
| override_reviewer | Reviewer identifier/name for the manual correction |
| missing_reason | Why a value is unavailable, if applicable |

`fact_role` is `primary` (the value originally reported in that FY's own report) or `comparative` (the same FY value shown in the next year's report). Comparative observations are excluded from ratios and stored in `fact_restatements` for restatement comparison.

## Validation statuses

- `parsed_unverified`: machine-extracted or transcribed but not reconciled/source-checked.
- `identity_checked`: relevant accounting identity checks passed.
- `hand_verified`: a reviewer checked the value against the source PDF.
- `manual_override`: a reviewed correction was applied and recorded.
- `failed`: one or more relevant checks failed; excluded from publishable calculations.

`identity_checked` is not a substitute for human review of source-page identity, basis and unit.

## Database tables

See `database/schema.sql`. The principal tables are dimensions (`dim_company`, `dim_fy`, `dim_document`, `dim_line_item`, `dim_metric`), structured facts (`fact_financials`, `fact_restatements`, `fact_ratios`, `fact_ratio_inputs`, `fact_benchmarks`, `fact_anomalies`), document facts (`text_chunks`, `fact_disclosures`) and evaluation tables.

## RAG metadata

Every chunk should retain:
- chunk_id
- company/ticker
- financial_year
- document_type
- section
- document_id
- source_file
- PDF page start/end
- printed page when available
- text

Chunk IDs are deterministic and preserve company, FY, document type, start page and sequence.


## Benchmark and anomaly outputs

- `fact_benchmarks.peer_rank` is populated only for metrics with a documented directional interpretation. `rank_direction` is `higher_is_better`, `lower_is_better` or `not_interpreted`; absolute size metrics are not ranked as performance.
- `fact_benchmarks` retains peer count, peer median, deviation, optional z-score and comparability warning.
- `fact_anomalies` retains observed value, unit, historical baseline, peer median/deviation/z-score, method, score, flag, source file/pages and explanatory text. An anomaly is an investigation signal, not evidence of misconduct.
