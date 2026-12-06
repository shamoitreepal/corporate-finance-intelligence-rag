# Financial fact review enrichment summary

Generated from the original annual-report PDFs on 5 December 2026.

| Check | Rows |
|---|---:|
| Candidate review rows enriched | 365 |
| Source PDF page text available | 365 |
| Matched label present on source page | 365 |
| Unit phrase candidate found on page | 365 |
| Consolidated wording found on page | 365 |
| Standalone wording also found on page | 8 |
| Line-item context extracted from source page | 365 |
| At least two candidate numeric tokens found on source page | 357 |
| Source page header confirms current year first | 243 |
| Source page year order unresolved by text parser | 122 |
| Rows requiring extra token/source inspection | 8 |
| Approved for database | 0 |

## Interpretation

The source PDF page text and matched line-item label were found for all 365 rows. A unit phrase candidate and consolidated wording were also detected on every candidate page. The page-level year parser independently confirms current-year-first headers for 243 rows; it could not resolve the order from extracted text for 122 rows.

This is a source-navigation and review-prioritisation aid, not financial verification. Candidate tokens can be note numbers, values from adjacent columns, or other figures. The reviewer must still verify the row label, current/comparative year columns, consolidated basis, unit, sign and exact value. The original `validation_status` and `approved_for_database` fields were preserved unchanged.

Rows with fewer than two candidate tokens matched against their source page are separately listed in `reports/financial_fact_manual_attention.csv`.
