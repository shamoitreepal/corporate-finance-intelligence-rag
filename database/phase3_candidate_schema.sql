-- Phase 3/4 staging tables. Candidate values are never treated as approved facts.
CREATE TABLE IF NOT EXISTS fact_candidate_values (
  fact_id VARCHAR PRIMARY KEY,
  company_id VARCHAR NOT NULL,
  financial_year VARCHAR NOT NULL,
  source_fy VARCHAR NOT NULL,
  fact_role VARCHAR NOT NULL CHECK (fact_role IN ('primary','comparative')),
  statement_type VARCHAR NOT NULL CHECK (statement_type IN ('income_statement','balance_sheet','cash_flow')),
  line_item_id VARCHAR NOT NULL,
  component VARCHAR,
  matched_label VARCHAR,
  value_as_printed DOUBLE,
  value_kind VARCHAR NOT NULL CHECK (value_kind IN ('number','dash','unparsed')),
  unit_scale VARCHAR NOT NULL,
  value_crore_as_printed_candidate DOUBLE,
  value_crore_candidate DOUBLE,
  sign_adjusted_candidate BOOLEAN NOT NULL DEFAULT FALSE,
  currency_marker VARCHAR,
  currency_status VARCHAR NOT NULL,
  unit_evidence VARCHAR,
  unit_status VARCHAR NOT NULL,
  flags VARCHAR,
  confidence VARCHAR,
  crossyear_status VARCHAR,
  automated_review_status VARCHAR NOT NULL,
  review_reasons VARCHAR,
  validation_status VARCHAR NOT NULL DEFAULT 'parsed_unverified'
    CHECK (validation_status = 'parsed_unverified'),
  approval_status VARCHAR NOT NULL DEFAULT 'unreviewed'
    CHECK (approval_status = 'unreviewed'),
  approved_for_database BOOLEAN NOT NULL DEFAULT FALSE
    CHECK (approved_for_database = FALSE),
  document_id VARCHAR NOT NULL,
  source_file VARCHAR NOT NULL,
  pdf_page INTEGER NOT NULL CHECK (pdf_page > 0),
  printed_page VARCHAR,
  FOREIGN KEY(company_id) REFERENCES dim_company(company_id),
  FOREIGN KEY(financial_year) REFERENCES dim_fy(financial_year),
  FOREIGN KEY(line_item_id) REFERENCES dim_line_item(line_item_id),
  FOREIGN KEY(document_id) REFERENCES dim_document(document_id)
);

CREATE TABLE IF NOT EXISTS fact_validation_checks (
  company_id VARCHAR NOT NULL,
  financial_year VARCHAR NOT NULL,
  statement_type VARCHAR NOT NULL,
  check_name VARCHAR NOT NULL,
  check_status VARCHAR NOT NULL CHECK (check_status IN ('pass','review','inconclusive')),
  detail VARCHAR,
  PRIMARY KEY(company_id, financial_year, statement_type, check_name),
  FOREIGN KEY(company_id) REFERENCES dim_company(company_id),
  FOREIGN KEY(financial_year) REFERENCES dim_fy(financial_year)
);

CREATE TABLE IF NOT EXISTS fact_missing_items (
  company_id VARCHAR NOT NULL,
  financial_year VARCHAR NOT NULL,
  statement_type VARCHAR NOT NULL,
  document_id VARCHAR NOT NULL,
  line_item_id VARCHAR NOT NULL,
  missing_reason VARCHAR NOT NULL,
  approval_status VARCHAR NOT NULL DEFAULT 'unreviewed',
  PRIMARY KEY(company_id, financial_year, statement_type, document_id, line_item_id),
  FOREIGN KEY(company_id) REFERENCES dim_company(company_id),
  FOREIGN KEY(financial_year) REFERENCES dim_fy(financial_year),
  FOREIGN KEY(document_id) REFERENCES dim_document(document_id),
  FOREIGN KEY(line_item_id) REFERENCES dim_line_item(line_item_id)
);

CREATE TABLE IF NOT EXISTS fact_restatement_candidates (
  company_id VARCHAR NOT NULL,
  financial_year VARCHAR NOT NULL,
  statement_type VARCHAR NOT NULL,
  line_item_id VARCHAR NOT NULL,
  component VARCHAR,
  crossyear_status VARCHAR NOT NULL,
  primary_value_as_printed DOUBLE,
  comparative_value_as_printed DOUBLE,
  primary_source_fy VARCHAR,
  comparative_source_fy VARCHAR,
  primary_document_id VARCHAR,
  comparative_document_id VARCHAR,
  primary_pdf_page INTEGER,
  comparative_pdf_page INTEGER,
  primary_flags VARCHAR,
  resolution_status VARCHAR NOT NULL DEFAULT 'unresolved_requires_review',
  FOREIGN KEY(company_id) REFERENCES dim_company(company_id),
  FOREIGN KEY(financial_year) REFERENCES dim_fy(financial_year),
  FOREIGN KEY(line_item_id) REFERENCES dim_line_item(line_item_id),
  FOREIGN KEY(primary_document_id) REFERENCES dim_document(document_id),
  FOREIGN KEY(comparative_document_id) REFERENCES dim_document(document_id)
);
