"""Extract page-level text with repeated header/footer removal and source metadata."""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

import pymupdf

from src.data_collection.build_manifest import document_id_for_file
from src.utils.config import load_configs

ROOT = Path(__file__).resolve().parents[2]


def _normalise(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def _report_candidates(pdf_files: list[Path], company: dict, year: int) -> list[Path]:
    ticker = company["ticker"]
    legal = company["legal_name"]
    aliases = [
        ticker, company.get("nse_symbol"), legal, legal.replace("Limited", ""),
        legal.replace("Technologies", "Tech"), "HCLTech" if ticker == "HCLT" else "",
    ]
    aliases = [_normalise(alias) for alias in aliases if alias]
    year_tokens = {f"fy{year}", f"{year-1}{str(year)[-2:]}", str(year)}
    matches = []
    for path in pdf_files:
        name = _normalise(str(path))
        if not any(alias and alias in name for alias in aliases):
            continue
        if not any(token in name for token in year_tokens):
            continue
        matches.append(path)
    return matches


def extract_pdf_pages(pdf_path: str | Path) -> list[dict]:
    """Extract text and printed-page candidates; remove repeated top/bottom boilerplate."""
    pdf_path = Path(pdf_path)
    with pymupdf.open(pdf_path) as document:
        page_blocks = []
        repeated_counter = Counter()
        for page_number, page in enumerate(document, start=1):
            blocks = page.get_text("blocks")
            height = float(page.rect.height)
            cleaned_blocks = []
            for block in blocks:
                if len(block) < 5:
                    continue
                x0, y0, x1, y1, block_text = block[:5]
                lines = [line.strip() for line in str(block_text).splitlines() if line.strip()]
                top_bottom = y0 <= height * 0.10 or y1 >= height * 0.90
                signatures = []
                if top_bottom:
                    for line in lines:
                        signature = re.sub(r"\d+", "#", re.sub(r"\s+", " ", line.casefold())).strip()
                        if len(signature) >= 3:
                            signatures.append(signature)
                            repeated_counter[signature] += 1
                cleaned_blocks.append({
                    "y0": float(y0), "y1": float(y1), "lines": lines,
                    "top_bottom": top_bottom, "signatures": signatures,
                })
            page_blocks.append((page_number, cleaned_blocks))

        threshold = max(3, math.ceil(len(document) * 0.30))
        repeated_lines = {line for line, count in repeated_counter.items() if count >= threshold}
        output = []
        for page_number, blocks in page_blocks:
            text_lines = []
            printed_page = None
            removed = 0
            for block in sorted(blocks, key=lambda b: (b["y0"], b["y1"])):
                for line in block["lines"]:
                    signature = re.sub(r"\d+", "#", re.sub(r"\s+", " ", line.casefold())).strip()
                    if block["top_bottom"] and block["y1"] >= 0.90 * float(document[page_number-1].rect.height):
                        if re.fullmatch(r"\d{1,4}", line):
                            printed_page = line
                    if block["top_bottom"] and signature in repeated_lines:
                        removed += 1
                        continue
                    text_lines.append(line)
            output.append({
                "pdf_page": page_number,
                "page_number": page_number,
                "printed_page": printed_page,
                "text": "\n".join(text_lines).strip(),
                "header_footer_lines_removed": removed,
            })
    return output


def extract_reports(report_dir: str | Path | None = None,
                    output_file: str | Path | None = None,
                    repo_root: str | Path = ROOT) -> dict:
    root = Path(repo_root).resolve()
    configs = load_configs(root)
    settings = configs["settings"]
    report_root = Path(report_dir) if report_dir else settings["paths"]["annual_reports_dir"]
    if not report_root.is_absolute():
        report_root = root / report_root
    output = Path(output_file) if output_file else settings["paths"]["text_dir"] / "extracted_pages.jsonl"
    if not output.is_absolute():
        output = root / output
    if not report_root.is_dir():
        raise FileNotFoundError(f"Annual-report directory not found: {report_root}")

    pdf_files = sorted(report_root.rglob("*.pdf"))
    start_year = int(settings["reporting"]["fy_start"])
    end_year = int(settings["reporting"]["fy_end"])
    expected = (end_year - start_year + 1) * len(configs["companies"]["companies"])
    total_pdfs, total_pages, empty_pages, boilerplate_removed = 0, 0, 0, 0
    failures, output_records = [], 0
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")

    with temporary.open("w", encoding="utf-8") as target:
        for company in configs["companies"]["companies"]:
            ticker = company["ticker"]
            for year in range(start_year, end_year + 1):
                matches = _report_candidates(pdf_files, company, year)
                if len(matches) != 1:
                    failures.append({
                        "ticker": ticker, "financial_year": f"FY{year}",
                        "reason": "not_found" if not matches else "ambiguous_multiple_pdfs",
                        "candidates": [str(p.relative_to(report_root)) for p in matches],
                    })
                    continue
                pdf_path = matches[0]
                try:
                    document_id = document_id_for_file(pdf_path)
                    pages = extract_pdf_pages(pdf_path)
                    for page in pages:
                        text = page["text"]
                        if not text:
                            empty_pages += 1
                        record = {
                            "document_id": document_id,
                            "ticker": ticker,
                            "company": ticker,
                            "financial_year": f"FY{year}",
                            "source_file": pdf_path.name,
                            "relative_path": pdf_path.relative_to(report_root).as_posix(),
                            "pdf_page": page["pdf_page"],
                            "page_number": page["page_number"],
                            "printed_page": page["printed_page"],
                            "document_type": "annual_report",
                            "text": text,
                            "character_count": len(text),
                            "header_footer_lines_removed": page["header_footer_lines_removed"],
                        }
                        target.write(json.dumps(record, ensure_ascii=False) + "\n")
                        total_pages += 1
                        output_records += 1
                        boilerplate_removed += page["header_footer_lines_removed"]
                    total_pdfs += 1
                except Exception as exc:
                    failures.append({
                        "ticker": ticker, "financial_year": f"FY{year}",
                        "reason": "pdf_read_error", "error": str(exc),
                    })
    temporary.replace(output)
    summary = {
        "expected_company_years": expected,
        "pdfs_processed": total_pdfs,
        "pages_extracted": total_pages,
        "empty_text_pages": empty_pages,
        "header_footer_lines_removed": boilerplate_removed,
        "page_records": output_records,
        "failures": failures,
        "output_file": str(output),
    }
    summary_path = root / "reports" / "text_extraction_audit.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    result = extract_reports()
    print(json.dumps(result, indent=2))
