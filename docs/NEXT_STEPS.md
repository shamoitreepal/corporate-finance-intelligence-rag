# Next Steps

## Completed release scope
The annual-report Document-RAG system is the current portfolio deliverable. See `FINAL_RELEASE_STATUS.md` for the verified evidence and limitations.

## Deferred extension: structured financial analytics
Resume this work only when exact source provenance and reviewer-approved facts are available:
1. Complete direct official PDF URLs and download dates in `reports/source_register.csv`.
2. Review the candidate facts against the exact report pages; explicitly approve only verified rows.
3. Standardise approved facts and run statement identity checks.
4. Build DuckDB from approved facts.
5. Generate ratios, peer benchmarks and anomaly investigation signals.
6. Complete populated-dashboard and finance-specific integration tests.

Do not bulk-approve the 365 candidate rows. Do not report financial outputs as validated before this work is complete.
