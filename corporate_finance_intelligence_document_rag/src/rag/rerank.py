"""Optional local cross-encoder reranking; only use after gold-set evaluation."""
from __future__ import annotations

class CrossEncoderReranker:
    def __init__(self, model_name: str):
        self.model_name = model_name
        self._model = None

    def _load(self):
        if self._model is None:
            try:
                from sentence_transformers import CrossEncoder
            except ImportError as exc:
                raise RuntimeError(
                    "sentence-transformers is required for cross-encoder reranking."
                ) from exc
            self._model = CrossEncoder(self.model_name)
        return self._model

    def rerank(self, query: str, candidates: list[dict], top_k: int = 5) -> list[dict]:
        if not candidates:
            return []
        model = self._load()
        pairs = [(query, item["text"]) for item in candidates]
        scores = model.predict(pairs)
        ranked = []
        for item, score in zip(candidates, scores):
            ranked.append({**item, "rerank_score": float(score)})
        return sorted(ranked, key=lambda x: x["rerank_score"], reverse=True)[:top_k]
