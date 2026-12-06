# Annual-report source register — Phase 1

**Last reviewed:** 2026-12-04  
**Scope:** TCS, Infosys, Wipro, HCLTech and Tech Mahindra; FY2022–FY2026.  
**Status:** official archive-index pages identified; local PDF verification remains open.

## Official source indexes

| Project ticker | Company | NSE symbol (provisional until exchange master check) | Official archive/index | Years visible in source review |
|---|---|---|---|---|
| TCS | Tata Consultancy Services Limited | TCS | [TCS Investor Relations](https://www.tcs.com/investor-relations); [NSE annual reports](https://www.nseindia.com/get-quote/equity/TCS/Tata-Consultancy-Services-Ltd) | FY2022–FY2026 |
| INFY | Infosys Limited | INFY | [Infosys Annual Reports](https://www.infosys.com/investors/reports-filings/annual-report/annual-reports.html) | FY2022–FY2026 |
| WIPRO | Wipro Limited | WIPRO | [Wipro Annual Reports](https://www.wipro.com/investors/annual-reports/) | FY2022–FY2026 |
| HCLT | HCL Technologies Limited | HCLTECH | [HCLTech Annual Reports](https://www.hcltech.com/investor-relations/annual-report); [NSE annual reports](https://www.nseindia.com/companies-listing/corporate-filings-annual-reports?symbol=HCLTECH) | FY2022–FY2026 |
| TECHM | Tech Mahindra Limited | TECHM | [Tech Mahindra Annual Reports & Filings](https://www.techmahindra.com/investors/annual-reports-filings/) | FY2024–FY2026 located in this review; FY2022–FY2023 exact report links still require verification |

The source review establishes the existence of official archive pages and the year labels visible in those indexes. It does **not** establish that every locally inventoried PDF is the exact official report, or that every PDF's consolidated Ind AS statements and printed units have been checked.

## Local file-level provenance

The supplied `reports/pdf_audit.csv` has 25 company-year inventory records. It reports that each PDF exists and is readable, with statement-detection flags. The actual PDFs were not included in the supplied ZIP. Consequently, the following fields remain blank until the PDFs are restored:

- Exact direct PDF URL and source page used for download.
- Download date.
- SHA-256 of the exact local PDF.
- Exact report title and coverage.
- Consolidated Ind AS confirmation.
- PDF and printed page numbers for each of the three statements.
- Printed currency/unit for each statement.
- Narrative section coverage and excluded BRSR/CSR pages.

`configs/sources.yaml` records the official archive/index pages and visible archive-year status. `reports/source_register.csv` contains one row per inventory filename, links each record to the relevant archive index, and leaves `official_url` and `download_date` blank until the exact PDF download evidence is supplied. It deliberately does not fabricate direct PDF links.

## Required local audit procedure

1. Restore original PDFs under `data/raw/annual_reports/{TICKER}/`.
2. Add the exact report URL and download date to a source-register CSV keyed by relative path or filename.
3. Run `build_manifest()` with `source_register='reports/source_register.csv'` and the restored PDF directory. Fill `official_url` and `download_date` first; archive index URLs are not substitutes for direct PDF URLs.
4. Run `python -m src.extraction.extract_statement_candidates` to locate candidate statement pages.
5. Inspect each candidate PDF page and record the reporting basis, framework and printed unit.
6. Review narrative-section coverage and confirm BRSR/CSR is excluded from the RAG corpus.
7. Freeze the company-year scope only after the workbook and evidence have been reviewed.

## Source review notes

- Wipro's official annual-report archive visibly lists 2021–22 through 2025–26.
- HCLTech's official archive visibly lists 2021–22 through 2025–26.
- Infosys' official annual-report archive lists 2021–22 through 2025–26.
- TCS' official investor-relations and NSE annual-report pages expose the annual-report archive, including the FY2021–22 through FY2025–26 period.
- Tech Mahindra's official archive and NSE filings surfaced FY2023–24, FY2024–25 and FY2025–26 annual-report material in this review. The FY2021–22 and FY2022–23 direct report links still need confirmation against the local PDF/source register.

No printed unit has been assumed from these web archive pages.
