"""Deterministic checks for numeric grounding and citation resolution."""
from __future__ import annotations

import re
from collections.abc import Iterable

# Numbers inside square-bracket citations are excluded from numeric scanning.
NUMBER_RE = re.compile(r"(?<![A-Za-z0-9])[-+]?(?:₹\s*)?\d[\d,]*(?:\.\d+)?%?")


def _normalise_number(token: str) -> float | None:
    cleaned = token.replace(",", "").replace("₹", "").replace("%", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def validate_answer(
    answer: str,
    allowed_numbers: Iterable[float],
    valid_citation_ids: Iterable[str],
    tolerance: float = 0.011,
    require_citations: bool = False,
) -> dict:
    """Require every factual numeric token and citation to resolve to evidence.

    Citation payloads are ignored by the numeric scanner, because their page
    numbers and FY labels are provenance metadata rather than answer claims.
    Ordered-list prefixes are also ignored.
    """
    if tolerance < 0:
        raise ValueError("tolerance cannot be negative")
    allowed = []
    for item in allowed_numbers:
        if item is None:
            continue
        try:
            allowed.append(float(item))
        except (TypeError, ValueError):
            continue
    citations = set(valid_citation_ids)
    answer_without_citations = re.sub(r"\[[^\]]*\]", "", answer)
    found_numbers, unmatched = [], []
    for match in NUMBER_RE.finditer(answer_without_citations):
        token = match.group()
        prefix = answer_without_citations[:match.start()]
        line_prefix = prefix.rsplit("\n", 1)[-1]
        # Ignore Markdown ordered-list numbering, e.g. "1. Calculated findings".
        if re.fullmatch(r"\s*\d+", line_prefix) and token.endswith("."):
            continue
        value = _normalise_number(token)
        if value is None:
            continue
        found_numbers.append(value)
        if not any(abs(value - candidate) <= tolerance for candidate in allowed):
            unmatched.append({"token": token, "value": value})

    citation_tokens = [
        token.strip() for token in re.findall(r"\[([^\[\]]+)\]", answer)
    ]
    invalid_citations = [token for token in citation_tokens if token not in citations]
    citation_required_missing = bool(require_citations and not citation_tokens)
    return {
        "valid": not unmatched and not invalid_citations and not citation_required_missing,
        "unmatched_numbers": unmatched,
        "invalid_citations": invalid_citations,
        "numbers_checked": len(found_numbers),
        "citations_checked": len(citation_tokens),
        "citation_required_missing": citation_required_missing,
    }
