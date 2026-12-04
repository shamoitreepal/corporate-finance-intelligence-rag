
from pathlib import Path
import json
import re

from rank_bm25 import BM25Okapi


# Project paths
ROOT = Path(__file__).resolve().parents[2]

CHUNKS_FILE = ROOT / "data/processed/chunks.jsonl"
METADATA_FILE = ROOT / "data/processed/embedding_index.jsonl"

TOP_K = 5


def tokenize(text):
    """Convert text into lowercase word tokens."""
    return re.findall(r"\b[a-z0-9]+\b", text.lower())


def load_chunks():
    with CHUNKS_FILE.open("r", encoding="utf-8") as file:
        return [
            json.loads(line)
            for line in file
            if line.strip()
        ]


def load_metadata():
    with METADATA_FILE.open("r", encoding="utf-8") as file:
        return {
            record["chunk_id"]: record
            for record in map(json.loads, file)
            if record.get("chunk_id")
        }


def retrieve_bm25(question, top_k=TOP_K, company=None):

    print("\nLoading report chunks...")

    chunks = load_chunks()
    metadata = load_metadata()

    print("Building BM25 search index...")

    tokenized_corpus = [
        tokenize(chunk["text"])
        for chunk in chunks
    ]

    bm25 = BM25Okapi(tokenized_corpus)

    query_tokens = tokenize(question)

    scores = bm25.get_scores(query_tokens)

    ranked_indices = scores.argsort()[::-1]

    results = []

    for position in ranked_indices:

        chunk = chunks[position]
        chunk_id = chunk["chunk_id"]

        record = metadata[chunk_id]

        if company and record["company"].lower() != company.lower():
            continue

        results.append({
            "score": float(scores[position]),
            "chunk_id": chunk_id,
            "company": record["company"],
            "financial_year": record["financial_year"],
            "source_file": record["source_file"],
            "page_number": record["page_number"],
            "text": chunk["text"]
        })

        if len(results) == top_k:
            break

    return results


if __name__ == "__main__":

    question = input("\nEnter your question: ").strip()

    if not question:
        raise ValueError("Question cannot be empty.")

    results = retrieve_bm25(question)

    print("\n========== BM25 RESULTS ==========")

    for rank, result in enumerate(results, start=1):

        print(f"\nRESULT {rank}")
        print("-" * 60)

        print("BM25 score:", round(result["score"], 4))
        print("Company:", result["company"])
        print("Financial year:", result["financial_year"])
        print("Source:", result["source_file"])
        print("Page:", result["page_number"])
        print("Chunk ID:", result["chunk_id"])

        print("\nRetrieved passage:")
        print(result["text"])

    print("\n==================================")
