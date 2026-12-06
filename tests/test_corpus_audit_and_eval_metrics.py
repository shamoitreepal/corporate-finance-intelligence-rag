from evaluation.metrics import precision_at_k, recall_at_k, reciprocal_rank
from src.diagnostics.audit_restored_assets import (
    EXPECTED_FINANCIAL_YEARS, EXPECTED_TICKERS, validate_chunk_rows,
)


def _complete_corpus():
    rows = []
    n = 0
    for ticker in sorted(EXPECTED_TICKERS):
        for year in sorted(EXPECTED_FINANCIAL_YEARS):
            n += 1
            rows.append({
                "chunk_id": f"{ticker}_{year}_chunk_{n}",
                "ticker": ticker,
                "company": ticker,
                "financial_year": year,
                "document_id": f"{ticker}_{year}",
                "source_file": f"{ticker}_{year}.pdf",
                "section": "management_discussion",
                "text": "A sufficiently useful annual report passage.",
                "page_start": 10,
                "page_end": 11,
            })
    return rows


def test_corpus_contract_accepts_complete_five_by_five_matrix():
    assert validate_chunk_rows(_complete_corpus()) == []


def test_corpus_contract_rejects_excluded_brsr_section():
    rows = _complete_corpus()
    rows[0]["section"] = "brsr"
    issues = validate_chunk_rows(rows)
    assert any("excluded_or_unknown_section:brsr" in issue for issue in issues)


def test_corpus_contract_rejects_duplicate_chunk_ids():
    rows = _complete_corpus()
    rows[1]["chunk_id"] = rows[0]["chunk_id"]
    assert "duplicate_chunk_ids" in validate_chunk_rows(rows)


def test_corpus_contract_rejects_invalid_page_range():
    rows = _complete_corpus()
    rows[0]["page_start"] = 0
    rows[0]["page_end"] = 0
    assert "row_1_invalid_page_range" in validate_chunk_rows(rows)


def test_retrieval_metrics_do_not_reward_duplicate_chunk_ids():
    assert precision_at_k(["a", "a", "b"], {"a", "b"}, 3) == 2 / 3
    assert recall_at_k(["a", "a", "b"], {"a", "b"}, 3) == 1.0
    assert reciprocal_rank(["x", "a", "a"], {"a"}) == 0.5
