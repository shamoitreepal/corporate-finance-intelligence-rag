
from pathlib import Path
import json
import numpy as np
import faiss

from google import genai
from google.genai import types


# Project paths
ROOT = Path(__file__).resolve().parents[2]

INDEX_FILE = ROOT / "data/processed/faiss_index.bin"
METADATA_FILE = ROOT / "data/processed/embedding_index.jsonl"
CHUNKS_FILE = ROOT / "data/processed/chunks.jsonl"

MODEL_NAME = "gemini-embedding-2"
TOP_K = 5


def load_api_key():
    env_file = ROOT / ".env"

    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()

        if line.startswith("GEMINI_API_KEY="):
            key = line.split("=", 1)[1].strip().strip('"').strip("'")
            if key:
                return key

    raise ValueError("GEMINI_API_KEY not found.")


def load_metadata():
    with METADATA_FILE.open("r", encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def load_chunk_texts():
    chunks = {}

    with CHUNKS_FILE.open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                record = json.loads(line)
                chunks[record["chunk_id"]] = record["text"]

    return chunks


def embed_question(client, question):

    content = types.Content(
        parts=[types.Part.from_text(text=question)]
    )

    response = client.models.embed_content(
        model=MODEL_NAME,
        contents=[content]
    )

    vector = np.asarray(
        response.embeddings[0].values,
        dtype=np.float32
    ).reshape(1, -1)

    faiss.normalize_L2(vector)

    return vector


def retrieve(question, top_k=TOP_K, company=None, financial_year=None):

    client = genai.Client(api_key=load_api_key())

    index = faiss.read_index(str(INDEX_FILE))
    metadata = load_metadata()
    chunk_texts = load_chunk_texts()

    if index.ntotal != len(metadata):
        raise ValueError("FAISS index and metadata counts do not match.")

    query_vector = embed_question(client, question)

    search_k = min(
        index.ntotal,
        max(top_k * 10, top_k) if company or financial_year else top_k
    )

    scores, indices = index.search(query_vector, search_k)

    results = []

    for score, position in zip(scores[0], indices[0]):

        if position < 0:
            continue

        record = metadata[position]

        if company and record["company"].lower() != company.lower():
            continue

        if (
            financial_year
            and record["financial_year"].lower()
            != financial_year.lower()
        ):
            continue

        chunk_id = record["chunk_id"]

        results.append({
            "score": float(score),
            "chunk_id": chunk_id,
            "company": record["company"],
            "financial_year": record["financial_year"],
            "source_file": record["source_file"],
            "page_number": record["page_number"],
            "text": chunk_texts.get(chunk_id, "Text not found.")
        })

        if len(results) == top_k:
            break

    return results


if __name__ == "__main__":

    question = input("\nEnter your question: ").strip()

    if not question:
        raise ValueError("Question cannot be empty.")

    results = retrieve(question)

    print("\n========== RETRIEVAL RESULTS ==========")

    for rank, result in enumerate(results, start=1):

        print(f"\nRESULT {rank}")
        print("-" * 60)

        print("Similarity:", round(result["score"], 4))
        print("Company:", result["company"])
        print("Financial year:", result["financial_year"])
        print("Source:", result["source_file"])
        print("Page:", result["page_number"])
        print("Chunk ID:", result["chunk_id"])

        print("\nRetrieved passage:")
        print(result["text"])

    print("\n=======================================")
