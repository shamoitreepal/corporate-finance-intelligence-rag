from src.rag.section_chunking import section_aware_chunks
from evaluation.metrics import precision_at_k, recall_at_k, reciprocal_rank, evaluate_retrieval

def test_section_chunking_keeps_sections_separate_and_metadata():
    records = [
        {"ticker":"TCS","financial_year":"FY2025","source_file":"a.pdf",
         "page_number":1,"text":"Management Discussion and Analysis\n" + "alpha " * 350},
        {"ticker":"TCS","financial_year":"FY2025","source_file":"a.pdf",
         "page_number":2,"text":"beta " * 350},
        {"ticker":"TCS","financial_year":"FY2025","source_file":"a.pdf",
         "page_number":3,"text":"Risk Management\n" + "risk " * 350},
    ]
    chunks = section_aware_chunks(records, min_tokens=300, max_tokens=500, overlap_tokens=50)
    assert chunks
    assert all(c["section"] in {"management_discussion","risk_management"} for c in chunks)
    assert all(300 <= c["token_count_proxy"] <= 500 for c in chunks)
    assert all(c["page_start"] <= c["page_end"] for c in chunks)
    assert len({c["chunk_id"] for c in chunks}) == len(chunks)

def test_retrieval_metrics():
    assert precision_at_k(["a","x","b"], {"a","b"}, 2) == 0.5
    assert recall_at_k(["a","x","b"], {"a","b"}, 2) == 0.5
    assert reciprocal_rank(["x","b"], {"b"}) == 0.5
    result = evaluate_retrieval([{"retrieved_ids":["a","b"],"relevant_ids":["b"]}], 2)
    assert result["sample_size"] == 1
    assert result["mrr"] == 0.5
