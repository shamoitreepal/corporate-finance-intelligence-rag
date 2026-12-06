# Final Release Status — Document RAG

**Release scope:** Annual-report Document-RAG system only  
**Financial analytics:** Safeguarded extension, pending verified source facts  
**Release snapshot:** 5 December 2026

## Included and implemented

- Annual-report document corpus and metadata pipeline.
- PDF page extraction and narrative-section chunking.
- Local sentence-transformer embeddings and FAISS retrieval.
- BM25 retrieval and hybrid rank fusion.
- Company and financial-year filtering with page-level provenance.
- Gemini-backed answer generation.
- Citation and numerical validation, with abstention behaviour.
- Streamlit application and research-assistant page.
- Reproducibility scripts, evaluation utilities and tests.

## Evidence recorded in the supplied project snapshot

- 25 annual-report PDFs recorded; SHA-256 hashes match the source manifest.
- 11,016 extracted page records.
- 5,376 narrative chunks.
- 5,376 × 384 embedding matrix and 5,376 aligned metadata records.
- FAISS and BM25 index files present.
- Dense/hybrid coverage smoke test covered all 25 company-year slices in both modes (50 execution checks). This is coverage evidence, not a relevance score.
- One live Gemini question for Infosys FY2025 cybersecurity previously completed with a valid deterministic validation result, zero unmatched numbers and zero invalid citations.
- Full pytest suite: **112 passed** in the release authoring environment.
- Python compilation: successful for `src`, `scripts`, `app`, `evaluation` and `tests`.

## Explicit limitations

- Formal manually judged retrieval and QA gold-set evaluation is not complete.
- One successful Gemini smoke test does not establish answer quality for every company, year or question.
- The final packaged release still requires a fresh test and app launch in the user's Windows environment.
- API behaviour depends on the user's own Gemini credentials and model availability.

## Financial-analysis extension — not part of the completed release claim

The 365 candidate financial facts have zero reviewer-approved rows. The PDF evidence audit is triage only; matching a label/value/unit on a page is not reviewer approval. The source register is missing direct PDF URLs and download dates. No populated, validated DuckDB financial database or final financial ratio/peer/anomaly outputs are claimed.

The financial pipeline remains in the codebase behind explicit safety checks:
- Unapproved facts are not loadable.
- Only consolidated Ind AS facts are accepted.
- Unverified or failed facts are not publishable.
- Empty or unapproved input must not be treated as a completed financial database.

## Release decision

The Document-RAG system is packaged as the portfolio deliverable. The structured financial-analysis extension is clearly marked as pending verified and approved data. Do not claim the full corporate-finance analytics MVP is complete.
