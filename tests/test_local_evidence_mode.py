from src.orchestration.assemble import LocalEvidenceAssembler
from src.orchestration.answer_validator import validate_answer
from src.orchestration.answer_orchestrator import AnswerOrchestrator


def test_local_assembler_only_uses_supplied_financial_values_and_citations():
    assembler = LocalEvidenceAssembler()
    answer = assembler(
        "What did the report discuss?",
        [{"company":"INFY","financial_year":"FY2025","metric":"revenue",
          "value":123.5,"unit":"INR crore"}],
        [{"chunk_id":"INFY_FY2025_chunk_1"}],
    )
    assert "123.5 INR crore" in answer
    assert "[INFY_FY2025_chunk_1]" in answer
    assert "Not generated in local evidence-only mode" in answer
    result = validate_answer(
        answer, [123.5], ["INFY_FY2025_chunk_1"], require_citations=True
    )
    assert result["valid"] is True


def test_local_assembler_does_not_invent_values_when_evidence_missing():
    answer = LocalEvidenceAssembler()("question", [], [])
    assert "No structured financial facts were returned" in answer
    assert "No annual-report passages were retrieved" in answer
    assert "Not generated in local evidence-only mode" in answer
    result = validate_answer(answer, [], [], require_citations=False)
    assert result["valid"] is True


def test_local_assembler_preserves_missing_reason_without_zero_filling():
    answer = LocalEvidenceAssembler()(
        "question",
        [{"company":"TCS","financial_year":"FY2024","metric":"free_cash_flow",
          "value":None,"unit":"INR crore","missing_reason":"missing_component"}],
        [],
    )
    assert "unavailable (missing_component)" in answer
    assert "0 INR crore" not in answer


def test_orchestrator_uses_local_assembler_for_document_route():
    orchestrator = AnswerOrchestrator(
        document_engine=lambda route, question: [
            {"chunk_id":"WIPRO_FY2025_chunk_1","company":"WIPRO",
             "financial_year":"FY2025","section":"risk_management",
             "page_start":12,"source_file":"Wipro_FY2025.pdf",
             "text":"The company discusses cybersecurity risks."}
        ],
        answer_assembler=LocalEvidenceAssembler(),
    )
    result = orchestrator.answer("What cybersecurity risks does Wipro discuss in FY2025?")
    assert result["route"] == "DOCUMENT"
    assert result["abstained"] is False
    assert result["validation"]["valid"] is True
    assert "[WIPRO_FY2025_chunk_1]" in result["answer"]


def test_numeric_validator_does_not_parse_partial_digits_inside_fy_labels():
    result = validate_answer(
        "INFY FY2025 revenue was 123.5 INR crore.",
        [123.5], [], require_citations=False,
    )
    assert result["valid"] is True
    assert result["numbers_checked"] == 1


def test_factory_can_build_local_mode_without_gemini_credentials(tmp_path):
    from src.orchestration.factory import build_orchestrator
    from src.orchestration.assemble import LocalEvidenceAssembler

    project_root = __import__("pathlib").Path(__file__).resolve().parents[1]
    orchestrator = build_orchestrator(
        project_root, retrieval_mode="bm25", answer_mode="local"
    )
    assert isinstance(orchestrator.answer_assembler, LocalEvidenceAssembler)


def test_factory_rejects_unknown_answer_mode():
    import pytest
    from src.orchestration.factory import build_orchestrator

    project_root = __import__("pathlib").Path(__file__).resolve().parents[1]
    with pytest.raises(ValueError, match="answer_mode"):
        build_orchestrator(project_root, answer_mode="unknown")
