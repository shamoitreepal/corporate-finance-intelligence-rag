-- Core provenance-aware DuckDB schema. Monetary values are INR crore.
CREATE TABLE IF NOT EXISTS dim_company (
  company_id VARCHAR PRIMARY KEY,
  ticker VARCHAR UNIQUE NOT NULL,
  legal_name VARCHAR NOT NULL,
  nse_symbol VARCHAR,
  sector VARCHAR
);
CREATE TABLE IF NOT EXISTS dim_fy (
  financial_year VARCHAR PRIMARY KEY,
  start_date DATE NOT NULL,
  end_date DATE NOT NULL,
  CHECK (end_date > start_date)
);
CREATE TABLE IF NOT EXISTS dim_document (
  document_id VARCHAR PRIMARY KEY,
  company_id VARCHAR NOT NULL,
  financial_year VARCHAR NOT NULL,
  source_file VARCHAR NOT NULL,
  source_url VARCHAR,
  sha256 VARCHAR,
  reporting_basis VARCHAR NOT NULL CHECK (reporting_basis = 'consolidated'),
  accounting_framework VARCHAR NOT NULL CHECK (accounting_framework = 'Ind AS'),
  printed_unit VARCHAR,
  download_date DATE,
  source_verification_status VARCHAR NOT NULL DEFAULT 'pending' CHECK (
    source_verification_status IN ('pending','provided','verified')
  ),
  FOREIGN KEY(company_id) REFERENCES dim_company(company_id),
  FOREIGN KEY(financial_year) REFERENCES dim_fy(financial_year)
);
CREATE TABLE IF NOT EXISTS dim_line_item (
  line_item_id VARCHAR PRIMARY KEY,
  canonical_name VARCHAR UNIQUE NOT NULL,
  statement_type VARCHAR NOT NULL CHECK (statement_type IN ('income_statement','balance_sheet','cash_flow')),
  description VARCHAR
);
CREATE TABLE IF NOT EXISTS fact_financials (
  company_id VARCHAR NOT NULL,
  financial_year VARCHAR NOT NULL,
  line_item_id VARCHAR NOT NULL,
  value_crore DOUBLE,
  value_as_printed DOUBLE,
  unit_as_printed VARCHAR NOT NULL,
  document_id VARCHAR NOT NULL,
  pdf_page INTEGER NOT NULL CHECK (pdf_page > 0),
  printed_page VARCHAR,
  validation_status VARCHAR NOT NULL CHECK (
    validation_status IN ('parsed_unverified','identity_checked','hand_verified','manual_override','failed')
  ),
  missing_reason VARCHAR,
  restated BOOLEAN DEFAULT FALSE,
  one_off BOOLEAN DEFAULT FALSE,
  sign_adjusted BOOLEAN DEFAULT FALSE,
  one_off_treatment VARCHAR NOT NULL DEFAULT 'none' CHECK (
    one_off_treatment IN ('none','add_back','subtract')
  ),
  original_value_as_parsed DOUBLE,
  override_reason VARCHAR,
  override_reviewer VARCHAR,
  PRIMARY KEY(company_id, financial_year, line_item_id),
  FOREIGN KEY(company_id) REFERENCES dim_company(company_id),
  FOREIGN KEY(financial_year) REFERENCES dim_fy(financial_year),
  FOREIGN KEY(line_item_id) REFERENCES dim_line_item(line_item_id),
  FOREIGN KEY(document_id) REFERENCES dim_document(document_id)
);
CREATE TABLE IF NOT EXISTS fact_restatements (
  company_id VARCHAR NOT NULL,
  financial_year VARCHAR NOT NULL,
  line_item_id VARCHAR NOT NULL,
  original_value_crore DOUBLE NOT NULL,
  comparative_value_crore DOUBLE NOT NULL,
  difference_crore DOUBLE NOT NULL,
  restated_flag BOOLEAN NOT NULL,
  original_document_id VARCHAR NOT NULL,
  comparative_document_id VARCHAR NOT NULL,
  original_pdf_page INTEGER NOT NULL,
  comparative_pdf_page INTEGER NOT NULL,
  FOREIGN KEY(company_id) REFERENCES dim_company(company_id),
  FOREIGN KEY(financial_year) REFERENCES dim_fy(financial_year),
  FOREIGN KEY(line_item_id) REFERENCES dim_line_item(line_item_id),
  FOREIGN KEY(original_document_id) REFERENCES dim_document(document_id),
  FOREIGN KEY(comparative_document_id) REFERENCES dim_document(document_id),
  UNIQUE(company_id, financial_year, line_item_id, comparative_document_id)
);
CREATE TABLE IF NOT EXISTS dim_metric (
  metric_id VARCHAR PRIMARY KEY,
  metric_name VARCHAR NOT NULL,
  unit VARCHAR NOT NULL,
  formula_version VARCHAR NOT NULL,
  description VARCHAR
);
CREATE TABLE IF NOT EXISTS fact_ratios (
  company_id VARCHAR NOT NULL,
  financial_year VARCHAR NOT NULL,
  metric VARCHAR NOT NULL,
  value DOUBLE,
  unit VARCHAR NOT NULL,
  formula_version VARCHAR NOT NULL,
  missing_reason VARCHAR,
  validation_status VARCHAR NOT NULL CHECK (
    validation_status IN ('parsed_unverified','identity_checked','hand_verified','manual_override','failed')
  ),
  one_off_flag_present BOOLEAN DEFAULT FALSE,
  PRIMARY KEY(company_id, financial_year, metric),
  FOREIGN KEY(metric) REFERENCES dim_metric(metric_id),
  FOREIGN KEY(company_id) REFERENCES dim_company(company_id),
  FOREIGN KEY(financial_year) REFERENCES dim_fy(financial_year)
);
CREATE TABLE IF NOT EXISTS fact_benchmarks (
  company_id VARCHAR NOT NULL,
  financial_year VARCHAR NOT NULL,
  metric VARCHAR NOT NULL,
  value DOUBLE NOT NULL,
  unit VARCHAR,
  peer_count INTEGER NOT NULL,
  peer_median DOUBLE,
  deviation_from_median DOUBLE,
  peer_rank INTEGER,
  rank_direction VARCHAR,
  peer_z_score DOUBLE,
  comparability_warning VARCHAR,
  FOREIGN KEY(metric) REFERENCES dim_metric(metric_id),
  FOREIGN KEY(company_id) REFERENCES dim_company(company_id),
  FOREIGN KEY(financial_year) REFERENCES dim_fy(financial_year),
  UNIQUE(company_id, financial_year, metric)
);
CREATE TABLE IF NOT EXISTS fact_ratio_inputs (
  company_id VARCHAR NOT NULL,
  financial_year VARCHAR NOT NULL,
  metric VARCHAR NOT NULL,
  input_name VARCHAR NOT NULL,
  input_value DOUBLE,
  document_id VARCHAR,
  pdf_page INTEGER,
  FOREIGN KEY(metric) REFERENCES dim_metric(metric_id),
  FOREIGN KEY(company_id) REFERENCES dim_company(company_id),
  FOREIGN KEY(financial_year) REFERENCES dim_fy(financial_year),
  FOREIGN KEY(document_id) REFERENCES dim_document(document_id)
);
CREATE TABLE IF NOT EXISTS fact_anomalies (
  company_id VARCHAR NOT NULL,
  financial_year VARCHAR NOT NULL,
  metric VARCHAR NOT NULL,
  observed DOUBLE,
  unit VARCHAR,
  baseline DOUBLE,
  peer_median DOUBLE,
  peer_deviation DOUBLE,
  peer_z_score DOUBLE,
  method VARCHAR NOT NULL,
  score DOUBLE,
  flagged BOOLEAN,
  missing_reason VARCHAR,
  source_file VARCHAR,
  source_pages VARCHAR,
  evidence_text VARCHAR,
  FOREIGN KEY(company_id) REFERENCES dim_company(company_id),
  FOREIGN KEY(financial_year) REFERENCES dim_fy(financial_year)
);
CREATE TABLE IF NOT EXISTS text_chunks (
  chunk_id VARCHAR PRIMARY KEY,
  document_id VARCHAR NOT NULL,
  company_id VARCHAR NOT NULL,
  financial_year VARCHAR NOT NULL,
  document_type VARCHAR NOT NULL,
  section VARCHAR NOT NULL,
  page_start INTEGER NOT NULL,
  page_end INTEGER NOT NULL,
  printed_page_start VARCHAR,
  printed_page_end VARCHAR,
  text VARCHAR NOT NULL,
  source_file VARCHAR NOT NULL,
  FOREIGN KEY(document_id) REFERENCES dim_document(document_id),
  FOREIGN KEY(company_id) REFERENCES dim_company(company_id),
  FOREIGN KEY(financial_year) REFERENCES dim_fy(financial_year),
  CHECK (page_end >= page_start)
);

