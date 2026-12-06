
"""Evidence-constrained Gemini answer assembly with a local evidence-hash cache."""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import date
from pathlib import Path
from typing import Any


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def evidence_hash(question: str, numeric_evidence: list, document_evidence: list) -> str:
    payload = {
        "prompt_version": "3",
        "question": question,
        "numeric_evidence": numeric_evidence,
        "document_evidence": document_evidence,
    }
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


def _numeric_values(value: Any, key: str = "") -> list[float]:
    allowed_keys = {
        "value", "value_crore", "value_as_printed", "peer_median",
        "deviation_from_median", "rank_descending", "peer_rank", "peer_count",
        "peer_z_score", "score", "observed", "baseline",
    }
    found: list[float] = []

    if isinstance(value, dict):
        for child_key, child in value.items():
            if child_key in allowed_keys and isinstance(child, (int, float)):
                found.append(float(child))
            elif isinstance(child, (dict, list, tuple)):
                found.extend(_numeric_values(child, child_key))

    elif isinstance(value, (list, tuple)):
        for child in value:
            found.extend(_numeric_values(child))

    return found


def _citation_map(document_evidence: list[dict]) -> dict[str, str]:
    result = {}

    for item in document_evidence:
        chunk_id = item.get("chunk_id")
        if not chunk_id:
            continue

        result[chunk_id] = (
            f"{item.get('company', 'Unknown company')}, "
            f"{item.get('financial_year', 'Unknown FY')}, "
            f"{item.get('section', 'section not tagged')}, "
            f"PDF p. {item.get('page_start', item.get('page_number', 'unknown'))}"
        )

    return result


def document_numbers_from_evidence(
    document_evidence: list[dict],
) -> list[float]:
    """Extract numeric values explicitly present in retrieved document passages."""
    pattern = re.compile(
        r"(?<![A-Za-z])[-+]?(?:₹\s*)?\d[\d,]*(?:\.\d+)?%?"
    )

    numbers: list[float] = []

    for item in document_evidence:
        text = item.get("text", "")

        for match in pattern.finditer(text):
            token = (
                match.group()
                .replace(",", "")
                .replace("₹", "")
                .replace("%", "")
                .strip()
            )

            try:
                numbers.append(float(token))
            except ValueError:
                continue

    return numbers


