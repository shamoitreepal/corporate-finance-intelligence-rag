"""Extract consolidated primary-statement facts from extracted annual-report pages.

Phase 2 of the completion plan. For every report this module locates the
consolidated balance sheet, income statement and cash-flow statement, reads the
current-year and prior-year columns for each recognised line item, and writes a
candidate fact CSV with full provenance.

Rules:
* No fact is approved here. Every row carries ``approval_status = "unreviewed"``.
* Printed values are preserved as printed; nothing is converted to crore or
  sign-adjusted (that is Phase 3, through ``unit_conversion``).
* A printed dash, a blank and an absent row are three different things:
  ``value_kind`` is ``number``, ``dash`` or ``unparsed``; absent rows simply have
  no fact (the coverage report lists them).
* Text-layer damage is detected, never silently guessed. The one deterministic
  repair (TCS FY2025 digit glyphs U+03EC..U+03F5) is flagged on every affected
  row, and the cross-year check compares it with the next report's comparative
  column.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[2]
PAGES_DEFAULT = "data/processed/text/extracted_pages.jsonl"
FACTS_DEFAULT = "reports/statement_facts_extracted.csv"
PAGELOG_DEFAULT = "reports/statement_page_selection.csv"
COVERAGE_DEFAULT = "reports/statement_extraction_coverage.csv"
CROSSYEAR_DEFAULT = "reports/statement_crossyear_check.csv"

STATEMENTS = ("balance_sheet", "income_statement", "cash_flow")

FACT_FIELDS = [
    "fact_id", "company", "source_fy", "financial_year", "fact_role",
    "statement_type", "line_item", "component", "matched_label",
    "value_as_printed", "value_kind", "unit_scale", "unit_evidence",
    "currency_marker", "unit_status", "document_id", "source_file", "pdf_page",
    "printed_page", "flags", "confidence", "approval_status",
]

# Flags that put the extracted *value* in doubt. Unit and currency-marker flags are
# tracked separately in ``unit_status`` and do not lower value confidence.
VALUE_RISK_FLAGS = {
    "wrapped_label", "single_value", "overlong_numeric_block", "duplicate_label_occurrence",
    "enumerator_like_value", "trailing_enumerator_dropped", "column_order_unverified",
    "value_unparsed",
}

# ---------------------------------------------------------------------------
# Text normalisation
# ---------------------------------------------------------------------------
# Corrupted digit glyphs seen in TCS FY2025: U+03EC.. map to "0".."9" with the
# same +0x3BC offset ("ϰ8,797" -> "48,797"). Only this range is repaired.
GLYPH_DIGITS = {chr(0x03EC + i): str(i) for i in range(10)}
CONTROL_RE = re.compile(r"[\x00-\x08\x0b-\x1f]")


def clean_line(line: str) -> str:
    return CONTROL_RE.sub("", line).replace("\u00a0", " ").strip()


def repair_digits(token: str) -> tuple[str, bool]:
    repaired = "".join(GLYPH_DIGITS.get(ch, ch) for ch in token)
    return repaired, repaired != token


def label_key(text: str) -> str:
    """Letters-only lowercase key; immune to the spaced-out glyph runs in some PDFs."""
    text = re.sub(r"^\s*\([a-z0-9]{1,4}\)?\s*", "", text.strip(), flags=re.I)
    previous = None
    while previous != text:  # strip trailing "(A)", "(I +II)", "-(B)+(C)" style suffixes
        previous = text
        text = re.sub(r"[\s+\-]*\([^()]{0,24}\)\s*$", "", text)
    text = text.replace("&", "and")
    return re.sub(r"[^a-z]", "", text.lower())


def page_is_unusable(text: str) -> bool:
    return len(CONTROL_RE.findall(text)) >= 20


# ---------------------------------------------------------------------------
# Token classification
# ---------------------------------------------------------------------------
DASHES = {"-", "\u2013", "\u2014", "\u2212"}
VALUE_RE = re.compile(r"^\(?-?\d[\d,]*(\.\d+)?\)?$")
NOTE_RE = re.compile(
    r"^\d{1,2}(\.\d{1,2}){0,2}(\([a-z]\))?"
    r"(\s*(,|and|&)\s*\d{1,2}(\.\d{1,2}){0,2}(\([a-z]\))?)*$",
    re.I,
)


def classify_token(line: str) -> str:
    """Return VALUE, DASH, NOTE or TEXT for one cleaned line."""
    squeezed = re.sub(r"\s+", "", line)
    if squeezed in DASHES:
        return "DASH"
    if squeezed and VALUE_RE.match(squeezed):
        return "VALUE"
    if NOTE_RE.match(line.strip()):
        return "NOTE"
    return "TEXT"


def parse_printed(token: str) -> tuple[str | None, str]:
    """Return (normalised printed string, kind). Parentheses become a leading minus."""
    squeezed = re.sub(r"\s+", "", token)
    if squeezed in DASHES:
        return "-", "dash"
    if not VALUE_RE.match(squeezed):
        return None, "unparsed"
    negative = squeezed.startswith("(") and squeezed.endswith(")")
    body = squeezed.strip("()").replace(",", "")
    if body.startswith("-"):
        negative, body = True, body[1:]
    return ("-" if negative else "") + body, "number"


# ---------------------------------------------------------------------------
# Line-item vocabulary (letters-only keys, full match)
# ---------------------------------------------------------------------------
# (statement, canonical item, component, regex over label_key)
ITEM_RULES: list[tuple[str, str, str | None, str]] = [
    # income statement
    ("income_statement", "revenue", None, r"revenuefromoperations(net)?"),
    ("income_statement", "other_income", None, r"otherincome(net)?"),
    ("income_statement", "total_income", None, r"totalincome"),
    ("income_statement", "employee_costs", None, r"employeebenefits?expenses?"),
    ("income_statement", "finance_costs", None, r"financecosts?"),
    ("income_statement", "depreciation_amortisation", None,
     r"depreciation(and)?amorti[sz]ation(andimpairment)?(expenses?)?"),
    ("income_statement", "total_expenses", None, r"totalexpenses"),
    ("income_statement", "profit_before_exceptional_items_and_tax", None,
     r"profitbeforeexceptionalitems?andtax"),
    ("income_statement", "exceptional_items", None, r"exceptionalitems?(net)?"),
    ("income_statement", "profit_before_tax", None, r"profitbeforetax"),
    ("income_statement", "tax_expense", None, r"(total)?taxexpenses?"),
    ("income_statement", "tax_expense", "current", r"currenttax"),
    ("income_statement", "tax_expense", "deferred", r"deferredtax(charge|credit)?"),
    ("income_statement", "profit_for_year", None,
     r"profit(after(tax)?)?forthe(year|period)|profitaftertax|netprofitfortheyear"),
    ("income_statement", "profit_attributable_to_owners", None,
     r"(owners|shareholders|equityholders)(ofthe)?(company|parent)|ownersoftheparent"),
    ("income_statement", "profit_attributable_to_nci", None,
     r"non-?controllinginterests?|noncontrollinginterests?"),
    # balance sheet
    ("balance_sheet", "cash_and_cash_equivalents", None, r"cashandcashequivalents"),
    ("balance_sheet", "bank_balances", None,
     r"(other)?bankbalances(otherthan.*)?"),
    ("balance_sheet", "trade_receivables", None, r"tradereceivables"),
    ("balance_sheet", "trade_receivables", "billed", r"tradereceivablesbilled"),
    ("balance_sheet", "trade_receivables", "unbilled", r"tradereceivablesunbilled"),
    ("balance_sheet", "trade_payables", "billed", r"tradepayablesbilled"),
    ("balance_sheet", "trade_payables", "unbilled", r"tradepayablesunbilled(andaccruals)?|tradepayablesbilledunbilledandaccruals"),
    ("balance_sheet", "inventories", None, r"inventories"),
    ("balance_sheet", "current_assets", None, r"total-?currentassets"),
    ("balance_sheet", "total_assets", None, r"totalassets"),
    ("balance_sheet", "borrowings", "SECTION", r"borrowings"),
    ("balance_sheet", "lease_liabilities", "SECTION", r"leaseliabilit(y|ies)"),
    ("balance_sheet", "trade_payables", "SECTION", r"tradepayables"),
    ("balance_sheet", "current_liabilities", None, r"totalcurrentliabilit(y|ies)"),
    ("balance_sheet", "non_current_liabilities", None, r"totalnoncurrentliabilit(y|ies)"),
    ("balance_sheet", "total_liabilities", None, r"totalliabilit(y|ies)"),
    ("balance_sheet", "total_equity", None, r"totalequity"),
    ("balance_sheet", "equity_attributable_to_owners", None,
     r"equity(at+ributableto)(owners|shareholders|equityholders)(ofthe)?(company|parent).*"),
    ("balance_sheet", "non_controlling_interests", None,
     r"non-?controllinginterests?|noncontrollinginterests?"),
    ("balance_sheet", "total_equity_and_liabilities", None,
     r"totalequityandliabilit(y|ies)|totalliabilitiesandequity"),
    # cash flow
    ("cash_flow", "operating_cash_flow", None, r"netcash.*operatingactivities"),
    ("cash_flow", "investing_cash_flow", None, r"netcash.*investingactivities"),
    ("cash_flow", "financing_cash_flow", None, r"netcash.*financingactivities"),
    ("cash_flow", "net_change_cash", None,
     r"net(increase|decrease|change).*cashandcashequivalents.*"),
    ("cash_flow", "opening_cash", None,
     r"cashandcashequivalents(at|asat)?(the)?beginning.*"),
    ("cash_flow", "closing_cash", None,
     r"cashandcashequivalents(at|asat)?(the)?end.*"),
]
COMPILED_RULES = [(s, i, c, re.compile(r"^(?:" + p + r")$")) for s, i, c, p in ITEM_RULES]

CAPEX_RE = re.compile(
    r"^(purchase|payment|expenditure|additions?|acquisition|capital)(s|for|on|of)?"
    r".*(property|fixedassets|ppe|intangible|tangible|software)")
CAPEX_EXCLUDE_RE = re.compile(r"(sale|disposal|proceeds|payable|creditors|advance|workinprogress|deposit)")


def classify_capex(key: str) -> str | None:
    if not CAPEX_RE.match(key) or CAPEX_EXCLUDE_RE.search(key):
        return None
    has_ppe = bool(re.search(r"property|fixedassets|ppe|tangibleassets", key)) and not key.startswith("purchaseofintangible")
    has_intang = "intangible" in key or "software" in key
    if has_ppe and has_intang:
        return "purchase_ppe_and_intangibles"
    if has_intang:
        return "purchase_intangibles"
    if has_ppe:
        return "purchase_ppe"
    return None


SECTION_HEADINGS = {
    "noncurrentassets": "non_current_assets", "currentassets": "current_assets",
    "noncurrentliabilities": "non_current", "currentliabilities": "current",
    "equity": "equity", "liabilities": "liabilities", "equityandliabilities": "equity_and_liabilities",
}


def map_label(statement: str, candidates: list[str], section: str | None):
    """Return (item, component, matched_text) for the first recognised candidate label."""
    for text in candidates:
        key = label_key(text)
        if not key:
            continue
        if statement == "cash_flow":
            capex = classify_capex(key)
            if capex:
                return capex, None, text
        for st, item, comp, rx in COMPILED_RULES:
            if st != statement or not rx.match(key):
                continue
            if comp == "SECTION":
                if section in ("non_current", "current"):
                    return item, section, text
                continue
            if item == "trade_payables" and section not in ("non_current", "current"):
                continue
            return item, comp, text
    return None


# ---------------------------------------------------------------------------
# Page selection
# ---------------------------------------------------------------------------
def n_numbers(text: str) -> int:
    return len(re.findall(r"\d[\d,]{2,}", text))


def flat(text: str) -> str:
    """Letters-only lowercase text (robust to spaced-out glyph runs)."""
    return re.sub(r"[^a-z]", "", CONTROL_RE.sub("", text).lower())


def is_consolidated_head(text: str) -> bool:
    h = flat(text[:500])
    return "consolidated" in h and "standalone" not in h


def starts_statement(text: str, statement: str) -> bool:
    if not is_consolidated_head(text) or n_numbers(text) < 10 or page_is_unusable(text):
        return False
    t = flat(text)
    if statement == "balance_sheet":
        return "noncurrentassets" in t and "currentassets" in t and ("totalassets" in t or "totalnoncurrentassets" in t)
    if statement == "income_statement":
        return ("revenuefromoperations" in t or "incomefromoperations" in t) and "totalexpenses" in t and "profitbefore" in t
    return "operatingactivities" in t and ("profit" in t or "netincome" in t)


def has_note_column(text: str) -> bool:
    return any(label_key(x) in ("note", "notes", "noteno", "notesno") for x in text.split("\n"))


def cash_flow_complete(text: str) -> bool:
    return re.search(r"cashandcashequivalents.{0,40}(end|closing)", flat(text)) is not None


def select_pages(pages: list[dict]) -> dict[str, dict]:
    """Choose the page span of each consolidated primary statement of one report."""
    by_page = {p["pdf_page"]: p for p in pages}
    last_page = max(by_page)
    cands = {s: [p for p in pages if starts_statement(p["text"], s)] for s in STATEMENTS}

    def prefer_note(items):
        return [p for p in items if has_note_column(p["text"])] or items

    picks: dict[str, tuple[dict | None, str]] = {}
    bs_pages = [p["pdf_page"] for p in cands["balance_sheet"]]
    paired = [p for p in cands["income_statement"] if any(0 < p["pdf_page"] - b <= 8 for b in bs_pages)]
    inc = prefer_note(paired)
    picks["income_statement"] = (inc[0], "") if inc else (None, "no_candidate_paired_with_balance_sheet")
    inc_start = picks["income_statement"][0]["pdf_page"] if inc else None
    bs = prefer_note(cands["balance_sheet"])
    if inc_start is not None:
        before = [p for p in cands["balance_sheet"] if 0 < inc_start - p["pdf_page"] <= 8]
        pick = before[-1] if before else None
        picks["balance_sheet"] = (pick, "" if pick else "no_consolidated_candidate")
    else:
        late = [p for p in bs if p["pdf_page"] >= 0.4 * last_page]
        picks["balance_sheet"] = (late[0], "selected_without_income_anchor") if late else (None, "no_consolidated_candidate")
    cf_floor = inc_start if inc_start is not None else (picks["balance_sheet"][0]["pdf_page"] if picks["balance_sheet"][0] else 0)
    cf = [p for p in cands["cash_flow"] if p["pdf_page"] >= cf_floor]
    picks["cash_flow"] = (cf[0], "") if cf else (None, "no_consolidated_candidate")

    chosen: dict[str, dict] = {}
    for statement in STATEMENTS:
        pick, note = picks[statement]
        if pick is None:
            chosen[statement] = {"start": None, "pages": [], "note": note}
            continue
        span = [pick["pdf_page"]]
        limit = 3 if statement == "cash_flow" else 2
        acc = pick["text"]
        while len(span) < limit and (span[-1] + 1) in by_page:
            if statement == "cash_flow" and cash_flow_complete(acc):
                break
            if statement == "balance_sheet" and "totalequityandliabilit" in flat(acc):
                break
            cand = by_page[span[-1] + 1]
            if page_is_unusable(cand["text"]) or n_numbers(cand["text"]) < 4:
                break
            head = flat(cand["text"][:300])
            if "changesinequity" in head or "standalone" in head:
                break
            if any(starts_statement(cand["text"], o) for o in STATEMENTS if o != statement):
                break
            span.append(span[-1] + 1)
            acc += "\n" + cand["text"]
        chosen[statement] = {"start": pick["pdf_page"], "pages": span, "note": note}
    return chosen


# ---------------------------------------------------------------------------
# Header facts: unit and column order
# ---------------------------------------------------------------------------
UNIT_RE = re.compile(r"\b(crores?|millions?|lakhs?|billions?)\b", re.I)
RUPEE_MARKERS = ("\u20b9", "`", "inr", "rs.", "rs ")


def detect_unit(text: str) -> tuple[str | None, str | None, str]:
    """Return (scale, evidence line, currency marker class) from short header lines."""
    for raw in text.split("\n")[:40]:
        line = clean_line(raw)
        if not line or len(line) > 90:
            continue
        m = UNIT_RE.search(line)
        if m and (("(" in line) or re.search(r"\bin\b|amount", line, re.I)):
            scale = m.group(1).lower().rstrip("s")
            marker = "rupee_marker" if any(x in line.lower() for x in RUPEE_MARKERS) else "marker_unverified"
            return scale, line, marker
    return None, None, "no_unit_line"


FOOT_UNIT_RE = re.compile(r"(?:[\u20b9`]|\b[rcCHIJ])\s?[\d,.]+\s*(crores?|millions?|lakhs?|billions?)", re.I)


def detect_unit_footnote(text: str) -> tuple[str | None, str | None, str]:
    """Unit from an amount quoted in a statement footnote, e.g. '₹4,649 crores'."""
    scales = {m.group(1).lower().rstrip("s") for m in FOOT_UNIT_RE.finditer(text)}
    if len(scales) == 1:
        m = FOOT_UNIT_RE.search(text)
        marker = "rupee_marker" if m.group(0)[0] in "\u20b9`" else "marker_unverified"
        return next(iter(scales)), m.group(0), marker
    return None, None, "no_unit_line"


def detect_column_years(text: str) -> list[int]:
    """Years of the value columns in header order, e.g. [2025, 2024]."""
    years: list[int] = []
    seen_cue = False
    for raw in text.split("\n")[:40]:
        flat_line = clean_line(raw).replace(" ", "").lower()
        cue = any(c in flat_line for c in ("march", "yearended", "asat", "fortheyear"))
        found = [int(y) for y in re.findall(r"20\d\d", flat_line)]
        if cue:
            seen_cue = True
        elif seen_cue and re.fullmatch(r"20\d\d", flat_line):
            pass
        elif seen_cue and len(years) >= 2 and re.search(r"[a-z]{4,}", flat_line):
            break
        else:
            found = []
        for y in found:
            if not years or years[-1] != y:
                years.append(y)
    return years


# ---------------------------------------------------------------------------
# Row parsing
# ---------------------------------------------------------------------------
def parse_rows(lines: list[str]) -> list[dict]:
    """Group a page into rows: own label lines, preceding context lines, numeric block."""
    rows, own, block, recent = [], [], [], []
    section = None

    def flush():
        nonlocal own, block
        if block:
            rows.append({"labels": own[:], "context": recent[:], "block": block[:], "section": section})
            own, block = [], []

    for line in lines:
        kind = classify_token(line)
        if kind == "TEXT":
            flush()
            k = label_key(line)
            if k in SECTION_HEADINGS:
                section = SECTION_HEADINGS[k]
            own.append(line)
            recent.append(line)
            if len(recent) > 6:
                recent = recent[-6:]
        else:
            block.append((kind, line))
    flush()
    return rows


def drop_page_number_footer(lines: list[str], page: dict) -> list[str]:
    """Remove a final bare-integer line equal to the page's printed or PDF page number."""
    if lines and re.fullmatch(r"\d{1,4}", lines[-1]):
        if lines[-1] in {str(page.get("pdf_page")), str(page.get("printed_page"))}:
            return lines[:-1]
    return lines


