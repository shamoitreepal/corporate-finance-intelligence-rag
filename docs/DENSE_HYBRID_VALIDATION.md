# Dense and Hybrid Retrieval Validation

Dense and hybrid retrieval are already implemented in `src/rag/retrieve.py` and `src/rag/hybrid_retrieval.py`, and are selectable in the Financial Research Assistant dashboard. The stored embedding bundle is based on `BAAI/bge-small-en-v1.5` (5,376 vectors, 384 dimensions).

## Existing asset integrity verified

- Embedding matrix: 5,376 × 384, `float32`
- Metadata rows: 5,376
- Chunk JSONL rows: 5,376
- Chunk IDs: unique and aligned between metadata and chunk JSONL
- Embedding vectors: finite and unit-normalised
- Parquet SHA-256: matches the embedding manifest
- FAISS index file: present

## Runtime validation

Run:

```powershell
python scripts/audit_dense_hybrid_coverage.py
```

The script checks Dense and Hybrid retrieval over all 25 company/FY slices and writes `reports/dense_hybrid_coverage_smoke_test.json`.

If it reports that `sentence_transformers` is missing, install only the required dense-query dependency:

```powershell
python -m pip install sentence-transformers
```

The first successful dense query may download `BAAI/bge-small-en-v1.5`. FAISS is optional because the retrieval implementation has an exact NumPy cosine-similarity fallback for this corpus size.

## Interpretation

A passing smoke test establishes that retrieval runs, company/FY filters are respected, and source metadata is returned. It does not prove that the top results are semantically relevant. Hybrid should not replace Dense as the production default until a manually judged query set shows an improvement.
