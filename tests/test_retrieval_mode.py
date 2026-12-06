from src.rag import hybrid_retrieval as retrieval


def test_dense_is_default_and_does_not_call_bm25(monkeypatch):
    dense = [{"chunk_id": "d1", "score": 0.9}]
    monkeypatch.setattr(retrieval, "load_configs", lambda root: {"model": {"retrieval": {"mode": "dense"}}})
    monkeypatch.setattr(retrieval, "semantic_retrieve", lambda *args, **kwargs: dense)
    monkeypatch.setattr(
        retrieval, "retrieve_bm25",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("BM25 should not run in dense mode")),
    )
    assert retrieval.hybrid_retrieve("question", top_k=1) == dense


def test_hybrid_mode_fuses_dense_and_bm25_with_rrf(monkeypatch):
    dense = [
        {"chunk_id": "shared", "score": 0.9},
        {"chunk_id": "dense-only", "score": 0.8},
    ]
    bm25 = [
        {"chunk_id": "shared", "score": 4.2},
        {"chunk_id": "bm25-only", "score": 3.1},
    ]
    monkeypatch.setattr(
        retrieval, "load_configs",
        lambda root: {"model": {"retrieval": {
            "mode": "hybrid", "dense_top_n": 10, "bm25_top_n": 10,
            "rrf_k": 60, "dense_weight": 1.0, "bm25_weight": 1.0,
        }}},
    )
    monkeypatch.setattr(retrieval, "semantic_retrieve", lambda *args, **kwargs: dense)
    monkeypatch.setattr(retrieval, "retrieve_bm25", lambda *args, **kwargs: bm25)
    results = retrieval.hybrid_retrieve("question", top_k=3)
    assert results[0]["chunk_id"] == "shared"
    assert results[0]["retrieval_sources"] == ["dense", "bm25"]
    assert {row["chunk_id"] for row in results} == {"shared", "dense-only", "bm25-only"}
