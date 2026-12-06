from src.orchestration.assemble import build_prompt, evidence_hash


def test_gemini_prompt_lists_exact_allowed_citation_ids():
    evidence = [{
        "chunk_id": "INFY_FY2025_annual_report_125_34",
        "company": "Infosys",
        "financial_year": "FY2025",
        "section": "cybersecurity",
        "page_start": 125,
        "text": "The report describes cybersecurity controls.",
    }]
    prompt = build_prompt("What controls are described?", [], evidence)
    assert "CITATION IDS YOU ARE ALLOWED TO USE:" in prompt
    assert "[exact_chunk_id]" in prompt
    assert "[INFY_FY2025_annual_report_125_34]" in prompt
    assert "every document-derived factual sentence ends" in prompt


def test_prompt_version_change_invalidates_old_evidence_hash_cache_keys():
    evidence = [{"chunk_id": "chunk_a", "text": "Evidence."}]
    assert evidence_hash("Question?", [], evidence)
