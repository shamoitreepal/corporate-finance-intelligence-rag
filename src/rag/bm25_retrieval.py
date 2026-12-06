
"""Filtered BM25 retrieval from the persisted tokenised chunk corpus."""
from __future__ import annotations

import pickle
import re
from functools import lru_cache
from pathlib import Path

from src.utils.config import load_configs

ROOT = Path(__file__).resolve().parents[2]
TOP_K = 5


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z]+(?:'[a-z]+)?|\d+(?:\.\d+)?", text.lower())


@lru_cache(maxsize=2)
def _load_payload(index_path: str, modified_time: float):
    """Load and cache the persisted BM25 payload."""
    with Path(index_path).open("rb") as f:
        return pickle.load(f)


# Domain-specific evidence cues prevent broad governance mentions from outranking
# passages that actually describe cybersecurity exposures, controls or responses.
_CYBER_QUERY_RE = re.compile(
    r"\bcyber(?:security)?\b|\binformation security\b", re.I
)
_CYBER_MARKER_RE = re.compile(
    r"\bcyber(?:security)?\b|\bcyber[\s-]+security\b|\binformation security\b",
    re.I,
)

# Direct risk/exposure evidence: these phrases describe an actual threat,
# attack, breach, vulnerability, incident, or operational consequence.
_CYBER_DIRECT_PATTERNS = tuple(re.compile(pattern, re.I) for pattern in (
    r"\bcyber[\s-]+attacks?\b", r"\bcyber[\s-]+threats?\b",
    r"\bcyber[\s-]+risk(?:s)?\b", r"\bsecurity breaches?\b",
    r"\bdata breaches?\b", r"\bphishing\b", r"\bransomware\b",
    r"\bmalware\b", r"\bvulnerabilit\w*\b", r"\bsecurity incidents?\b",
    r"\bunauthori[sz]ed access\b", r"\bthreat landscape\b",
    r"\bcyber resilience\b", r"\bcyber[\s-]+crisis\b",
    r"\bcyber[\s-]+threat intelligence\b",
    r"\bcybersecurity\b.{0,180}\b(?:increase costs?|impact revenue|disrupt operations?|business continuity)\b",
))

# Governance/control evidence is useful, but should rank below direct
# descriptions of exposures and actual mitigations.
_CYBER_GOVERNANCE_PATTERNS = tuple(re.compile(pattern, re.I) for pattern in (
    r"\bcyber[\s-]+security (?:risk )?sub[\s-]+committee\b",
    r"\bcyber[\s-]+security (?:risk )?committee\b",
    r"\bcyber[\s-]+security risks?\b",
    r"\binformation security council\b",
    r"\bcyber[\s-]+security (?:strategy|framework|policy|policies)\b",
    r"\bcyber[\s-]+security (?:controls?|oversight|governance)\b",
    r"\bsecurity awareness\b", r"\bsecurity by design\b",
    r"\bencryption\b", r"\bbackup and recovery\b",
    r"\bcyber[\s-]+risk assessment\b",
    r"\bdata protection controls?\b",
))

# A passing mention of cyber in a broad governance or opportunity paragraph
# is not sufficient evidence for a question about cybersecurity risks.
_CYBER_CONTEXT_PATTERNS = tuple(re.compile(pattern, re.I) for pattern in (
    r"\bcyber[\s-]+security foundations?\b",
    r"\bdata (?:and|&) cyber[\s-]*security foundations?\b",
    r"\bdata (?:and|&) cybersecurity foundations?\b",
    r"\bai[\s-]+enabled cyber[\s-]+security\b",
    r"\bcyber[\s-]+security services?\b",
))


def _cybersecurity_detail_count(text: str) -> int:
    """Count distinct direct and control-related cybersecurity evidence cues."""
    value = str(text or "")
    return sum(bool(pattern.search(value)) for pattern in (
        _CYBER_DIRECT_PATTERNS + _CYBER_GOVERNANCE_PATTERNS
    ))


def _cybersecurity_evidence_tier(text: str) -> int:
    """Classify evidence: 2=direct risk, 1=governance/control, 0=incidental."""
    value = str(text or "")
    if not _CYBER_MARKER_RE.search(value):
        return 0
    if any(pattern.search(value) for pattern in _CYBER_DIRECT_PATTERNS):
        return 2
    if any(pattern.search(value) for pattern in _CYBER_GOVERNANCE_PATTERNS):
        return 1
    return 0


def _is_cybersecurity_evidence(text: str) -> bool:
    """True when a passage contains direct or governance-level cyber evidence."""
    return _cybersecurity_evidence_tier(text) > 0


_CYBER_BOILERPLATE_PATTERNS = tuple(re.compile(pattern, re.I) for pattern in (
    r"\bforward[- ]looking statements?\b",
    r"\bsafe harbor\b",
    r"\bactual results? (?:may|could|might|will) differ\b",
    r"\bno assurance (?:is )?given\b",
    r"\bglossary of (?:terms|abbreviations)\b",
    r"\bmeans? (?:a|an|the) (?:centralised|centralized|dedicated) (?:team|function|facility)\b",
    r"\bis defined as\b",
))


def _is_cybersecurity_boilerplate(text: str) -> bool:
    """Identify disclaimer/glossary passages, not substantive risk disclosures."""
    value = str(text or "")
    return any(pattern.search(value) for pattern in _CYBER_BOILERPLATE_PATTERNS)


def _bm25_scores(corpus: list[list[str]], query_tokens: list[str], k1: float = 1.5, b: float = 0.75):
    """Small, dependency-free Okapi BM25 scorer used when rank-bm25 is absent."""
    import math
    if not corpus:
        return []
    document_count = len(corpus)
    lengths = [len(tokens) for tokens in corpus]
    average_length = sum(lengths) / document_count if document_count else 0.0
    document_frequency = {}
    term_frequencies = []
    for tokens in corpus:
        frequencies = {}
        for token in tokens:
            frequencies[token] = frequencies.get(token, 0) + 1
        term_frequencies.append(frequencies)
        for token in frequencies:
            document_frequency[token] = document_frequency.get(token, 0) + 1

    scores = []
    for frequencies, length in zip(term_frequencies, lengths):
        score = 0.0
        for token in query_tokens:
            frequency = frequencies.get(token, 0)
            if not frequency:
                continue
            df = document_frequency.get(token, 0)
            inverse_document_frequency = math.log(
                1.0 + (document_count - df + 0.5) / (df + 0.5)
            )
            denominator = frequency + k1 * (
                1.0 - b + b * (length / average_length if average_length else 0.0)
            )
            score += inverse_document_frequency * (
                frequency * (k1 + 1.0) / denominator
            )
        scores.append(float(score))
    return scores


def retrieve_bm25(
    question,
    top_k=TOP_K,
    company=None,
    financial_year=None,
    section=None,
    repo_root: str | Path = ROOT,
):
    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    if top_k < 1:
        raise ValueError("top_k must be positive.")

    config = load_configs(repo_root)["model"]["index"]
    index_path = config["bm25_file"]

    if not index_path.exists():
        raise FileNotFoundError(
            f"BM25 index not found: {index_path}. "
            "Run python -m src.rag.build_bm25_index."
        )

    payload = _load_payload(
        str(index_path),
        index_path.stat().st_mtime,
    )

    chunks = payload.get("chunks", [])

    # Filter metadata before constructing/scoring the BM25 candidate corpus.
    candidates = []

    for chunk in chunks:
        if company and str(chunk.get("company", "")).casefold() != company.casefold():
            continue

        if financial_year and str(chunk.get("financial_year", "")).casefold() != financial_year.casefold():
            continue

        if section and str(chunk.get("section", "")).casefold() != section.casefold():
            continue

        candidates.append(chunk)

    if not candidates:
        return []

    corpus = [row["tokens"] for row in candidates]

    if not any(corpus):
        return []

    query_tokens = tokenize(question)
    try:
        from rank_bm25 import BM25Okapi
    except ImportError:
        scores = _bm25_scores(corpus, query_tokens)
    else:
        model = BM25Okapi(corpus)
        scores = model.get_scores(query_tokens)

    # Cybersecurity queries use a two-level evidence policy: direct exposure
    # and impact descriptions rank before governance/control disclosures.
    # Incidental mentions (e.g. generic innovation or board text) are removed.
    adjusted_scores = [float(score) for score in scores]
    evidence_tiers = [0] * len(candidates)
    if _CYBER_QUERY_RE.search(question):
        focused_positions = []
        for i, row in enumerate(candidates):
            tier = _cybersecurity_evidence_tier(row.get("text", ""))
            if tier:
                focused_positions.append(i)
                evidence_tiers[i] = tier
        if focused_positions:
            # Remove boilerplate only when substantive cyber evidence exists.
            # This prevents a glossary/disclaimer from displacing useful evidence,
            # while retaining it as a fallback if the corpus has nothing better.
            substantive_positions = [
                i for i in focused_positions
                if not _is_cybersecurity_boilerplate(candidates[i].get("text", ""))
            ]
            if substantive_positions:
                focused_positions = substantive_positions
            candidates = [candidates[i] for i in focused_positions]
            adjusted_scores = [adjusted_scores[i] for i in focused_positions]
            evidence_tiers = [evidence_tiers[i] for i in focused_positions]

    ranked = sorted(
        range(len(candidates)),
        key=lambda i: (
            evidence_tiers[i],
            adjusted_scores[i] + min(
                _cybersecurity_detail_count(candidates[i].get("text", "")), 8
            ) * 0.15 if _CYBER_QUERY_RE.search(question) else adjusted_scores[i],
        ),
        reverse=True,
    )

    results = []

    for position in ranked[:top_k]:
        row = candidates[position]

        results.append({
            "score": float(adjusted_scores[position]),
            "chunk_id": row["chunk_id"],
            "document_id": row.get("document_id"),
            "company": row["company"],
            "ticker": row.get("ticker"),
            "financial_year": row["financial_year"],
            "source_file": row["source_file"],
            "page_number": row.get(
                "page_number",
                row.get("page_start"),
            ),
            "page_start": row.get(
                "page_start",
                row.get("page_number"),
            ),
            "page_end": row.get(
                "page_end",
                row.get("page_number"),
            ),
            "printed_page": row.get("printed_page"),
            "section": row.get("section"),
            "document_type": row.get("document_type"),
            "text": row["text"],
        })

    return results
