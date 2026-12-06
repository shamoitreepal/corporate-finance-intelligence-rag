"""Build a high-precision review queue for consolidated primary statements.

Uses existing extracted_pages.jsonl only. It does not infer financial values,
approve facts, or call external APIs. Candidate titles must appear as a standalone
heading near the beginning of a page, which avoids most auditor-report mentions.
"""
from __future__ import annotations
import argparse, csv, json, re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HEADINGS = {
    "balance_sheet": re.compile(r"^consolidated\s+balance\s+sheet$", re.I),
    "income_statement": re.compile(r"^consolidated\s+statement\s+of\s+profit\s+and\s+loss$|^consolidated\s+statement\s+of\s+profit\s+or\s+loss$", re.I),
    "cash_flow": re.compile(r"^consolidated\s+statement\s+of\s+cash\s+flows?$", re.I),
}
UNIT = re.compile(r"(?:₹|INR|Rs\.?|`|\u20b9)\s*(?:in\s*)?(?:crores?|lakhs?|millions?|billions?)|\(\s*`\s*(?:crore|lakhs?)\s*\)", re.I)

def clean_lines(text: str) -> list[str]:
    return [re.sub(r"\s+", " ", s).strip(" :|-\t") for s in (text or "").splitlines() if s.strip()]

def build(input_path: Path, manifest_path: Path):
    with manifest_path.open(encoding="utf-8-sig", newline="") as f:
        manifest = {r["document_id"]: r for r in csv.DictReader(f)}
    candidates, coverage = [], defaultdict(set)
    with input_path.open(encoding="utf-8") as f:
        for raw in f:
            if not raw.strip(): continue
            p = json.loads(raw)
            lines = clean_lines(p.get("text", ""))
            if not lines: continue
            # Heading must be a standalone title among the first ten non-empty lines.
            for typ, pattern in HEADINGS.items():
                hit = next(((i, line) for i, line in enumerate(lines[:10]) if pattern.fullmatch(line)), None)
                if not hit: continue
                doc = manifest.get(p.get("document_id", ""), {})
                ticker = doc.get("ticker") or p.get("ticker", "")
                fy = p.get("financial_year", "")
                coverage[(ticker, fy)].add(typ)
                text = p.get("text", "")
                unit = UNIT.search(text[:1200])
                candidates.append({
                    "company": p.get("company", ""), "ticker": ticker,
                    "financial_year": fy, "statement_type": typ,
                    "document_id": p.get("document_id", ""),
                    "source_file": p.get("source_file", ""),
                    "pdf_page": p.get("pdf_page", ""),
                    "printed_page": p.get("printed_page") or "",
                    "heading": hit[1], "unit_evidence": unit.group(0) if unit else "",
                    "reporting_basis": "consolidated_heading_detected_not_verified",
                    "accounting_framework": "VERIFY_IN_REPORT",
                    "review_status": "VERIFY_PRIMARY_STATEMENT_AND_UNIT",
                    "source_text": text,
                })
                break
    candidates.sort(key=lambda r: (r["ticker"], r["financial_year"], r["statement_type"], int(r["pdf_page"])))
    manifest_keys = sorted({(r.get("ticker", ""), r.get("financial_year", "")) for r in manifest.values()})
    gaps = []
    for ticker, fy in manifest_keys:
        for typ in HEADINGS:
            if typ not in coverage[(ticker, fy)]:
                gaps.append({"ticker": ticker, "financial_year": fy, "missing_statement_type": typ, "status": "NOT_FOUND_BY_HEADING_SCAN_REQUIRES_TARGETED_REVIEW"})
    return candidates, gaps

def write(rows, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0]) if rows else ["ticker", "financial_year", "missing_statement_type", "status"]
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data/processed/text/extracted_pages.jsonl")
    ap.add_argument("--manifest", default="reports/source_manifest.csv")
    ap.add_argument("--output", default="reports/primary_statement_review_queue.csv")
    ap.add_argument("--gaps", default="reports/statement_coverage_gaps.csv")
    a = ap.parse_args()
    candidates, gaps = build(ROOT/a.input, ROOT/a.manifest)
    write(candidates, ROOT/a.output); write(gaps, ROOT/a.gaps)
    print(f"High-precision primary-statement page candidates: {len(candidates)}")
    print(f"Company-year-statement gaps requiring targeted review: {len(gaps)}")
    print(f"Review queue: {ROOT/a.output}")
    print(f"Coverage gaps: {ROOT/a.gaps}")
    print("No financial values were extracted or approved.")
if __name__ == "__main__": main()
