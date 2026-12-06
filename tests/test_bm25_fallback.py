from src.rag.bm25_retrieval import _bm25_scores, tokenize


def test_tokenize_preserves_numeric_terms():
    assert tokenize("Revenue grew 12.5% in FY2025") == ["revenue", "grew", "12.5", "in", "fy", "2025"]


def test_bm25_prefers_document_with_query_terms():
    corpus = [
        ["revenue", "growth", "margin"],
        ["liquidity", "cash", "flow"],
        ["revenue", "revenue", "growth", "growth", "margin"],
    ]
    scores = _bm25_scores(corpus, ["revenue", "growth"])
    assert len(scores) == 3
    assert scores[2] > scores[1]
    assert scores[2] > scores[0]


def test_bm25_returns_zero_for_no_overlap():
    scores = _bm25_scores([["cash", "flow"], ["debt", "equity"]], ["revenue"])
    assert scores == [0.0, 0.0]
