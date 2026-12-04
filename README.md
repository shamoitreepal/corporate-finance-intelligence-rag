# Corporate Finance Intelligence and Financial Performance Analysis Using RAG

## Overview

This project develops a financial intelligence system for analysing five leading Indian IT companies using annual reports, structured financial data, financial ratios and Retrieval-Augmented Generation (RAG).

The system combines quantitative financial analysis with retrieval of qualitative disclosures from company annual reports to support evidence-based financial comparisons.

## Companies Covered

- Tata Consultancy Services (TCS)
- Infosys
- Wipro
- HCLTech
- Tech Mahindra

**Analysis period:** FY2022–FY2026  
**Reporting basis:** Consolidated financial statements  
**Currency:** INR crore

## Project Objectives

1. Extract and standardise financial information from annual reports.
2. Calculate key financial ratios and performance indicators.
3. Compare profitability and financial performance across companies.
4. Build a hybrid retrieval system for annual-report disclosures.
5. Integrate structured financial data with RAG-generated answers.
6. Generate evidence-based responses with source citations.

## Methodology

### 1. Annual Report Processing

- Collected 25 annual reports across five companies.
- Extracted report text and relevant PDF pages.
- Processed documents into text chunks.
- Generated semantic embeddings using Gemini.

### 2. Hybrid Retrieval

The retrieval system combines:

- **FAISS:** Vector-based semantic retrieval.
- **BM25:** Keyword-based retrieval.
- **Hybrid retrieval:** Combines semantic and lexical search results.

### 3. Structured Financial Extraction

Extracted consolidated income statement variables:

- Revenue from operations
- Other operating income
- Other income
- Total income
- Employee costs
- Finance costs
- Depreciation
- Total expenses
- Exceptional items
- Profit before tax
