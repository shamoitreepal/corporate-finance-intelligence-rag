# Final Release Status — Document-RAG System

**Release decision:** finalise the document-RAG system as the current project deliverable. Keep structured financial analytics clearly marked as pending verified data.

## Included and verified

| Item | Result |
|---|---|
| Annual-report PDFs | 25 included |
| PDF manifest | 25 rows; all 25 SHA-256 hashes match |
| Extracted page records | 11,016 |
| Narrative chunks | 5,376 |
| Embedding metadata | 5,376 aligned records |
| Embedding matrix | 5,376 × 384 |
| FAISS index | Present |
| BM25 index | Present |
| Automated tests | 68 passed in the release workspace |
| Python compilation | Passed for `src`, `app`, `evaluation` and `scripts` |

The bundled retrieval assets use `BAAI/bge-small-en-v1.5` embeddings. Hybrid retrieval combines dense and BM25 candidates using reciprocal rank fusion. Company and FY metadata filters are applied during retrieval.

A live Gemini answer smoke test previously succeeded in the user's Windows environment, with answer validation reporting zero invalid citations and zero unmatched numerical values for that test. Live Gemini is not re-executed during this packaging step. The user must provide `GEMINI_API_KEY` in a local `.env` file.

## Explicitly pending — not part of this release

1. **Structured financial facts:** 365 candidate rows remain unapproved; zero are approved for database loading.
2. **DuckDB financial database:** no populated, reviewer-approved financial database is included.
3. **Financial outputs:** ratios, peer comparisons and anomaly findings are not presented as validated results.
4. **Source provenance:** exact direct PDF URLs and actual download dates are missing from the source register. PDF hash matching verifies bundle integrity against the manifest, not complete source provenance.
5. **Retrieval relevance benchmark:** manually curated retrieval and QA gold sets are not complete; no precision/recall/MRR benchmark is claimed.

## Application behaviour

The Streamlit landing page and research assistant explicitly describe the document-RAG release. Numeric and hybrid questions are blocked in the assistant until financial observations are verified and approved. Financial dashboard pages display unavailable-data states rather than fabricated outputs.

## Local run instructions

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Add GEMINI_API_KEY to .env, then:
python -m pytest -q
python -m streamlit run app/app.py
```

Do not commit or share `.env`. The package contains `.env.example` only.

## Verification boundary

The 68-test result and compilation result were produced in the consolidated release workspace. The user's prior Windows run had a different test count; a final Windows run against this exact ZIP remains recommended.
