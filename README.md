# Corporate Finance Intelligence & RAG

**Financial Performance Analysis and Evidence-Grounded Question Answering for Five Indian IT Companies (FY2022–FY2026)**

An end-to-end financial analytics and Retrieval-Augmented Generation (RAG) project that combines structured financial statement analysis, annual report intelligence, hybrid information retrieval and an interactive Streamlit dashboard.

## 1. Project Overview

The project analyses five major Indian IT companies over FY2022–FY2026:

- Tata Consultancy Services (TCS)
- Infosys
- Wipro
- HCLTech
- Tech Mahindra

The objective is to build a financial intelligence system that enables users to:

- Compare financial performance across companies.
- Analyse revenue growth and profitability trends.
- Calculate and interpret key financial ratios.
- Retrieve relevant information from annual reports.
- Ask natural-language questions about financial performance.
- Generate evidence-grounded answers using structured financial data and annual-report disclosures.

**Coverage:** FY2022–FY2026  
**Reporting basis:** Consolidated financial statements  
**Currency:** INR crore  
**Annual reports processed:** 25 (five per company)  
**Text chunks generated:** 28,809  
**Embedding dimensions:** 3,072

## 2. Project Architecture

The project consists of five major components.

### A. Annual Report Extraction

Annual reports are processed to extract relevant textual information.

Key operations:
- PDF text extraction.
- Company and financial-year identification.
- Page-level metadata preservation.
- Text preprocessing and chunking.
- Preparation of documents for embedding and retrieval.

### B. Structured Financial Data Extraction

Financial statement information is extracted into structured datasets.

The extracted variables include:

- Revenue from operations
- Other operating income
- Other income
- Total income
- Employee costs
- Finance costs
- Depreciation
- Total expenses
- Exceptional items
- Profit before tax (PBT)
- Tax expense
- Profit for the year (PAT)

The resulting structured datasets support consistent financial comparisons across companies and years.

### C. Financial Ratio Analysis

Financial ratios are calculated using the extracted financial statement data.

Key metrics include:

- Revenue growth
- PBT margin
- PAT margin
- Total expenses to revenue
- Employee costs to revenue
- Finance costs to revenue
- Depreciation to revenue

**Ratio definitions:**

- PBT Margin = Profit Before Tax / Revenue
- PAT Margin = Profit for the Year / Revenue

PBT margin and PAT margin are calculated profitability measures and should not be confused with reported operating margins.

FY2022 revenue growth is unavailable because FY2021 falls outside the dataset.

### D. Hybrid Retrieval-Augmented Generation

The RAG pipeline combines semantic and keyword-based retrieval.

**1. Semantic retrieval — FAISS**

- Uses Gemini-generated embeddings.
- Captures semantic similarity between user questions and annual-report passages.
- Retrieves contextually relevant information.

**2. Keyword retrieval — BM25**

- Identifies relevant passages using lexical matching.
- Helps retrieve documents containing specific financial terminology and keywords.

**3. Hybrid retrieval — Reciprocal Rank Fusion (RRF)**

The results from FAISS and BM25 are combined using Reciprocal Rank Fusion to improve retrieval relevance.

**4. Answer generation — Google Gemini**

Retrieved evidence and structured financial information are supplied to Gemini to generate natural-language answers.

The system supports:
- Financial comparisons.
- Profitability analysis.
- Annual-report-based qualitative explanations.
- Evidence-linked answers.
- Structured-data-only question answering.

For questions explicitly requesting structured financial data only, the system bypasses annual-report retrieval and uses the structured CSV datasets.

### E. Interactive Streamlit Dashboard

The dashboard provides an interactive interface for financial analysis and RAG-based question answering.

Features include:

- Company selection.
- Financial-year filters.
- Financial performance indicators.
- Cross-company profitability comparisons.
- Financial trend visualisations.
- Structured financial data tables.
- Natural-language financial question answering.

## 3. Selected Financial Results

Five-year simple average financial ratios:

| Company | Average Revenue Growth | Average PBT Margin | Average PAT Margin |
|---|---:|---:|---:|
| HCLTech | 11.12% | 18.99% | 14.47% |
| Infosys | 10.26% | 23.27% | 16.93% |
| TCS | 8.75% | 25.61% | 19.12% |
| Tech Mahindra | 6.51% | 11.45% | 8.56% |
| Wipro | 4.21% | 18.04% | 13.92% |

