# Financial metric definitions

**Formula version:** `1.0.0`  
**Currency convention:** monetary inputs are converted to INR crore before calculation.  
**Eligibility:** only `identity_checked`, `hand_verified` and `manual_override` facts are publishable.  
**Missing data:** return NULL with a reason; never replace missing values with zero.

## Profitability

| Metric | Formula | Notes |
|---|---|---|
| Gross margin | (Revenue − cost of sales) / Revenue × 100 | NULL if cost of sales is not separately available. |
| EBIT/operating margin proxy | EBIT / Revenue × 100 | EBIT proxy = PBT + finance costs − other income. Do not label this as the company's reported operating margin. |
| EBITDA margin | EBITDA / Revenue × 100 | EBITDA = PBT + finance costs + depreciation/amortisation − other income (D-012). |
| Adjusted EBITDA margin | (EBITDA + signed one-off adjustment) / Revenue × 100 | Only calculated when every one-off item has a reviewer-selected `add_back` or `subtract` treatment. No automatic sign inference. |
| Total expenses/revenue | Total expenses / Revenue × 100 | Descriptive expense ratio. |
| Employee cost/revenue | Employee costs / Revenue × 100 | Descriptive expense ratio. |
| Finance cost/revenue | Finance costs / Revenue × 100 | Descriptive expense ratio. |
| Depreciation/revenue | Depreciation and amortisation / Revenue × 100 | Descriptive expense ratio. |
| PBT margin | PBT / Revenue × 100 | Not an operating margin. |
| PAT margin | Profit for year / Revenue × 100 | Use consolidated profit for year as mapped in the reviewed statement. |
| CFO margin | Operating cash flow / Revenue × 100 | Cash-flow statement input. |
| FCF margin | FCF / Revenue × 100 | FCF = CFO − purchases of PPE − purchases of intangible assets (D-004). |

## Liquidity

| Metric | Formula | Notes |
|---|---|---|
| Current ratio | Current assets / Current liabilities | Closing balance ratio. |
| Quick ratio | (Current assets − inventories) / Current liabilities | No inventory is assumed for a company; missing inventory makes the ratio unavailable. |
| Cash ratio | Cash and cash equivalents / Current liabilities | Closing balance ratio. |

## Derived monetary metrics

| Metric | Formula | Notes |
|---|---|---|
| Total debt | Borrowings + lease liabilities | Headline debt definition (D-003); INR crore. |
| Net debt | Total debt − cash and cash equivalents | INR crore; negative values are possible. |
| Capital expenditure | Purchases of PPE + purchases of intangible assets | INR crore; outflow magnitudes are stored positive. |
| Free cash flow | CFO − purchases of PPE − purchases of intangible assets | INR crore; capex stored as positive outflow magnitude. |
| EBITDA | PBT + finance costs + depreciation/amortisation − other income | INR crore; D-012 definition. |
| EBIT | PBT + finance costs − other income | INR crore; project EBIT proxy. |
| Gross profit | Revenue − cost of sales | INR crore; NULL if cost of sales is not separately available. |
| Operating profit | EBIT proxy | INR crore; not necessarily the company's reported operating profit. |

## Leverage and coverage

| Metric | Formula | Notes |
|---|---|---|
| Total debt | Borrowings + lease liabilities | Headline debt definition (D-003); borrowings-only may be reported separately. |
| Debt/equity | Total debt / Total equity | Closing balances. |
| Debt/assets | Total debt / Total assets | Closing balances. |
| Net debt | Total debt − cash and cash equivalents | Negative values are possible. |
| Net debt/EBITDA | Net debt / EBITDA | NULL if EBITDA is missing or zero. |
| Interest coverage | EBIT / Finance costs | NULL if finance costs are missing or zero. |

## Efficiency

Flow-to-balance ratios use the average of opening and closing balances. Opening balances are taken from the prior financial year's closing balance; FY2022 is unavailable unless FY2021 data is explicitly supplied.

| Metric | Formula | Notes |
|---|---|---|
| Asset turnover | Revenue / Average total assets | Times. |
| Receivables turnover | Revenue / Average trade receivables | Times. |
| Receivable days | Average trade receivables / Revenue × 365 | Days. |
| Payables turnover | Operating-cost proxy / Average trade payables | Times. |
| Payable days | Average trade payables / Operating-cost proxy × 365 | Days. Operating-cost proxy = total expenses − employee costs − finance costs. This is the documented D-012 assumption; disclose it with the metric. |

## Returns and DuPont

| Metric | Formula | Notes |
|---|---|---|
| ROA | PAT / Average total assets × 100 | Average balance. |
| ROE | PAT / Average total equity × 100 | Average balance. |
| ROCE | EBIT / Average capital employed × 100 | Average capital employed = average total assets − average current liabilities. |
| DuPont ROE | PAT margin × Asset turnover × Equity multiplier × 100 | Equity multiplier = average assets / average equity. Must reconcile to ROE when all inputs are available. |

## Growth and cash conversion

| Metric | Formula | Notes |
|---|---|---|
| Revenue growth | (Current revenue − prior-year revenue) / prior-year revenue × 100 | FY2022 unavailable without FY2021. |
| CFO/PAT | Operating cash flow / PAT | Times; not a percentage. |
| FCF | CFO − PPE purchases − intangible purchases | Purchases are treated as positive outflow magnitudes in the input; if the source presents negative cash flows, standardise sign consistently and document it. |

## Formula and data caveats

1. The engine does not infer unavailable inputs.
2. Zero denominators produce NULL with `zero_denominator`.
3. Missing opening balances produce NULL for average-balance ratios.
4. One-off items and restatements must be flagged in source facts and considered in comparability warnings.
5. Adjusted EBITDA uses only source-reviewed one-off items with an explicit signed treatment. A missing treatment makes the adjusted metric NULL.
6. EBIT and operating-profit terminology varies by company. The project uses the explicit EBIT proxy above; it must not be presented as a company-reported operating profit without source evidence.
7. A ratio is a descriptive accounting measure, not a causal or investment conclusion.