def candidates_from_labels(labels: list[str], context: list[str] | None = None) -> list[str]:
    """Own label first (1-3 lines joined), then the label with its parent context."""
    out = []
    for n in (1, 2, 3):
        if len(labels) >= n:
            out.append(" ".join(labels[-n:]))
    if context and labels:
        k = len(labels)
        for n in (1, 2):
            if len(context) >= k + n:
                out.append(" ".join(context[-(k + n):]))
    return out


def extract_document(doc_pages: list[dict]) -> tuple[list[dict], list[dict]]:
    """Return (fact rows, page-selection log rows) for one report."""
    first = doc_pages[0]
    ticker, fy, doc_id, source_file = first["ticker"], first["financial_year"], first["document_id"], first["source_file"]
    fy_year = int(fy[2:])
    by_page = {p["pdf_page"]: p for p in doc_pages}
    chosen = select_pages(doc_pages)
    facts: list[dict] = []
    log: list[dict] = []
    for statement in STATEMENTS:
        sel = chosen[statement]
        log.append({"company": ticker, "source_fy": fy, "document_id": doc_id, "statement_type": statement,
                    "start_page": sel["start"], "pages": ";".join(map(str, sel["pages"])), "note": sel["note"]})
        if not sel["pages"]:
            continue
        start_text = by_page[sel["start"]]["text"]
        scale, unit_line, marker = detect_unit("\n".join(by_page[p]["text"] for p in sel["pages"][:1]))
        unit_source_flag = ""
        if scale is None:
            scale, unit_line, marker = detect_unit_footnote("\n".join(by_page[p]["text"] for p in range(sel["start"], sel["start"] + 4) if p in by_page))
            unit_source_flag = "unit_from_statement_footnote" if scale else ""
        years = detect_column_years(start_text)
        order_ok = len(years) >= 2 and years[0] == fy_year and years[1] == fy_year - 1
        seen: dict[tuple, int] = defaultdict(int)
        attribution = defaultdict(int)
        for page_no in sel["pages"]:
            page = by_page[page_no]
            raw_lines = [clean_line(x) for x in page["text"].split("\n")]
            lines = [x for x in raw_lines if x]
            lines = drop_page_number_footer(lines, page)
            repaired_page = False
            fixed = []
            for x in lines:
                y, changed = repair_digits(x)
                repaired_page |= changed
                fixed.append(y)
            for row in parse_rows(fixed):
                found = map_label(statement, candidates_from_labels(row["labels"], row["context"]), row["section"])
                if not found:
                    continue
                item, component, matched = found
                if item in ("profit_attributable_to_owners", "profit_attributable_to_nci"):
                    attribution[item] += 1
                    if attribution[item] > 1:
                        continue
                block = row["block"]
                flags = []
                if not marker == "rupee_marker":
                    flags.append(marker)
                if scale is None:
                    flags.append("unit_missing_on_page")
                if unit_source_flag:
                    flags.append(unit_source_flag)
                if any(re.match(r"^\(\d\)$", re.sub(r"\s+", "", t)) for _, t in block):
                    flags.append("enumerator_like_value")
                if not order_ok:
                    flags.append("column_order_unverified")
                tokens = [t for _, t in block]
                while len(tokens) > 2 and re.fullmatch(r"\(\d\)", re.sub(r"\s+", "", tokens[-1])):
                    tokens.pop()
                    flags.append("trailing_enumerator_dropped")
                if len(row["labels"]) >= 2:
                    flags.append("wrapped_label")
                if len(tokens) > 3:
                    flags.append("overlong_numeric_block")
                if len(tokens) == 1:
                    flags.append("single_value")
                if len(tokens) < 2:
                    cur, prior = (tokens[0] if tokens else None), None
                else:
                    cur, prior = tokens[-2], tokens[-1]
                    if len(tokens) > 3:
                        cur, prior = tokens[0], tokens[1]
                key = (item, component)
                seen[key] += 1
                if seen[key] > 1:
                    flags.append("duplicate_label_occurrence")
                for role, token, year in (("primary", cur, fy_year), ("comparative", prior, fy_year - 1)):
                    if token is None:
                        continue
                    value, kind = parse_printed(token)
                    row_flags = list(flags)
                    if kind == "unparsed":
                        row_flags.append("value_unparsed")
                    if repaired_page and _token_was_repaired(raw_lines, token):
                        row_flags.append("glyph_repaired_digit_U+03EC_family")
                    high = not row_flags
                    facts.append({
                        "fact_id": f"{doc_id}:{statement}:{item}:{component or '-'}:{role}:{seen[key]}",
                        "company": ticker, "source_fy": fy, "financial_year": f"FY{year}",
                        "fact_role": role, "statement_type": statement, "line_item": item,
                        "component": component or "", "matched_label": matched,
                        "value_as_printed": value if value is not None else token,
                        "value_kind": kind,
                        "unit_scale": scale or "", "unit_evidence": unit_line or "",
                        "currency_marker": marker, "document_id": doc_id, "source_file": source_file,
                        "pdf_page": page_no, "printed_page": page.get("printed_page") or "",
                        "flags": ";".join(row_flags), "confidence": "high" if high else "review",
                        "approval_status": "unreviewed",
                    })
    fill_units_from_siblings(facts)
    finalise_confidence(facts)
    return facts, log