def build_prompt(
    question: str,
    numeric_evidence: list[dict],
    document_evidence: list[dict],
    validation_feedback: str | None = None,
) -> str:

    numeric_json = _canonical_json(numeric_evidence)

    docs = []

    for item in document_evidence:
        docs.append({
            "citation_id": item.get("chunk_id"),
            "company": item.get("company"),
            "financial_year": item.get("financial_year"),
            "document_type": item.get("document_type"),
            "section": item.get("section"),
            "pdf_page": item.get(
                "page_start",
                item.get("page_number"),
            ),
            "printed_page": item.get("printed_page"),
            "passage": item.get("text"),
        })

    document_json = _canonical_json(docs)

    feedback = (
        f"\nVALIDATION FEEDBACK FROM PREVIOUS ATTEMPT: "
        f"{validation_feedback}\n"
        if validation_feedback else ""
    )

    return f"""You are a corporate financial research assistant.
Answer only from the evidence below.

NON-NEGOTIABLE RULES:

- Never invent, estimate, recall or calculate a financial number.
- Financial amounts and calculated financial metrics must exactly match NUMERIC EVIDENCE.
- For DOCUMENT-only questions, numerical details may be used only when explicitly present in DOCUMENT EVIDENCE.
- Never invent or calculate numerical claims.
- If a requested financial figure is absent from NUMERIC EVIDENCE, state that it is unavailable.
- Qualitative explanations must be supported by DOCUMENT EVIDENCE.
- EVERY factual sentence in MANAGEMENT DISCLOSURES and ANALYST INTERPRETATION that relies on a document passage MUST end with at least one exact citation in this format: [exact_chunk_id].
- Copy the citation ID character-for-character from the DOCUMENT EVIDENCE field named citation_id. Never cite the company, page number, section name, or a rewritten label in place of the chunk ID.
- A citation must be attached to the sentence it supports, before the final punctuation or immediately after it. Example: The report describes board-level cybersecurity oversight [INFY_FY2025_annual_report_125_34].
- If a sentence is supported by multiple passages, include each exact ID in its own square-bracket pair.
- Do not write any document-derived factual sentence without a citation. If no passage supports a claim, omit the claim or state that the retrieved evidence does not establish it.
- Do not invent citations, company names, financial years, sections or page numbers. Do not use footnote-style, author-date, or other citation formats.
- Distinguish PBT margin, PAT margin and operating margin.
- Do not imply that anomaly flags establish fraud or misconduct.
- State limitations and missing evidence explicitly.
- For a question needing both kinds of evidence, keep calculated findings distinct from management disclosures.

Use exactly these headings:

### Calculated findings
### Management disclosures
### Analyst interpretation

If a section has no supporting evidence, say so instead of filling it with general knowledge.

CITATION IDS YOU ARE ALLOWED TO USE:
{_canonical_json([item.get("chunk_id") for item in document_evidence if item.get("chunk_id")])}

FINAL CHECK BEFORE RESPONDING:
- Confirm that every document-derived factual sentence ends with one or more exact [chunk_id] citations.
- Confirm that every cited ID appears in the allowed citation ID list above.
- If you cannot satisfy both checks, say that the retrieved evidence is insufficient; do not produce uncited claims.

{feedback}

QUESTION:
{question}

NUMERIC EVIDENCE (authoritative for financial amounts and calculated metrics):
{numeric_json}

DOCUMENT EVIDENCE (authoritative for qualitative claims and document-specific details):
{document_json}
"""


class GeminiAnswerAssembler:
    """Callable answer assembler with evidence-hash caching and API cost controls."""

    def __init__(
        self,
        *,
        model_name: str,
        api_key_env: str = "GEMINI_API_KEY",
        cache_dir: str | Path,
        max_output_tokens: int,
        max_calls_per_day: int,
        temperature: float = 0.0,
        cache_enabled: bool = True,
    ):

        if not model_name:
            raise ValueError("Gemini model_name must be configured before use.")

        if not max_output_tokens or max_output_tokens <= 0:
            raise ValueError("max_output_tokens must be a positive integer.")

        if not max_calls_per_day or max_calls_per_day <= 0:
            raise ValueError("max_calls_per_day must be a positive integer.")

        self.model_name = model_name
        self.api_key_env = api_key_env
        self.cache_dir = Path(cache_dir)
        self.max_output_tokens = int(max_output_tokens)
        self.max_calls_per_day = int(max_calls_per_day)
        self.temperature = float(temperature)
        self.cache_enabled = bool(cache_enabled)

    def _cached(self, key: str):
        path = self.cache_dir / f"{key}.json"

        if path.exists():
            return json.loads(
                path.read_text(encoding="utf-8")
            ).get("answer")

        return None

    def _save_cache(self, key: str, answer: str):
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        path = self.cache_dir / f"{key}.json"
        temporary = path.with_suffix(".tmp")

        temporary.write_text(
            json.dumps({"answer": answer}, ensure_ascii=False),
            encoding="utf-8",
        )

        temporary.replace(path)

    def _check_daily_cap(self):
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        path = self.cache_dir / f"usage-{date.today().isoformat()}.json"

        usage = (
            json.loads(path.read_text(encoding="utf-8"))
            if path.exists()
            else {"calls": 0}
        )

        if usage["calls"] >= self.max_calls_per_day:
            raise RuntimeError(
                "Configured Gemini daily call cap has been reached."
            )

        return path, usage

    def __call__(
        self,
        question: str,
        numeric_evidence: list[dict],
        document_evidence: list[dict],
        validation_feedback: str | None = None,
    ) -> str:

        base_hash = evidence_hash(
            question,
            numeric_evidence,
            document_evidence,
        )

        key = hashlib.sha256(
            (
                f"{base_hash}|{self.model_name}|"
                f"{self.temperature}|{self.max_output_tokens}"
            ).encode("utf-8")
        ).hexdigest()

        if self.cache_enabled and not validation_feedback:
            cached = self._cached(key)

            if cached is not None:
                return cached

        api_key = os.environ.get(self.api_key_env)

        if not api_key:
            raise RuntimeError(
                f"Environment variable {self.api_key_env} is not set."
            )

        usage_path, usage = self._check_daily_cap()

        try:
            from google import genai
            from google.genai import types

        except ImportError as exc:
            raise RuntimeError(
                "Install google-genai to use Gemini answer generation."
            ) from exc

        client = genai.Client(api_key=api_key)

        prompt = build_prompt(
            question,
            numeric_evidence,
            document_evidence,
            validation_feedback,
        )

        response = client.models.generate_content(
            model=self.model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=self.temperature,
                max_output_tokens=self.max_output_tokens,
            ),
        )

        answer = getattr(response, "text", None)

        if not answer:
            raise RuntimeError("Gemini returned an empty answer.")

        usage["calls"] = int(usage.get("calls", 0)) + 1

        usage_metadata = getattr(response, "usage_metadata", None)

        if usage_metadata is not None:
            usage["prompt_tokens"] = (
                int(usage.get("prompt_tokens", 0))
                + int(getattr(usage_metadata, "prompt_token_count", 0) or 0)
            )

            usage["response_tokens"] = (
                int(usage.get("response_tokens", 0))
                + int(getattr(usage_metadata, "candidates_token_count", 0) or 0)
            )

            usage["total_tokens"] = (
                int(usage.get("total_tokens", 0))
                + int(getattr(usage_metadata, "total_token_count", 0) or 0)
            )

        usage_path.write_text(
            json.dumps(usage),
            encoding="utf-8",
        )

        if self.cache_enabled and not validation_feedback:
            self._save_cache(key, answer)

        return answer


