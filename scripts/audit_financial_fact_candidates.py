"""Evidence-only audit of proposed financial facts against annual-report PDF pages.

This script NEVER approves facts. It checks whether labels and proposed values can
be found on/near the recorded PDF page and writes a prioritised human-review queue.
"""
from __future__ import annotations
import argparse, json, re
from pathlib import Path
from typing import Any
import pandas as pd

try:
    import pymupdf as fitz  # PyMuPDF
except ImportError as exc:  # pragma: no cover
    raise SystemExit("PyMuPDF is required. Install with: pip install pymupdf") from exc

COMPANY_DIR = {"TCS":"TCS", "INFY":"Infosys", "WIPRO":"Wipro", "HCLT":"HCLTech", "TECHM":"Tech_Mahindra", "TECH_MAHINDRA":"Tech_Mahindra"}


def norm_text(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").lower()).strip()


def number_forms(value: Any) -> set[str]:
    if value is None or pd.isna(value) or str(value).strip() == "":
        return set()
    s = str(value).strip().replace(",", "").replace("₹", "")
    try:
        n = float(s)
    except (TypeError, ValueError):
        return set()
    forms = {str(int(n)) if n.is_integer() else f"{n:g}"}
    # PDF extraction can separate digit groups with spaces.
    forms.add(f"{n:,.0f}" if n.is_integer() else f"{n:,.2f}".rstrip("0").rstrip("."))
    return forms


def number_found(value: Any, page_text: str) -> bool:
    forms = number_forms(value)
    if not forms:
        return False
    compact = re.sub(r"(?<=\d)[,\s](?=\d)", "", page_text)
    compact = re.sub(r"\s+", " ", compact)
    for form in forms:
        token = re.escape(form.replace(",", ""))
        if re.search(rf"(?<!\d){token}(?!\d)", compact):
            return True
    return False


def page_unit(text: str) -> str:
    t = text.lower().replace("₹", " rs ").replace("\u20b9", " rs ")
    if re.search(r"\b(inr|rupees?|rs)\s*(in\s*)?(million|mn)\b|\b(in\s*)?(million|mn)s?\b", t):
        return "INR million"
    if re.search(r"\b(inr|rupees?|rs)\s*(in\s*)?(crores?|cr)\b|\b(in\s*)?crores?\b|\(\s*`?\s*crore\s*\)", t):
        return "INR crore"
    return ""


def find_pdf(root: Path, row: pd.Series) -> Path | None:
    ticker = str(row.get("ticker", "")).upper()
    folder = COMPANY_DIR.get(ticker, "")
    filename = str(row.get("source_file", "")).strip()
    if not folder or not filename:
        return None
    direct = root / "data" / "raw" / "annual_reports" / folder / filename
    if direct.exists():
        return direct
    matches = list((root / "data" / "raw" / "annual_reports" / folder).glob("*.pdf"))
    fy = str(row.get("financial_year", ""))
    return next((p for p in matches if fy.lower() in p.name.lower()), None)


def audit_row(root: Path, row: pd.Series, page_cache: dict[Path, list[str]]) -> dict[str, Any]:
    out = row.to_dict()
    pdf = find_pdf(root, row)
    out.update({"audit_pdf_found": bool(pdf), "audit_page_index_used": "", "audit_label_found": False,
                "audit_current_value_found": False, "audit_comparative_value_found": False,
                "audit_unit_detected": "", "audit_unit_matches_candidate": False,
                "audit_page_text_excerpt": "", "audit_status": "BLOCKED_PDF_MISSING", "audit_approved": False})
    if not pdf:
        return out
    if pdf not in page_cache:
        with fitz.open(pdf) as doc:
            page_cache[pdf] = [page.get_text("text") or "" for page in doc]
    pages = page_cache[pdf]
    try:
        recorded = int(float(row.get("pdf_page")))
    except (TypeError, ValueError):
        recorded = -1
    # Existing register has mixed 0/1-based conventions; search recorded page and neighbours.
    candidates = [i for i in (recorded - 1, recorded, recorded + 1) if 0 <= i < len(pages)]
    label = str(row.get("matched_label") or row.get("line_item") or "")
    label_norm = norm_text(label)
    best = None
    for idx in candidates:
        txt = pages[idx]
        tn = norm_text(txt)
        label_ok = bool(label_norm and (label_norm in tn or norm_text(row.get("line_item", "")) in tn))
        cur_ok = number_found(row.get("proposed_current_year_value_as_printed"), txt)
        comp_ok = number_found(row.get("proposed_comparative_value_as_printed"), txt)
        score = int(label_ok) * 3 + int(cur_ok) + int(comp_ok)
        if best is None or score > best[0]:
            best = (score, idx, txt, label_ok, cur_ok, comp_ok)
    if best is None:
        out["audit_status"] = "BLOCKED_PAGE_INDEX_INVALID"
        return out
    _, idx, txt, label_ok, cur_ok, comp_ok = best
    detected = page_unit(txt)
    candidate_unit = str(row.get("unit_from_source_page") or "").strip()
    unit_match = bool(detected and candidate_unit and detected.lower() == candidate_unit.lower())
    out.update({"audit_page_index_used": idx, "audit_label_found": label_ok,
                "audit_current_value_found": cur_ok, "audit_comparative_value_found": comp_ok,
                "audit_unit_detected": detected, "audit_unit_matches_candidate": unit_match,
                "audit_page_text_excerpt": re.sub(r"\s+", " ", txt)[:700]})
    if not candidate_unit or not detected:
        status = "BLOCKED_UNIT_UNCLEAR"
    elif not unit_match:
        status = "REVIEW_UNIT_CONFLICT"
    elif label_ok and cur_ok and comp_ok:
        status = "EVIDENCE_MATCH_REVIEW_REQUIRED"
    elif label_ok and cur_ok:
        status = "REVIEW_COMPARATIVE_VALUE"
    elif not label_ok:
        status = "REVIEW_LABEL_NOT_FOUND"
    else:
        status = "REVIEW_VALUE_NOT_FOUND"
    out["audit_status"] = status
    # Explicitly preserve the safety gate regardless of evidence score.
    out["approved_for_database"] = False
    out["audit_approved"] = False
    return out


def run(root: Path) -> dict[str, Any]:
    source = root / "reports" / "financial_fact_review_enriched.csv"
    if not source.exists():
        raise FileNotFoundError(f"Missing input: {source}")
    df = pd.read_csv(source)
    cache: dict[Path, list[str]] = {}
    audited = pd.DataFrame(audit_row(root, row, cache) for _, row in df.iterrows())
    out_csv = root / "reports" / "financial_fact_evidence_audit.csv"
    audited.to_csv(out_csv, index=False)
    counts = audited["audit_status"].value_counts(dropna=False).to_dict()
    summary = {
        "input_rows": int(len(df)), "audited_rows": int(len(audited)),
        "pdfs_opened": int(len(cache)), "status_counts": {str(k): int(v) for k, v in counts.items()},
        "label_matches": int(audited["audit_label_found"].sum()),
        "current_value_matches": int(audited["audit_current_value_found"].sum()),
        "comparative_value_matches": int(audited["audit_comparative_value_found"].sum()),
        "unit_matches": int(audited["audit_unit_matches_candidate"].sum()),
        "approved_for_database": 0,
        "safety_note": "Evidence matches are candidates for human review; no facts were approved or loaded."
    }
    out_json = root / "reports" / "financial_fact_evidence_audit_summary.json"
    out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"CSV: {out_csv}")
    print(f"SUMMARY: {out_json}")
    return summary

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    run(args.project_root.resolve())
