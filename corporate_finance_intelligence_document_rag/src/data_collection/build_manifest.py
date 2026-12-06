"""Create a reproducible manifest for manually downloaded annual-report PDFs."""
from __future__ import annotations
import csv
import hashlib
import re
from pathlib import Path
import pymupdf

def sha256_file(path: Path, block_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(block_size), b""):
            digest.update(block)
    return digest.hexdigest()


def document_id_for_file(pdf_path: str | Path) -> str:
    """Stable document ID from the filename and exact PDF content hash."""
    path = Path(pdf_path)
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(block)
    digest = hasher.hexdigest()
    stem = re.sub(r"[^A-Za-z0-9]+", "_", path.stem).strip("_").upper()
    return f"{stem}_{digest[:12]}"

def build_manifest(
    pdf_root: str | Path,
    output_csv: str | Path,
    *,
    source_register: str | Path | None = None,
    download_date: str | None = None,
) -> list[dict]:
    """Build a stable PDF manifest.

    ``source_register`` is an optional CSV keyed by relative_path or filename
    with official_url and download_date columns. Missing provenance remains
    blank; it is never inferred from a filename.
    """

    root, output = Path(pdf_root), Path(output_csv)
    if not root.exists():
        raise FileNotFoundError(f"PDF root does not exist: {root}")
    source_rows = {}
    if source_register is not None:
        with Path(source_register).open("r", encoding="utf-8-sig", newline="") as f:
            for source in csv.DictReader(f):
                key = source.get("relative_path") or source.get("filename")
                if key:
                    source_rows[key.replace("\\", "/")] = source
    records = []
    for path in sorted(root.rglob("*.pdf")):
        relative = path.relative_to(root).as_posix()
        source = source_rows.get(relative, source_rows.get(path.name, {}))
        try:
            with pymupdf.open(path) as doc:
                pages = len(doc)
                readable_pages = sum(bool(page.get_text("text").strip()) for page in doc)
            digest = sha256_file(path)
            stem = re.sub(r"[^A-Za-z0-9]+", "_", path.stem).strip("_").upper()
            records.append({
                "document_id": f"{stem}_{digest[:12]}",
                "ticker": source.get("ticker", ""),
                "financial_year": source.get("financial_year", ""),
                "relative_path": relative,
                "filename": path.name,
                "official_url": source.get("official_url", ""),
                "download_date": source.get("download_date") or download_date or "",
                "sha256": digest,
                "pages": pages,
                "readable_pages": readable_pages,
                "text_extractable": readable_pages > 0,
                "file_size_bytes": path.stat().st_size,
            })
        except Exception as exc:
            records.append({
                "relative_path": str(path.relative_to(root)),
                "document_id": None, "ticker": source.get("ticker", ""),
                "financial_year": source.get("financial_year", ""), "filename": path.name, "official_url": "", "download_date": download_date or "",
                "sha256": None, "pages": None,
                "readable_pages": 0, "text_extractable": False,
                "file_size_bytes": path.stat().st_size, "error": str(exc),
            })
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = ["document_id", "ticker", "financial_year", "relative_path", "filename", "official_url", "download_date", "sha256",
              "pages", "readable_pages", "text_extractable", "file_size_bytes", "error"]
    with output.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)
    return records