**Key observations:**

- HCLTech recorded the highest average revenue growth.
- TCS recorded the highest average PBT margin.
- TCS also recorded the highest average PAT margin.
- Tech Mahindra recorded the lowest average profitability margins among the five companies.

These are descriptive findings based on the project's structured financial dataset, not causal conclusions.

## 4. Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| Data processing | Pandas, NumPy |
| PDF extraction | PyMuPDF |
| Embeddings | Google Gemini |
| LLM | Google Gemini |
| Vector database | FAISS |
| Keyword retrieval | BM25 |
| Hybrid ranking | Reciprocal Rank Fusion |
| Dashboard | Streamlit |
| Configuration | YAML, python-dotenv |
| Testing | pytest |

## 5. Repository Structure

```text
corporate-finance-intelligence-rag/
│
├── app/
│   └── app.py
│
├── configs/
│
├── data/
│   ├── raw/
│   ├── interim/
│   └── processed/
│
├── database/
│
├── docs/
│   ├── architecture.md
│   ├── PROJECT_STATUS.md
│   ├── DECISIONS.md
│   └── CHANGELOG.md
│
├── evaluation/
│
├── notebooks/
│
├── reports/
│
├── src/
│   ├── extraction/
│   ├── preprocessing/
│   ├── rag/
│   └── utils/
│
├── tests/
│
├── .env.example
├── .gitignore
├── requirements.txt
├── pytest.ini
└── README.md
```

## 6. Installation and Setup

### Step 1: Clone the repository

```bash
git clone https://github.com/shamoitreepal/corporate-finance-intelligence-rag.git

cd corporate-finance-intelligence-rag
```

### Step 2: Create a virtual environment

Windows PowerShell:

```powershell
python -m venv .venv

.venv\Scripts\Activate.ps1
```

### Step 3: Install dependencies

```bash
python -m pip install --upgrade pip

pip install -r requirements.txt

pip install python-dotenv
```

### Step 4: Configure the Gemini API

Create a `.env` file in the project root.

Add:

```env
GEMINI_API_KEY=your_gemini_api_key
```

Never upload your `.env` file or expose API credentials.

### Step 5: Prepare the data

The repository contains the source code and documentation. Raw annual reports, processed datasets, embedding files and generated FAISS indexes are not included.

The following processed files are required for the complete application:

```text
data/processed/
│
├── extracted_pages.jsonl
├── chunks.jsonl
├── income_statement_data.csv
├── financial_ratios.csv
├── chunk_embeddings.npy
├── embedding_index.jsonl
└── faiss_index.bin
```

These files must be supplied or regenerated using the extraction, preprocessing, embedding and indexing scripts.

### Step 6: Run the Streamlit dashboard

```bash
python -m streamlit run app/app.py
```

Open the local URL displayed in the terminal.

## 7. Key Source Files

| File | Function |
|---|---|
| `src/extraction/extract_reports.py` | Annual report text extraction |
| `src/extraction/extract_income_statement_pages.py` | Structured income statement extraction |
| `src/preprocessing/chunk_text.py` | Text chunking |
| `src/preprocessing/calculate_financial_ratios.py` | Financial ratio calculation |
| `src/rag/create_embeddings.py` | Embedding generation |
| `src/rag/build_faiss_index.py` | FAISS index construction |
| `src/rag/retrieve.py` | Semantic retrieval |
| `src/rag/bm25_retrieval.py` | Keyword retrieval |
| `src/rag/hybrid_retrieval.py` | Hybrid retrieval |
| `src/rag/generate_answer.py` | Evidence preparation and answer generation |
| `app/app.py` | Streamlit dashboard |

## 8. Validation and Limitations

The project incorporates financial data checks, extraction reviews and targeted RAG question-answering tests.

Important limitations:

1. **PDF extraction:** Complex financial statement layouts can create extraction errors. Extracted figures require verification against original annual reports.
2. **Company coverage:** The analysis is restricted to five Indian IT companies.
3. **Time period:** The financial analysis covers FY2022–FY2026.
4. **Missing historical data:** FY2022 revenue growth cannot be calculated because FY2021 data is outside the dataset.
5. **Financial metric definitions:** Calculated PBT and PAT