def finalise_confidence(facts: list[dict]) -> None:
    """Set ``unit_status`` and value ``confidence`` from the accumulated flags."""
    for f in facts:
        tags = {x for x in f["flags"].split(";") if x}
        if not f["unit_scale"]:
            status = "missing"
        elif "unit_from_sibling_statement" in tags:
            status = "inferred_from_sibling_statement"
        elif "unit_from_statement_footnote" in tags:
            status = "inferred_from_footnote"
        elif f["currency_marker"] != "rupee_marker":
            status = "on_page_currency_marker_unverified"
        else:
            status = "on_page_verified"
        f["unit_status"] = status
        risky = tags & VALUE_RISK_FLAGS or any(t.startswith("glyph_repaired") for t in tags)
        f["confidence"] = "review" if risky else "high"


def fill_units_from_siblings(facts: list[dict]) -> None:
    """Statements that print no unit borrow the one unit evidenced elsewhere in the same report.

    The borrowed unit is flagged so Phase 3 can verify it against magnitudes before use.
    """
    known = {(f["unit_scale"], f["unit_evidence"], f["currency_marker"]) for f in facts if f["unit_scale"]}
    scales = {k[0] for k in known}
    if len(scales) != 1:
        return
    scale, evidence, marker = sorted(known)[0]
    for f in facts:
        if not f["unit_scale"]:
            f["unit_scale"], f["unit_evidence"], f["currency_marker"] = scale, evidence, marker
            f["flags"] = ";".join(x for x in f["flags"].split(";") if x not in ("unit_missing_on_page", "no_unit_line"))
            f["flags"] = (f["flags"] + ";unit_from_sibling_statement").strip(";")


