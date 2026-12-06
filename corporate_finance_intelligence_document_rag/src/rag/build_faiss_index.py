"""Build a FAISS flat inner-product index aligned to configured embeddings."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from src.utils.config import load_configs

ROOT = Path(__file__).resolve().parents[2]


def build_faiss_index(repo_root: str | Path = ROOT) -> dict:
    root = Path(repo_root).resolve()
    configs = load_configs(root)
    index_cfg = configs["model"]["index"]
    embeddings_file = index_cfg["embeddings_file"]
    metadata_file = index_cfg["metadata_file"]
    index_file = index_cfg["faiss_file"]
    if not embeddings_file.exists() or not metadata_file.exists():
        raise FileNotFoundError("Build embeddings and metadata before building FAISS.")
    vectors = np.load(embeddings_file).astype(np.float32)
    metadata = [
        json.loads(line) for line in metadata_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if vectors.ndim != 2 or vectors.shape[0] != len(metadata):
        raise ValueError("Embedding rows and metadata rows are not aligned.")
    if len({row["chunk_id"] for row in metadata}) != len(metadata):
        raise ValueError("Metadata contains duplicate chunk IDs.")
    if not np.isfinite(vectors).all():
        raise ValueError("Embeddings contain NaN or infinite values.")
    norms = np.linalg.norm(vectors, axis=1)
    if np.any(norms == 0):
        raise ValueError("Zero-length embedding encountered.")
    vectors = vectors / norms[:, None]
    try:
        import faiss
    except ImportError as exc:
        raise RuntimeError("Install faiss-cpu from requirements.txt.") from exc
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    index_file.parent.mkdir(parents=True, exist_ok=True)
    temporary = index_file.with_suffix(index_file.suffix + ".tmp")
    faiss.write_index(index, str(temporary))
    temporary.replace(index_file)
    return {
        "vectors": int(index.ntotal),
        "dimensions": int(index.d),
        "index_type": "IndexFlatIP",
        "index_file": str(index_file),
    }


if __name__ == "__main__":
    print(json.dumps(build_faiss_index(), indent=2))
