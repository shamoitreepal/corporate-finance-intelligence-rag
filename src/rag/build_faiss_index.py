
from pathlib import Path
import numpy as np
import faiss

ROOT = Path(__file__).resolve().parents[2]

EMBEDDINGS_FILE = ROOT / "data/processed/chunk_embeddings.npy"
INDEX_FILE = ROOT / "data/processed/faiss_index.bin"

print("Loading embeddings...")

embeddings = np.load(EMBEDDINGS_FILE).astype(np.float32)

# Inner product on normalised vectors = cosine similarity.
index = faiss.IndexFlatIP(embeddings.shape[1])

print("Building FAISS index...")
index.add(embeddings)

faiss.write_index(index, str(INDEX_FILE))

print("\n========== FAISS SUMMARY ==========")
print("Vectors indexed:", index.ntotal)
print("Dimensions:", index.d)
print("Index type: IndexFlatIP")
print("Saved to:", INDEX_FILE)
print("===================================")
