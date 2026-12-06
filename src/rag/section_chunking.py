"""Section-aware deterministic token chunks for the approved narrative corpus."""
from __future__ import annotations

import re
from collections.abc import Iterable

SECTION_PATTERNS = [
    ("brsr", r"business responsibility and sustainability report|brsr"),
    ("csr", r"corporate social responsibility|csr report"),
    ("management_discussion", r"management discussion|management.?s discussion|md.?a"),
    ("board_report", r"board.?s report|directors.? report"),
    ("risk_management", r"risk management|principal risks|key risks"),
    ("outlook", r"outlook|future prospects"),
    ("liquidity_capex", r"liquidity|capital expenditure|capex"),
]
INCLUDED_SECTIONS = {
    "management_discussion", "board_report", "risk_management",
    "outlook", "liquidity_capex",
}
EXCLUDED_SECTIONS = {"brsr", "csr", "financial_statements"}
COMPANY_TICKERS = {
    "TCS": "TCS", "INFOSYS": "INFY", "WIPRO": "WIPRO",
    "HCLTECH": "HCLT", "TECH_MAHINDRA": "TECHM",
}


def _ticker(record: dict) -> str:
    raw = str(record.get("ticker") or record.get("company") or "")
    return COMPANY_TICKERS.get(raw.upper(), raw)


def detect_section(text: str, current: str = "unclassified") -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines[:20]:
        candidate = re.sub(r"[^a-z0-9 &/'-]", "", line.lower())
        if len(candidate) > 120:
            continue
        for section, pattern in SECTION_PATTERNS:
            if re.search(pattern, candidate):
                return section
        if re.search(
            r"financial statements|statement of profit and loss|"
            r"statement of financial position|statement of cash flows?|balance sheet",
            candidate,
        ):
            return "financial_statements"
    return current


def _tokenise(text: str, tokenizer=None):
    if tokenizer is None:
        # Whitespace fallback is for unit tests; production build_chunks supplies
        # the selected embedding model's tokenizer.
        return re.findall(r"\S+", text)
    return tokenizer.encode(text, add_special_tokens=False)


def _decode(tokens, tokenizer=None) -> str:
    if tokenizer is None:
        return " ".join(tokens)
    return tokenizer.decode(
        tokens, skip_special_tokens=True, clean_up_tokenization_spaces=True
    )


def section_aware_chunks(
    records: Iterable[dict],
    min_tokens: int = 300,
    max_tokens: int = 500,
    overlap_tokens: int = 50,
    tokenizer=None,
):
    if min_tokens <= 0 or max_tokens < min_tokens or overlap_tokens < 0 or overlap_tokens >= max_tokens:
        raise ValueError("Require 0 < min_tokens <= max_tokens and 0 <= overlap < max_tokens.")

    sorted_records = sorted(records, key=lambda r: (
        r.get("ticker") or r.get("company", ""),
        r["financial_year"], r["source_file"], int(r.get("page_number", r.get("pdf_page", 0)))
    ))
    grouped_pages = []
    current_document = None
    current_section = "unclassified"

    for page in sorted_records:
        project_ticker = _ticker(page)
        page_number = int(page.get("page_number", page.get("pdf_page")))
        document_key = (project_ticker, page["financial_year"], page["source_file"])
        if document_key != current_document:
            current_document = document_key
            current_section = "unclassified"

        supplied_section = page.get("section")
        detected = (
            supplied_section if supplied_section and supplied_section != "unclassified"
            else detect_section(page.get("text", ""), current_section)
        )
        if detected != current_section:
            current_section = detected
        if current_section in EXCLUDED_SECTIONS or current_section not in INCLUDED_SECTIONS:
            continue

        item = {**page, "page_number": page_number, "section": current_section}
        key = (
            project_ticker, item["financial_year"], item["source_file"],
            item.get("document_type", "annual_report"), item["section"],
        )
        if grouped_pages and grouped_pages[-1]["key"] == key:
            grouped_pages[-1]["pages"].append(item)
        else:
            grouped_pages.append({"key": key, "pages": [item]})

    output = []
    for group in grouped_pages:
        tokens, token_pages, token_printed_pages = [], [], []
        for page in group["pages"]:
            page_tokens = _tokenise(page.get("text", ""), tokenizer)
            tokens.extend(page_tokens)
            token_pages.extend([int(page["page_number"])] * len(page_tokens))
            token_printed_pages.extend([page.get("printed_page")] * len(page_tokens))
        if not tokens:
            continue
        ticker, fy, source_file, doctype, section = group["key"]
        start, number = 0, 1
        while start < len(tokens):
            end = min(start + max_tokens, len(tokens))
            remaining_after_overlap = len(tokens) - (end - overlap_tokens)
            if 0 < remaining_after_overlap < min_tokens and end < len(tokens):
                end = min(len(tokens) - min_tokens + overlap_tokens, start + max_tokens)
            content = _decode(tokens[start:end], tokenizer)
            page_start, page_end = token_pages[start], token_pages[end - 1]
            output.append({
                "chunk_id": f"{ticker}_{fy}_{doctype}_{page_start}_{number}",
                "document_id": group["pages"][0].get("document_id"),
                "ticker": ticker, "company": ticker, "financial_year": fy,
                "document_type": doctype, "section": section,
                "page_start": page_start, "page_end": page_end,
                "page_number": page_start,
                "printed_page": token_printed_pages[start],
                "printed_page_end": token_printed_pages[end - 1],
                "source_file": source_file, "chunk_number": number,
                "text": content, "token_count": end - start,
                "token_count_proxy": end - start,  # backward-compatible field name
                "tokenizer": getattr(tokenizer, "name_or_path", "whitespace_fallback"),
            })
            if end >= len(tokens):
                break
            start = end - overlap_tokens
            number += 1
    return output
