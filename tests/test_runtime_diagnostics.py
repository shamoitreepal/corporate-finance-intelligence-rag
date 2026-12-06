from src.diagnostics.check_runtime import build_report


def test_keyword_and_local_answer_capabilities_do_not_require_numpy_or_gemini(tmp_path, monkeypatch):
    from src.diagnostics import check_runtime

    monkeypatch.setattr(check_runtime, "_available", lambda module: module == "yaml")
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs" / "model_config.yaml").write_text(
        "llm:\\n  api_key_env: GEMINI_API_KEY\\n", encoding="utf-8"
    )
    (tmp_path / "data/processed/indexes").mkdir(parents=True)
    (tmp_path / "data/processed/indexes/bm25.pkl").write_bytes(b"placeholder")
    report = build_report(tmp_path)
    assert report["capabilities"]["document_keyword_retrieval"] is True
    assert report["capabilities"]["local_evidence_answering"] is True
    assert report["capabilities"]["document_dense_retrieval"] is False
    assert report["capabilities"]["gemini_answer_generation"] is False
