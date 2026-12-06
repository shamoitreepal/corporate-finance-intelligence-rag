# After the Document-RAG Release

The document-RAG system is the current release. Do not rebuild the existing PDFs, extracted pages, chunks, embeddings or indexes unless the source corpus or embedding model changes.

## To run the released system

1. Create and activate a Python virtual environment.
2. Install `requirements.txt`.
3. Copy `.env.example` to `.env` and add `GEMINI_API_KEY`.
4. Run `python -m pytest -q`.
5. Launch with `python -m streamlit run app/app.py`.

## Optional future work — financial analytics

The structured financial-analysis track is intentionally not represented as validated. Before enabling it:

1. Record exact official PDF URLs and actual download dates for the 25 reports.
2. Verify statement page, consolidated basis, Ind AS framework, printed unit and each value.
3. Explicitly approve each fact for database loading after source review.
4. Build DuckDB from approved facts only.
5. Run database, ratio, peer-comparison and anomaly tests on the approved data.

The current review queue has 365 candidates and zero approved facts. Automated PDF evidence matches are triage signals, not reviewer approval.

## Optional future work — retrieval evaluation

Prepare a small manually judged retrieval/QA gold set and measure retrieval relevance and answer quality. Do not treat company/FY coverage smoke tests as relevance evaluation.
