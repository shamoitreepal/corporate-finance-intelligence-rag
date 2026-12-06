"""Small, dependency-light metrics for manually curated RAG evaluations."""
from __future__ import annotations
from typing import Iterable, Mapping, Sequence, Any


def precision_at_k(retrieved_ids: Sequence[Any], relevant_ids: Iterable[Any], k: int) -> float:
    if k <= 0:
        return 0.0
    relevant = set(relevant_ids)
    ranked = list(retrieved_ids[:k])
    if not ranked:
        return 0.0
    # A duplicate chunk can occupy a rank, but it cannot earn a second hit.
    unique_relevant = {item for item in ranked if item in relevant}
    return len(unique_relevant) / len(ranked)


def recall_at_k(retrieved_ids: Sequence[Any], relevant_ids: Iterable[Any], k: int) -> float:
    relevant = set(relevant_ids)
    if not relevant or k <= 0:
        return 0.0
    return len(set(retrieved_ids[:k]) & relevant) / len(relevant)


def reciprocal_rank(retrieved_ids: Sequence[Any], relevant_ids: Iterable[Any]) -> float:
    relevant = set(relevant_ids)
    for rank, item in enumerate(retrieved_ids, start=1):
        if item in relevant:
            return 1.0 / rank
    return 0.0


def evaluate_retrieval(samples: Sequence[Mapping[str, Any]], k: int = 5) -> dict[str, float | int]:
    if not samples:
        return {"sample_size": 0, "precision_at_k": 0.0, "recall_at_k": 0.0, "mrr": 0.0}
    p = [precision_at_k(s.get("retrieved_ids", []), s.get("relevant_ids", []), k) for s in samples]
    r = [recall_at_k(s.get("retrieved_ids", []), s.get("relevant_ids", []), k) for s in samples]
    m = [reciprocal_rank(s.get("retrieved_ids", []), s.get("relevant_ids", [])) for s in samples]
    return {"sample_size": len(samples), "precision_at_k": sum(p)/len(p),
            "recall_at_k": sum(r)/len(r), "mrr": sum(m)/len(m)}


def citation_accuracy(retrieved_citations: Sequence[Any], supported_citations: Sequence[Any]) -> float:
    if not retrieved_citations:
        return 0.0
    supported = set(supported_citations)
    return sum(item in supported for item in retrieved_citations) / len(retrieved_citations)


def numeric_accuracy(predicted: Sequence[float], expected: Sequence[float], *, tolerance: float = 1e-9) -> float:
    if len(predicted) != len(expected) or not expected:
        return 0.0
    correct = 0
    for got, want in zip(predicted, expected):
        try:
            correct += abs(float(got) - float(want)) <= tolerance * max(1.0, abs(float(want)))
        except (TypeError, ValueError):
            pass
    return correct / len(expected)


def evaluate_human_qa(samples: Sequence[Mapping[str, Any]]) -> dict[str, float | int]:
    keys = ("faithful", "citation_accurate", "relevant", "abstention_correct")
    result: dict[str, float | int] = {"sample_size": len(samples)}
    for key in keys:
        values = [bool(s[key]) for s in samples if key in s and s[key] is not None]
        result[f"{key}_rate"] = sum(values) / len(values) if values else 0.0
    return result