CREATE TABLE IF NOT EXISTS fact_disclosures (
  disclosure_id VARCHAR PRIMARY KEY,
  document_id VARCHAR NOT NULL,
  company_id VARCHAR NOT NULL,
  financial_year VARCHAR NOT NULL,
  disclosure_type VARCHAR NOT NULL,
  chunk_id VARCHAR NOT NULL,
  source_file VARCHAR NOT NULL,
  pdf_page INTEGER NOT NULL,
  section VARCHAR NOT NULL,
  FOREIGN KEY(document_id) REFERENCES dim_document(document_id),
  FOREIGN KEY(company_id) REFERENCES dim_company(company_id),
  FOREIGN KEY(financial_year) REFERENCES dim_fy(financial_year),
  FOREIGN KEY(chunk_id) REFERENCES text_chunks(chunk_id)
);

CREATE TABLE IF NOT EXISTS eval_qa_gold (
  question_id VARCHAR PRIMARY KEY,
  question VARCHAR NOT NULL,
  expected_route VARCHAR NOT NULL,
  expected_answer_notes VARCHAR,
  expected_citation_ids VARCHAR
);
CREATE TABLE IF NOT EXISTS eval_retrieval_gold (
  query_id VARCHAR PRIMARY KEY,
  question VARCHAR NOT NULL,
  company_id VARCHAR,
  financial_year VARCHAR,
  relevant_chunk_ids VARCHAR
);
CREATE TABLE IF NOT EXISTS eval_run (
  run_id VARCHAR PRIMARY KEY,
  run_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  configuration VARCHAR,
  notes VARCHAR
);
CREATE TABLE IF NOT EXISTS eval_result (
  run_id VARCHAR NOT NULL,
  metric_name VARCHAR NOT NULL,
  metric_value DOUBLE,
  sample_size INTEGER,
  details VARCHAR,
  FOREIGN KEY(run_id) REFERENCES eval_run(run_id)
);
