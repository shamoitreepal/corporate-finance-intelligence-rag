# Project Status

Last updated: 2026-12-04

## Project Overview

Corporate Finance Intelligence and Financial Performance Analysis Using RAG.

The project analyses five Indian IT companies using consolidated annual reports, structured financial statements, financial ratios and a Retrieval-Augmented Generation (RAG) system.

## Company Universe

- TCS
- Infosys
- Wipro
- HCLTech
- Tech Mahindra

**Financial period:** FY2022–FY2026  
**Reporting basis:** Consolidated financial statements  
**Currency:** INR crore

## Completed Components

### 1. Project Setup
- Project architecture and configuration.
- Directory structure and Git repository.
- Python development environment.
- Configuration, path and logging utilities.
- Gemini API configuration.

### 2. Annual Report Processing
- Collected 25 annual reports (five per company).
- Extracted PDF pages and report text.
- Created 28,809 text chunks.
- Generated Gemini embeddings (3,072 dimensions).
- Built FAISS vector index.
- Implemented BM25 retrieval.
- Implemented hybrid retrieval combining semantic and keyword search.

### 3. Structured Financial Extraction
- Extracted consolidated income statement data for all five companies.
- Standardised financial amounts into INR crore.
- Created a 25-record income statement dataset.
- Added targeted corrections for identified extraction errors.
- Checked key accounting relationships.

Output:
- `data/processed/income_statement_data.csv`

### 4. Financial Ratio Analysis

Calculated:
- Revenue growth
- PBT margin
- PAT margin
- Total expenses to revenue
- Employee costs to revenue
- Finance costs to revenue
- Depreciation to revenue

Output:
- `data/processed/financial_ratios.csv`

Validation:
- 25 company-year observations.
- Five companies.
- Five unavailable FY2022 revenue-growth observations, because FY2021 is outside the dataset.

### 5. Company Comparison

Five-year average results:

| Company | Revenue Growth | PBT Margin | PAT Margin |
|---|---:|---:|---:|
| HCLTech | 11.12% | 18.99% | 14.47% |
| Infosys | 10.26% | 23.27% | 16.93% |
| TCS | 8.75% | 25.61% | 19.12% |
| Tech Mahindra | 6.51% | 11.45% | 8.56% |
| Wipro | 4.21% | 18.04% | 13.92% |

### 6. RAG Integration

Integrated structured financial data with the existing annual-report RAG pipeline.

The system now supports:
- Annual-report passage retrieval.
- Financial statement and ratio retrieval.
- Company and financial-year filtering.
- Combined qualitative and quantitative answers.
- Source citations for retrieved annual-report passages.

Updated file:
- `src/rag/generate_answer.py`

Testing completed:
- Five-company average PBT margin comparison.
- TCS versus Infosys profitability comparison.
- Infosys FY2025 versus FY2026 financial comparison.

## Current Output Files

- `data/processed/extracted_pages.jsonl`
- `data/processed/chunks.jsonl`
- `data/processed/income_statement_data.csv`
- `data/processed/financial_ratios.csv`
- `reports/income_statement_extraction_review.txt`

## Remaining Work

1. Final numerical and citation quality checks.
2. Review existing architecture and project documentation.
3. Update README with installation, execution instructions, methodology and results.
4. Final project folder and Git review.

## Known Limitations

- Extracted financial figures should receive final source-level verification before publication.
- Reported operating margins and calculated PBT/PAT margins are different measures and must not be conflated.
- Citation accuracy and retrieval completeness require further evaluation.
- The current RAG tests do not establish accuracy for every possible question.
- A formal evaluation framework and application-level testing remain to be completed.

## Current Project Status

The annual-report processing pipeline, structured financial extraction, ratio analysis and initial RAG integration are complete.

The project is in its final validation and documentation stage.
