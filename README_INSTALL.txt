INSTALLATION — D:\corp-fin-rag-updated

Extract this ZIP directly into the project root: D:\corp-fin-rag-updated
Choose “Extract All” and set that folder as the destination. The archive paths are already correct; do not create an extra wrapper folder.

Then, from PowerShell in the project root, run:
  python -m src.extraction.extract_financial_fact_candidates

Prerequisites already in the project:
  reports/primary_statement_review_queue.csv
  configs/line_item_map.yaml

Output:
  reports/financial_fact_candidate_review.csv

This output is a human-review queue only. It does not approve figures or load them into DuckDB.
