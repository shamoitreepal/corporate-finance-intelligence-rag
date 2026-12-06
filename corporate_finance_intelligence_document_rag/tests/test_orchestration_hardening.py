from src.orchestration.query_router import classify_query
from src.orchestration.answer_orchestrator import AnswerOrchestrator


def test_metric_extraction_prefers_revenue_growth():
    result = classify_query("What was TCS revenue growth in FY2025?")
    assert result["metric"] == "revenue_growth_pct"
    assert result["route"] == "NUMERIC"


def test_out_of_scope_year_abstains():
    result = classify_query("What was TCS revenue in FY2030?")
    assert result["route"] == "UNSUPPORTED"
    assert result["out_of_scope"] is True


def test_numeric_intent_without_metric_does_not_guess():
    result = classify_query("Compare TCS and Infosys performance in FY2025")
    assert result["route"] == "UNSUPPORTED"
    assert result["reason"] == "numeric_metric_not_identified"


def test_orchestrator_retries_once_then_returns_validated_answer():
    class Assembler:
        def __init__(self):
            self.calls = 0
        def __call__(self, question, numeric, documents, validation_feedback=None):
            self.calls += 1
            if self.calls == 1:
                return "Revenue was 101."
            return "Revenue was 100."

    assembler = Assembler()
    orchestrator = AnswerOrchestrator(
        numeric_engine=lambda route, question: [{"metric":"revenue","value":100}],
        answer_assembler=assembler,
    )
    result = orchestrator.answer("What was TCS revenue in FY2025?")
    assert result["answer"] == "Revenue was 100."
    assert result["validation"]["valid"] is True
    assert result["validation_attempts"] == 2


def test_orchestrator_abstains_after_two_validation_failures():
    orchestrator = AnswerOrchestrator(
        numeric_engine=lambda route, question: [{"metric":"revenue","value":100}],
        answer_assembler=lambda question, numeric, documents: "Revenue was 999.",
    )
    result = orchestrator.answer("What was TCS revenue in FY2025?")
    assert result["abstained"] is True
    assert result["validation"]["valid"] is False


def test_citation_and_numeric_accuracy_metrics():
    from evaluation.metrics import citation_accuracy, numeric_accuracy, evaluate_human_qa

    assert citation_accuracy(["chunk1", "chunk2"], ["chunk1"]) == 0.5
    assert numeric_accuracy([100, 20.0], [100, 20.0]) == 1.0
    result = evaluate_human_qa([
        {"faithful": True, "citation_accurate": True, "relevant": True, "abstention_correct": False},
        {"faithful": True, "citation_accurate": False, "relevant": True, "abstention_correct": True},
    ])
    assert result["faithful_rate"] == 1.0
    assert result["citation_accurate_rate"] == 0.5


def test_known_out_of_scope_company_is_rejected():
    result = classify_query("What was Microsoft revenue in FY2025?")
    assert result["route"] == "UNSUPPORTED"
    assert result["reason"] == "company_out_of_scope"


def test_orchestrator_abstains_on_low_confidence_retrieval():
    from src.orchestration.answer_orchestrator import LowConfidenceRetrieval

    orchestrator = AnswerOrchestrator(
        document_engine=lambda route, question: (_ for _ in ()).throw(
            LowConfidenceRetrieval("score below threshold")
        ),
        answer_assembler=lambda question, numeric, documents: "Should not be called",
    )
    result = orchestrator.answer("What risks did TCS identify in FY2025?")
    assert result["abstained"] is True
    assert result["abstention_reason"] == "low_retrieval_confidence"


def test_answer_validator_requires_resolvable_citation_and_allows_page_in_citation():
    from src.orchestration.answer_validator import validate_answer

    valid = validate_answer(
        "Revenue was 100 crore [TCS, FY2025, MD&A, PDF p. 42].",
        [100], ["TCS, FY2025, MD&A, PDF p. 42"], require_citations=True,
    )
    assert valid["valid"] is True
    invalid = validate_answer(
        "Management said revenue rose [fake_chunk].",
        [], ["real_chunk"], require_citations=True,
    )
    assert invalid["valid"] is False
    assert invalid["invalid_citations"] == ["fake_chunk"]


def test_free_cash_flow_amount_and_margin_are_distinguished():
    amount = classify_query("What was TCS free cash flow in FY2025?")
    margin = classify_query("What was TCS free cash flow margin in FY2025?")
    assert amount["metric"] == "free_cash_flow"
    assert margin["metric"] == "fcf_margin_pct"


def test_router_distinguishes_total_debt_borrowings_and_capex():
    assert classify_query("What was TCS total debt in FY2025?")["metric"] == "total_debt"
    assert classify_query("What were TCS borrowings in FY2025?")["metric"] == "borrowings"
    assert classify_query("What was TCS capex in FY2025?")["metric"] == "capital_expenditure"


def test_document_route_abstains_when_retrieval_returns_no_passages():
    orchestrator = AnswerOrchestrator(
        document_engine=lambda route, question: [],
        answer_assembler=lambda question, numeric, documents: "Must not be called",
    )
    result = orchestrator.answer("What risks did TCS identify in FY2025?")
    assert result["abstained"] is True
    assert result["abstention_reason"] == "no_document_evidence"
