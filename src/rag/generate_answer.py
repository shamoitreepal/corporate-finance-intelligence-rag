"""Backward-compatible entry point to the validated project orchestrator.

All new answers must pass through the NUMERIC/DOCUMENT/HYBRID/UNSUPPORTED
router and the numeric/citation validator. This module no longer runs a
separate unvalidated Gemini prompt path.
"""
from __future__ import annotations

from src.orchestration.factory import build_orchestrator


def generate_answer(question: str) -> str:
    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")
    result = build_orchestrator().answer(question)
    return result.get("answer") or (
        "Evidence was retrieved, but no answer assembler is configured."
    )


if __name__ == "__main__":
    question = input("Enter your financial research question: ").strip()
    print(generate_answer(question))
