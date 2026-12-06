"""Filtered dense retrieval using Sentence Transformers and FAISS flat IP."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from src.utils.config import load_configs

ROOT = Path(__file__).resolve().parents[2]
TOP_K = 5
_MODEL_CACHE = {}


def _embed_query(
    question: str,
    model_name: str,
    device: str,
    query_instruction: str | None = None,
) -> np.ndarray:
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError("Install sentence-transformers from requirements.txt.") from exc
    cache_key = (model_name, device)
    if cache_key not in _MODEL_CACHE:
        _MODEL_CACHE[cache_key] = SentenceTransformer(model_name, device=device)
    model = _MODEL_CACHE[cache_key]
    query_text = f"{query_instruction.strip()} {question}" if query_instruction else question
    return model.encode(
        [query_text], convert_to_numpy=True, normalize_embeddings=True
    ).astype(np.float32)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_jsonl_chunks(jsonl_path: Path) -> list[dict]:
    """Read and validate the JSONL mirror of the chunk corpus."""
    rows = []
    with jsonl_path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid chunk JSONL at line {line_no}: {exc}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"Chunk JSONL line {line_no} is not a JSON object.")
            rows.append(row)
    return rows


def _read_parquet(path: Path, jsonl_path: Path | None = None) -> list[dict]:
    """Read Parquet, falling back to the JSONL mirror when unavailable.

    The fallback applies both when DuckDB is not installed and when the
    configured Parquet file is absent. A present but corrupt Parquet file is
    not silently ignored; its read error is allowed to surface.
    """
    if not path.is_file():
        if jsonl_path is not None and jsonl_path.is_file():
            return _read_jsonl_chunks(jsonl_path)
        raise FileNotFoundError(
            f"Chunk corpus is unavailable: Parquet file '{path}' and JSONL mirror "
            f"'{jsonl_path}' are both missing. Restore one of these corpus files."
        )

    try:
        import duckdb
    except ImportError:
        if jsonl_path is None or not jsonl_path.is_file():
            raise RuntimeError(
                "DuckDB is unavailable and the configured chunks JSONL mirror "
                "does not exist. Install duckdb or restore data/processed/chunks.jsonl."
            )
        return _read_jsonl_chunks(jsonl_path)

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
    chunks_jsonl_path = index_cfg.get("chunks_jsonl_file")
    faiss_path = index_cfg["faiss_file"]
    required_paths = (vectors_path, metadata_path)
    for path in required_paths:
        if not path.exists():
            raise FileNotFoundError(f"RAG asset missing: {path}. Restore the embedding bundle first.")
    if not chunks_path.exists() and (chunks_jsonl_path is None or not chunks_jsonl_path.exists()):
        raise FileNotFoundError(
            f"Neither Parquet chunks nor JSONL chunks are available: {chunks_path}, {chunks_jsonl_path}"
        )

    embedding_manifest_path = vectors_path.parent / "embedding_manifest.json"
    if not embedding_manifest_path.is_file():
        raise FileNotFoundError("Embedding manifest is missing; rebuild or restore the complete embedding bundle.")
    embedding_manifest = json.loads(embedding_manifest_path.read_text(encoding="utf-8"))
    if embedding_manifest.get("embedding_model") != model_name:
        raise ValueError(
            "Configured embedding model does not match the model used for the stored vectors. "
            "Restore the matching model or rebuild the embeddings and FAISS index."
        )
    expected_corpus_hash = embedding_manifest.get("chunk_corpus_sha256")
    if expected_corpus_hash and chunks_path.exists() and _sha256(chunks_path) != expected_corpus_hash:
        raise ValueError(
            "Chunk Parquet has changed since embeddings were created. Rebuild embeddings and indexes."
        )

    vectors = np.load(vectors_path, mmap_mode="r")
    metadata = [
        json.loads(line) for line in metadata_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    chunks = _read_parquet(chunks_path, chunks_jsonl_path)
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

    query_vector = _embed_query(
        question,
        model_name,
        model_cfg.get("device", "cpu"),
        model_cfg.get("query_instruction"),
    )
    if query_vector.shape[1] != vectors.shape[1]:
        raise ValueError(
            f"Query embedding dimension {query_vector.shape[1]} does not match corpus dimension {vectors.shape[1]}."
        )
    filtered_vectors = np.asarray(vectors[candidate_positions], dtype=np.float32)
    norms = np.linalg.norm(filtered_vectors, axis=1, keepdims=True)
    if np.any(norms == 0) or not np.isfinite(norms).all():
        raise ValueError("Filtered embedding vectors contain zero or invalid norms.")
    filtered_vectors = filtered_vectors / norms
    count = min(top_k, len(candidate_positions))

    try:
        import faiss
    except ImportError:
        # Exact cosine/IP search over the filtered matrix. This is slower than
        # FAISS for large corpora, but the current 5k-chunk corpus is small.
        score_vector = filtered_vectors @ query_vector[0]
        local_indices = np.argsort(-score_vector, kind="stable")[:count]
        scores = score_vector[local_indices]
    else:
        if faiss_path.is_file():
            base_index = faiss.read_index(str(faiss_path))
            if base_index.ntotal != len(metadata) or base_index.d != vectors.shape[1]:
                raise ValueError("FAISS index is not aligned with the embedding matrix and metadata.")
        filtered_index = faiss.IndexFlatIP(filtered_vectors.shape[1])
        filtered_index.add(filtered_vectors)
        scores, local_indices = filtered_index.search(query_vector, count)
        scores, local_indices = scores[0], local_indices[0]

    results = []
    for score, local_position in zip(scores, local_indices):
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