def _token_was_repaired(raw_lines: list[str], repaired_token: str) -> bool:
    """True when some raw line equals the repaired token only after glyph repair."""
    squeeze = lambda s: re.sub(r"\s+", "", s)
    target = squeeze(repaired_token)
    for line in raw_lines:
        fixed, changed = repair_digits(line)
        if changed and squeeze(fixed) == target:
            return True
        if changed and parse_printed(squeeze(fixed))[0] == parse_printed(target)[0] and parse_printed(target)[0] is not None:
            return True
    return False


# ---------------------------------------------------------------------------
# Corpus level
# ---------------------------------------------------------------------------
def load_pages(path: str | Path) -> dict[str, list[dict]]:
    docs: dict[str, list[dict]] = defaultdict(list)
    with Path(path).open("r", encoding="utf-8") as handle:
        for line in handle:
            rec = json.loads(line)
            docs[rec["document_id"]].append(rec)
    for pages in docs.values():
        pages.sort(key=lambda r: r["pdf_page"])
    return docs


RISK_TAGS = ("wrapped_label", "enumerator_like_value", "overlong_numeric_block", "single_value",
             "glyph_repaired", "value_unparsed", "duplicate_label_occurrence", "column_order_unverified")


def crossyear_check(facts: Iterable[dict]) -> list[dict]:
    """Compare each FY's primary value with the comparative value in the next report."""
    primary, comparative = {}, {}
    for f in facts:
        key = (f["company"], f["financial_year"], f["statement_type"], f["line_item"], f["component"])
        if f["fact_role"] == "primary" and f["flags"].find("duplicate") < 0:
            primary.setdefault(key, f)
        elif f["fact_role"] == "comparative" and f["flags"].find("duplicate") < 0:
            comparative.setdefault(key, f)
    out = []
    for key, p in sorted(primary.items()):
        c = comparative.get(key)
        if p["unit_scale"] and c and c["unit_scale"] and p["unit_scale"] != c["unit_scale"]:
            status = "unit_scale_differs"
        elif c is None:
            status = "no_comparative_counterpart"
        elif p["value_kind"] != "number" or c["value_kind"] != "number":
            status = "non_numeric"
        else:
            if float(p["value_as_printed"]) == float(c["value_as_printed"]):
                status = "match"
            else:
                risky = any(tag in (p["flags"] + ";" + c["flags"]) for tag in RISK_TAGS)
                status = "mismatch_parse_risk" if risky else "restatement_candidate"
        out.append({
            "company": key[0], "financial_year": key[1], "statement_type": key[2],
            "line_item": key[3], "component": key[4], "status": status,
            "primary_value": p["value_as_printed"], "primary_source_fy": p["source_fy"], "primary_page": p["pdf_page"],
            "comparative_value": c["value_as_printed"] if c else "",
            "comparative_source_fy": c["source_fy"] if c else "", "comparative_page": c["pdf_page"] if c else "",
            "primary_flags": p["flags"],
        })
    return out