def allowed_numbers_from_evidence(
    numeric_evidence: list[dict],
) -> list[float]:
    return _numeric_values(numeric_evidence)


def valid_citations_from_evidence(
    document_evidence: list[dict],
) -> list[str]:
    return list(_citation_map(document_evidence))


class LocalEvidenceAssembler:
    """Deterministic no-LLM mode: report structured facts and source IDs only."""

    def __call__(
        self,
        question: str,
        numeric_evidence: list[dict],
        document_evidence: list[dict],
        validation_feedback: str | None = None,
    ) -> str:
        lines = ["### Calculated findings"]

        if numeric_evidence:
            for item in numeric_evidence:
                company = item.get("company", "Company not specified")
                year = item.get("financial_year", "FY not specified")
                metric = item.get("metric", "metric not specified")
                value = item.get("value")
                unit = item.get("unit", "")

                if value is None:
                    reason = item.get("missing_reason") or "source value unavailable"
                    lines.append(
                        f"- {company} {year} - {metric}: unavailable ({reason})."
                    )
                else:
                    rendered = (
                        f"{value:g}"
                        if isinstance(value, (int, float))
                        else str(value)
                    )
                    lines.append(
                        f"- {company} {year} - {metric}: {rendered} {unit}."
                    )
        else:
            lines.append(
                "- No structured financial facts were returned for this request."
            )

        lines.extend(["", "### Management disclosures"])

        if document_evidence:
            lines.append(
                "- Retrieved report passages are available in the evidence table; "
                "this local mode does not paraphrase them."
            )
            for item in document_evidence:
                citation = item.get("chunk_id")
                if citation:
                    lines.append(f"- Source passage: [{citation}]")
        else:
            lines.append("- No annual-report passages were retrieved.")

        lines.extend([
            "",
            "### Analyst interpretation",
            "- Not generated in local evidence-only mode. "
            "No unsupported interpretation has been added.",
        ])

        return "\n".join(lines)
