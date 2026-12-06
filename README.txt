Install by extracting this ZIP into the project root D:\corp-fin-rag-updated, merging folders.

Run from the project root in the active virtual environment:
python -m src.extraction.prepare_financial_fact_value_review

Inputs required (already generated in the current project):
- reports\financial_fact_candidate_review.csv
- reports\primary_statement_review_queue.csv

Output:
- reports\financial_fact_value_review.csv

Important: all suggested values remain parsed_unverified and approved_for_database=false.
The file is a conservative review queue, not a verified financial facts dataset.
