
from retrieve import retrieve as semantic_retrieve
from bm25_retrieval import retrieve_bm25

TOP_K = 5
CANDIDATE_K = 20
RRF_K = 60


def hybrid_retrieve(question, company=None, financial_year=None):

    print("\nRunning semantic retrieval...")

    semantic_results = semantic_retrieve(
        question,
        top_k=CANDIDATE_K,
        company=company,
        financial_year=financial_year
    )

    print("\nRunning BM25 retrieval...")

    keyword_results = retrieve_bm25(
        question,
        top_k=CANDIDATE_K,
        company=company
    )

    # Combine rankings using Reciprocal Rank Fusion.
    combined = {}

    for results in [semantic_results, keyword_results]:

        for rank, result in enumerate(results, start=1):

            chunk_id = result["chunk_id"]

            if chunk_id not in combined:
                combined[chunk_id] = {
                    **result,
                    "rrf_score": 0.0
                }

            combined[chunk_id]["rrf_score"] += (
                1 / (RRF_K + rank)
            )

    # Apply financial-year filter after merging.
    ranked_results = sorted(
        combined.values(),
        key=lambda x: x["rrf_score"],
        reverse=True
    )

    if financial_year:
        ranked_results = [
            result for result in ranked_results
            if result["financial_year"].lower()
            == financial_year.lower()
        ]

    return ranked_results[:TOP_K]


if __name__ == "__main__":

    question = input("\nEnter your question: ").strip()

    company = input(
        "Company (TCS, Infosys, Wipro, HCLTech, Tech_Mahindra): "
    ).strip()

    financial_year = input(
        "Financial year (e.g. FY2026, press Enter for all): "
    ).strip()

    if not question:
        raise ValueError("Question cannot be empty.")

    results = hybrid_retrieve(
        question,
        company=company or None,
        financial_year=financial_year or None
    )

    print("\n========== HYBRID RETRIEVAL RESULTS ==========")

    for rank, result in enumerate(results, start=1):

        print(f"\nRESULT {rank}")
        print("-" * 60)

        print("RRF score:", round(result["rrf_score"], 5))
        print("Company:", result["company"])
        print("Financial year:", result["financial_year"])
        print("Source:", result["source_file"])
        print("Page:", result["page_number"])
        print("Chunk ID:", result["chunk_id"])

        print("\nRetrieved passage:")
        print(result["text"])

    print("\n==============================================")
