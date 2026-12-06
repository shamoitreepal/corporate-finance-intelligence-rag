"""Filtered dense retrieval using Sentence Transformers and FAISS flat IP."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from src.utils.config import load_configs

ROOT = Path(__file__).resolve().parents[2]
TOP_K = 5
_MODEL_CACHE = {}


def _embed_query(question: str, model_name: str, device: str) -> np.ndarray:
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError("Install sentence-transformers from requirements.txt.") from exc
    cache_key = (model_name, device)
    if cache_key not in _MODEL_CACHE:
        _MODEL_CACHE[cache_key] = SentenceTransformer(model_name, device=device)
    model = _MODEL_CACHE[cache_key]
    return model.encode(
        [question], convert_to_numpy=True, normalize_embeddings=True
    ).astype(np.float32)


def _read_parquet(path: Path) -> list[dict]:
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError("DuckDB is required to read the configured chunks.parquet.") from exc
    connection = duckdb.connect(":memory:")
    try:
        escaped = str(path).replace("'", "''")
        return connection.execute(
            f"SELECT * FROM read_parquet('{escaped}')"
        ).fetchdf().to_dict(orient="records")
    finally:
        connection.close()


def retrieve(question, top_k=TOP_K, company=None, financial_year=None,
             section=None, repo_root: str | Path = ROOT):
    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")
    if top_k < 1:
        raise ValueError("top_k must be positive.")
    root = Path(repo_root).resolve()
    configs = load_configs(root)
    model_cfg = configs["model"]["embedding"]
    index_cfg = configs["model"]["index"]
    model_name = model_cfg.get("model_name")
    if not model_name:
        raise ValueError("Set model_config.yaml: embedding.model_name before retrieval.")

    vectors_path = index_cfg["embeddings_file"]
    metadata_path = index_cfg["metadata_file"]
    chunks_path = index_cfg["chunks_file"]
    faiss_path = index_cfg["faiss_file"]
    for path in (vectors_path, metadata_path, chunks_path, faiss_path):
        if not path.exists():
            raise FileNotFoundError(f"RAG asset missing: {path}. Rebuild the document index first.")

    vectors = np.load(vectors_path, mmap_mode="r")
    metadata = [
        json.loads(line) for line in metadata_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    chunks = _read_parquet(chunks_path)
    if vectors.ndim != 2 or vectors.shape[0] != len(metadata) or len(metadata) != len(chunks):
        raise ValueError("FAISS vectors, metadata and chunk corpus are not row-aligned.")
    chunk_ids = [row.get("chunk_id") for row in metadata]
    if chunk_ids != [row.get("chunk_id") for row in chunks]:
        raise ValueError("Embedding metadata order does not match chunk parquet order.")

    # Metadata filters are applied before similarity scoring.
    candidate_positions = []
    for position, record in enumerate(metadata):
        if company and str(record.get("company", "")).casefold() != company.casefold():
            continue
        if financial_year and str(record.get("financial_year", "")).casefold() != financial_year.casefold():
            continue
        if section and str(record.get("section", "")).casefold() != section.casefold():
            continue
        candidate_positions.append(position)
    if not candidate_positions:
        return []

    query_vector = _embed_query(question, model_name, model_cfg.get("device", "cpu"))
    if query_vector.shape[1] != vectors.shape[1]:
        raise ValueError(
            f"Query embedding dimension {query_vector.shape[1]} does not match corpus dimension {vectors.shape[1]}."
        )
    try:
        import faiss
    except ImportError as exc:
        raise RuntimeError("Install faiss-cpu from requirements.txt.") from exc
    base_index = faiss.read_index(str(faiss_path))
    if base_index.ntotal != len(metadata) or base_index.d != vectors.shape[1]:
        raise ValueError("FAISS index is not aligned with the embedding matrix and metadata.")

    filtered_vectors = np.asarray(vectors[candidate_positions], dtype=np.float32)
    norms = np.linalg.norm(filtered_vectors, axis=1, keepdims=True)
    if np.any(norms == 0) or not np.isfinite(norms).all():
        raise ValueError("Filtered embedding vectors contain zero or invalid norms.")
    filtered_vectors = filtered_vectors / norms
    filtered_index = faiss.IndexFlatIP(filtered_vectors.shape[1])
    filtered_index.add(filtered_vectors)
    count = min(top_k, len(candidate_positions))
    scores, local_indices = filtered_index.search(query_vector, count)

    results = []
    for score, local_position in zip(scores[0], local_indices[0]):
        if local_position < 0:
            continue
        original_position = candidate_positions[int(local_position)]
        meta, chunk = metadata[original_position], chunks[original_position]
        results.append({
            "score": float(score),
            "chunk_id": meta["chunk_id"],
            "document_id": meta.get("document_id"),
            "company": meta["company"],
            "ticker": meta.get("ticker"),
            "financial_year": meta["financial_year"],
            "source_file": meta["source_file"],
            "page_number": meta.get("page_number", meta.get("page_start")),
            "page_start": meta.get("page_start", meta.get("page_number")),
            "page_end": meta.get("page_end", meta.get("page_number")),
            "printed_page": meta.get("printed_page"),
            "section": meta.get("section"),
            "document_type": meta.get("document_type"),
            "text": chunk["text"],
        })
    return results


if __name__ == "__main__":
    question = input("Enter your question: ").strip()
    print(json.dumps(retrieve(question), ensure_ascii=False, indent=2))