def coverage_report(facts: list[dict], docs: dict[str, list[dict]]) -> list[dict]:
    wanted = {
        "income_statement": ["revenue", "other_income", "total_income", "employee_costs", "finance_costs",
                             "depreciation_amortisation", "total_expenses", "profit_before_tax", "tax_expense",
                             "profit_for_year"],
        "balance_sheet": ["cash_and_cash_equivalents", "trade_receivables", "current_assets", "total_assets",
                          "borrowings", "lease_liabilities", "trade_payables", "current_liabilities", "total_equity",
                          "total_equity_and_liabilities"],
        "cash_flow": ["operating_cash_flow", "investing_cash_flow", "financing_cash_flow", "net_change_cash",
                      "opening_cash", "closing_cash"],
    }
    have = defaultdict(set)
    for f in facts:
        if f["fact_role"] == "primary":
            have[(f["document_id"], f["statement_type"])].add(f["line_item"])
    rows = []
    for doc_id, pages in sorted(docs.items(), key=lambda kv: (kv[1][0]["ticker"], kv[1][0]["financial_year"])):
        for st, items in wanted.items():
            got = have[(doc_id, st)]
            rows.append({
                "company": pages[0]["ticker"], "source_fy": pages[0]["financial_year"], "document_id": doc_id,
                "statement_type": st, "items_expected": len(items), "items_found": sum(i in got for i in items),
                "missing_items": ";".join(i for i in items if i not in got),
            })
    return rows


def write_csv(rows: list[dict], path: Path, fields: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = fields or list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pages", default=PAGES_DEFAULT)
    ap.add_argument("--facts", default=FACTS_DEFAULT)
    ap.add_argument("--page-log", default=PAGELOG_DEFAULT)
    ap.add_argument("--coverage", default=COVERAGE_DEFAULT)
    ap.add_argument("--crossyear", default=CROSSYEAR_DEFAULT)
    ap.add_argument("--root", default=str(ROOT))
    args = ap.parse_args()
    root = Path(args.root)
    docs = load_pages(root / args.pages)
    facts, log = [], []
    for pages in docs.values():
        f, l = extract_document(pages)
        facts.extend(f)
        log.extend(l)
    write_csv(facts, root / args.facts, FACT_FIELDS)
    write_csv(log, root / args.page_log)
    write_csv(coverage_report(facts, docs), root / args.coverage)
    write_csv(crossyear_check(facts), root / args.crossyear)
    print(json.dumps({"documents": len(docs), "facts": len(facts),
                      "high_confidence": sum(f["confidence"] == "high" for f in facts)}, indent=2))


if __name__ == "__main__":
    main()
