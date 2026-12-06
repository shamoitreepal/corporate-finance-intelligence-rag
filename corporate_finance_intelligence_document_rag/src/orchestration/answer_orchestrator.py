
"""Four-route orchestration with deterministic evidence validation and abstention."""
from __future__ import annotations

import inspect
from typing import Any

from src.orchestration.answer_validator import validate_answer
from src.orchestration.query_router import classify_query

from src.orchestration.assemble import (
    allowed_numbers_from_evidence,
    document_numbers_from_evidence,
    valid_citations_from_evidence,
)


class LowConfidenceRetrieval(RuntimeError):
    """Raised when retrieval confidence is below the configured evidence threshold."""


class AnswerOrchestrator:

    def __init__(
        self,
        numeric_engine=None,
        document_engine=None,
        answer_assembler=None,
        *,
        max_validation_attempts: int = 2,
    ):

        if max_validation_attempts < 1:
            raise ValueError(
                "max_validation_attempts must be at least one."
            )

        self.numeric_engine = numeric_engine
        self.document_engine = document_engine
        self.answer_assembler = answer_assembler
        self.max_validation_attempts = max_validation_attempts

    def _assemble(
        self,
        question,
        numeric,
        documents,
        feedback=None,
    ):

        assembler = self.answer_assembler
        signature = inspect.signature(assembler)

        accepts_feedback = (
            "validation_feedback" in signature.parameters
            or any(
                p.kind == inspect.Parameter.VAR_KEYWORD
                for p in signature.parameters.values()
            )
        )

        if accepts_feedback:
            return assembler(
                question,
                numeric,
                documents,
                validation_feedback=feedback,
            )

        return assembler(
            question,
            numeric,
            documents,
        )

    def answer(self, question: str) -> dict[str, Any]:

        route = classify_query(question)
        kind = route["route"]

        empty = {
            "numeric_evidence": [],
            "document_evidence": [],
        }

        if kind == "UNSUPPORTED":
            return {
                **empty,
                "route": kind,
                "route_details": route,
                "answer": (
                    "I cannot answer this request within the project's "
                    "supported company, period and financial-research scope."
                ),
                "validation": None,
                "abstained": True,
            }

        numeric, documents = [], []

        if kind in ("NUMERIC", "HYBRID"):

            if self.numeric_engine is None:
                raise RuntimeError(
                    "Numeric route selected but no numeric engine was configured."
                )

            numeric = self.numeric_engine(route, question) or []

        if kind in ("DOCUMENT", "HYBRID"):

            if self.document_engine is None:
                raise RuntimeError(
                    "Document route selected but no document engine was configured."
                )

            try:
                documents = self.document_engine(route, question) or []

            except LowConfidenceRetrieval as exc:
                return {
                    "route": kind,
                    "route_details": route,
                    "numeric_evidence": numeric,
                    "document_evidence": [],
                    "answer": (
                        "I am abstaining because the retrieved evidence "
                        "did not meet the configured confidence threshold: "
                        f"{exc}"
                    ),
                    "validation": None,
                    "abstained": True,
                    "abstention_reason": "low_retrieval_confidence",
                }

        if kind in {"DOCUMENT", "HYBRID"} and not documents:
            return {
                "route": kind,
                "route_details": route,
                "numeric_evidence": numeric,
                "document_evidence": [],
                "answer": (
                    "I am abstaining because no eligible annual-report "
                    "passages were retrieved for this question."
                ),
                "validation": None,
                "abstained": True,
                "abstention_reason": "no_document_evidence",
            }

        base = {
            "route": kind,
            "route_details": route,
            "numeric_evidence": numeric,
            "document_evidence": documents,
        }

        if self.answer_assembler is None:
            return {
                **base,
                "answer": None,
                "validation": None,
                "abstained": False,
            }

        # Structured numerical evidence is authoritative for financial metrics.
        allowed_numbers = allowed_numbers_from_evidence(numeric)

        # Document-only answers may use numbers explicitly present in the
        # retrieved passages, such as standards, dates and report details.
        if kind == "DOCUMENT":
            allowed_numbers.extend(
                document_numbers_from_evidence(documents)
            )

        valid_citations = valid_citations_from_evidence(documents)

        feedback = None
        last_validation = None
        answer = None

        for attempt in range(self.max_validation_attempts):

            answer = self._assemble(
                question,
                numeric,
                documents,
                feedback,
            )

            last_validation = validate_answer(
                answer or "",
                allowed_numbers,
                valid_citations,
                require_citations=(
                    kind in ("DOCUMENT", "HYBRID")
                    and bool(documents)
                ),
            )

            if last_validation["valid"]:
                return {
                    **base,
                    "answer": answer,
                    "validation": last_validation,
                    "validation_attempts": attempt + 1,
                    "abstained": False,
                }

            feedback = (
                "The previous answer failed deterministic grounding validation. "
                f"Unmatched numbers: {last_validation['unmatched_numbers']}. "
                f"Invalid citations: {last_validation['invalid_citations']}. "
                "Remove unsupported claims and cite only supplied chunk IDs."
            )

        return {
            **base,
            "answer": (
                "I am abstaining because the generated response could not be "
                "validated against the supplied financial outputs and retrieved citations."
            ),
            "validation": last_validation,
            "validation_attempts": self.max_validation_attempts,
            "abstained": True,
        }
