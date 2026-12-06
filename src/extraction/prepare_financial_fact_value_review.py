"""Prepare conservative current/comparative value suggestions for human review.

This is NOT an accounting approval step. It extracts only the first two plausible
amounts from a matched statement-row context, excludes likely note references,
flags OCR corruption and duplicate line-item occurrences, and records whether the
statement page itself shows current/comparative year headings in the expected order.
No row is promoted to a verified validation status.
"""
from __future__ import annotations
import argparse, csv, re
from collections import Counter, defaultdict
from pathlib import Path

# Numeric strings as printed. OCR-confusable glyphs are intentionally not accepted.
NUM_RE = re.compile(r"(?<![A-Za-z0-9])\(?-?\d[\d,]*(?:\.\d+)?\)?(?![A-Za-z0-9])")
OCR_BAD_RE = re.compile(r"[�ϰϱϲϳϴϵ϶ϷϸϹ〇○◌]")
NOTE_DECIMAL_RE = re.compile(r"^\d{1,2}\.\d{1,2}[a-z]?$", re.I)

# Only labels that represent a row total/value, not section headings.
ALLOWED_LABELS = {
    "revenue": {"revenue from operations"},
    "other_income": {"other income"},
    "total_income": {"total income"},
    "employee_costs": {"employee benefits expense", "employee benefit expense"},
    "finance_costs": {"finance costs", "finance cost"},
    "total_expenses": {"total expenses"},
    "profit_before_tax": {"profit before tax"},
    "tax_expense": {"total tax expense"},
    "profit_for_year": {"profit for the year", "profit for the period"},
    "exceptional_items": {"exceptional items", "exceptional item"},
    "cash_and_cash_equivalents": {"cash and cash equivalents"},
    "inventories": {"inventories"},
    "current_assets": {"total current assets"},
    "total_assets": {"total assets"},
    "borrowings": {"borrowings"},
    "lease_liabilities": {"lease liabilities"},
    "trade_payables": {"trade payables"},
    "current_liabilities": {"total current liabilities"},
    "total_equity": {"total equity"},
    "total_liabilities": {"total liabilities"},
    "non_current_liabilities": {"total non-current liabilities"},
    "operating_cash_flow": {"net cash generated from operating activities", "net cash flow from operating activities"},
    "investing_cash_flow": {"net cash used in investing activities", "net cash flow from (used) in investing activities"},
    "financing_cash_flow": {"net cash used in financing activities", "net cash flow used in financing activities"},
    "net_change_cash": {"net increase in cash and cash equivalents", "net decrease in cash and cash equivalents", "net change in cash and cash equivalents"},
}


def read_csv(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("\u00a0", " ")).strip(" :.;").lower()


def numeric_candidates(context: str) -> tuple[list[str], str]:
    raw = NUM_RE.findall(context or "")
    # Remove note references such as 3.19, 2.9, 5.17 only when they occur
    # before at least two amount-like tokens.
    filtered = list(raw)
    removed = []
    if len(filtered) >= 3 and NOTE_DECIMAL_RE.fullmatch(filtered[0]):
        removed.append(filtered.pop(0))
    # Integer note numbers (e.g. 22, 27) are common in Indian annual reports.
    # Exclude only a leading small integer when at least two subsequent amounts exist.
    if len(filtered) >= 3 and re.fullmatch(r"\d{1,2}", filtered[0]):
        removed.append(filtered.pop(0))
    return filtered, ("likely_note_reference_removed=" + ";".join(removed) if removed else "no_note_reference_removed")


def year_header_status(page_text: str, fy: str) -> str:
    target = re.search(r"FY(\d{4})", fy or "", re.I)
    if not target:
        return "financial_year_unreadable"
    y = target.group(1)
    prev = str(int(y) - 1)
    head = (page_text or "")[:1800]
    years = re.findall(r"(?:31\s+March\s+|March\s+31,?\s*)(20\d{2})", head, re.I)
    # Only use the explicit order when both target and prior year occur near the page top.
    try:
        iy, ip = years.index(y), years.index(prev)
    except ValueError:
        return "year_column_order_unconfirmed"
    return "current_year_first_header_confirmed" if iy < ip else "comparative_year_first_header_detected_check"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", default="reports/financial_fact_candidate_review.csv")
    ap.add_argument("--queue", default="reports/primary_statement_review_queue.csv")
    ap.add_argument("--output", default="reports/financial_fact_value_review.csv")
    args = ap.parse_args()
    src = read_csv(Path(args.input))
    pages = read_csv(Path(args.queue))
    page_lookup = {(r.get("ticker", ""), r.get("financial_year", ""), r.get("document_id", ""), str(r.get("pdf_page", ""))): r for r in pages}

    eligible = []
    for r in src:
        label = norm(r.get("matched_label", ""))
        item = r.get("line_item", "")
        if label not in ALLOWED_LABELS.get(item, set()):
            continue
        key = (r.get("ticker", ""), r.get("financial_year", ""), r.get("document_id", ""), str(r.get("pdf_page", "")))
        page = page_lookup.get(key, {})
        context = r.get("context_lines", "")
        tokens, note_note = numeric_candidates(context)
        suspicious = bool(OCR_BAD_RE.search(context))
        out = dict(r)
        out["current_year_value_candidate"] = tokens[0] if len(tokens) >= 2 and not suspicious else ""
        out["comparative_year_value_candidate"] = tokens[1] if len(tokens) >= 2 and not suspicious else ""
        out["numeric_tokens_after_note_filter"] = " | ".join(tokens)
        out["note_reference_handling"] = note_note
        out["year_header_check"] = year_header_status(page.get("source_text", ""), r.get("financial_year", ""))
        out["candidate_parse_status"] = (
            "ocr_corruption_manual_transcription_required" if suspicious else
            "insufficient_numeric_tokens_manual_review" if len(tokens) < 2 else
            "multiple_numeric_tokens_check_row_alignment" if len(tokens) > 2 else
            "two_value_candidates_manual_confirmation_required"
        )
        out["validation_status"] = "parsed_unverified"
        out["approved_for_database"] = "false"
        eligible.append(out)

    # Duplicate occurrences (e.g. current and non-current borrowings) are flagged.
    counts = Counter((r.get("ticker"), r.get("financial_year"), r.get("line_item")) for r in eligible)
    for r in eligible:
        k = (r.get("ticker"), r.get("financial_year"), r.get("line_item"))
        if counts[k] > 1:
            r["candidate_parse_status"] = "duplicate_line_item_scope_review_required"
            r["approved_for_database"] = "false"

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = list(eligible[0]) if eligible else list(src[0]) + ["current_year_value_candidate", "comparative_year_value_candidate", "candidate_parse_status"]
    with output.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader(); w.writerows(eligible)
    status_counts = Counter(r["candidate_parse_status"] for r in eligible)
    print(f"Value-review rows prepared: {len(eligible)}")
    print(f"Rows with two proposed value tokens: {sum(bool(r['current_year_value_candidate']) for r in eligible)}")
    print(f"Rows requiring OCR/manual/scope review: {sum(r['candidate_parse_status'] != 'two_value_candidates_manual_confirmation_required' for r in eligible)}")
    print(f"Output: {output.resolve()}")
    print("All rows remain parsed_unverified; none are approved for DuckDB.")
    for status, n in sorted(status_counts.items()): print(f"  {status}: {n}")

if __name__ == "__main__":
    main()
