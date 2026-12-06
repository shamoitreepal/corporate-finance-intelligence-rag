"""Build local Sentence Transformers embeddings in deterministic parquet row order."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from src.utils.config import load_configs

ROOT = Path(__file__).resolve().parents[2]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_chunks(parquet_path: Path) -> list[dict]:
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError("DuckDB is required to read the approved chunks.parquet file.") from exc
    connection = duckdb.connect(":memory:")
    try:
        escaped = str(parquet_path).replace("'", "''")
        return connection.execute(
            f"SELECT * FROM read_parquet('{escaped}')"
        ).fetchdf().to_dict(orient="records")
    finally:
        connection.close()


def create_embeddings(repo_root: str | Path = ROOT, batch_size: int | None = None) -> dict:
    root = Path(repo_root).resolve()
    configs = load_configs(root)
    model_cfg = configs["model"]["embedding"]
    index_cfg = configs["model"]["index"]
    model_name = model_cfg["model_name"]
    if not model_name:
        raise ValueError("Set model_config.yaml: embedding.model_name before embedding.")
    chunks_path = index_cfg["chunks_file"]
    if not chunks_path.exists():
        raise FileNotFoundError(f"Chunk parquet not found: {chunks_path}. Run python -m src.rag.build_chunks.")
    chunks = _read_chunks(chunks_path)
    if not chunks:
        raise ValueError("Chunk corpus is empty.")
    ids = [row.get("chunk_id") for row in chunks]
    if any(not item for item in ids) or len(set(ids)) != len(ids):
        raise ValueError("Every chunk must have a unique, non-empty chunk_id.")
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError("Install sentence-transformers from requirements.txt.") from exc

    batch = int(batch_size or model_cfg.get("batch_size", 32))
    device = model_cfg.get("device", "cpu")
    model = SentenceTransformer(model_name, device=device)
    vectors = model.encode(
        [row["text"] for row in chunks],
        batch_size=batch,
        show_progress_bar=True,
        convert_to_numpy=True,
        normalize_embeddings=bool(model_cfg.get("normalize", True)),
    ).astype(np.float32)
    if vectors.ndim != 2 or vectors.shape[0] != len(chunks):
        raise ValueError(f"Unexpected embedding matrix shape: {vectors.shape}")
    if not np.isfinite(vectors).all():
        raise ValueError("Embedding matrix contains NaN or infinite values.")

    embeddings_path = index_cfg["embeddings_file"]
    metadata_path = index_cfg["metadata_file"]
    embeddings_path.parent.mkdir(parents=True, exist_ok=True)
    temp_embeddings = embeddings_path.with_suffix(".npy.tmp")
    with temp_embeddings.open("wb") as handle:
        np.save(handle, vectors)
    temp_embeddings.replace(embeddings_path)

    metadata = []
    for chunk in chunks:
        metadata.append({
            "chunk_id": chunk["chunk_id"],
            "document_id": chunk.get("document_id"),
            "company": chunk.get("company", chunk.get("ticker")),
            "ticker": chunk.get("ticker", chunk.get("company")),
            "financial_year": chunk["financial_year"],
            "source_file": chunk["source_file"],
            "page_number": chunk.get("page_number", chunk.get("page_start")),
            "page_start": chunk.get("page_start", chunk.get("page_number")),
            "page_end": chunk.get("page_end", chunk.get("page_number")),
            "printed_page": chunk.get("printed_page"),
            "printed_page_end": chunk.get("printed_page_end"),
            "chunk_number": chunk.get("chunk_number"),
            "section": chunk.get("section"),
            "document_type": chunk.get("document_type"),
        })
    temporary = metadata_path.with_suffix(metadata_path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        for record in metadata:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    temporary.replace(metadata_path)

    manifest = {
        "embedding_model": model_name,
        "device": device,
        "normalised": bool(model_cfg.get("normalize", True)),
        "chunk_count": len(chunks),
        "vector_dimension": int(vectors.shape[1]),
        "chunk_corpus_sha256": _sha256(chunks_path),
        "embedding_file": str(embeddings_path.relative_to(root)),
        "metadata_file": str(metadata_path.relative_to(root)),
        "chunks_file": str(chunks_path.relative_to(root)),
    }
    manifest_path = embeddings_path.parent / "embedding_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-size", type=int)
    args = parser.parse_args()
    print(json.dumps(create_embeddings(batch_size=args.batch_size), indent=2))


if __name__ == "__main__":
    main()
