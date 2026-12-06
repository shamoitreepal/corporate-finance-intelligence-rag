
import json
import re
from pathlib import Path

import pymupdf


ROOT = Path(__file__).resolve().parents[2]

PDF_DIR = ROOT / "data" / "raw" / "annual_reports"
EXTRACTED_FILE = ROOT / "data" / "processed" / "extracted_pages.jsonl"
CHUNKS_FILE = ROOT / "data" / "processed" / "chunks.jsonl"
EMBEDDING_FILE = ROOT / "data" / "processed" / "embedding_index.jsonl"


def extract_printed_page_number(page):
    """Find a likely printed page number in the page footer."""

    height = page.rect.height
    footer_blocks = []

    for block in page.get_text("blocks"):
        x0, y0, x1, y1, text = block[:5]

        if y0 >= height * 0.90 and text.strip():
            footer_blocks.append(text.strip())

    # Search footer blocks from bottom to top
    for block in reversed(footer_blocks):
        cleaned = re.sub(r"\s+", " ", block).strip()

        # Handles formats such as "Management Discussion | 9 7"
        match = re.search(r"(\d(?:\s*\d){0,3})\s*$", cleaned)

        if match:
            number_text = re.sub(r"\s+", "", match.group(1))

            if number_text.isdigit():
                number = int(number_text)

                if 1 <= number <= 1000:
                    return number

    return None


def load_jsonl(path):
    with open(path, "r", encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def save_jsonl(path, records):
    with open(path, "w", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")


def main():
    pdfs = sorted(PDF_DIR.rglob("*.pdf"))

    page_lookup = {}
    total_pages = 0
    identified = 0

    for pdf_path in pdfs:
        filename = pdf_path.name

        # Company and financial year are already represented
        # in the PDF filename and extracted metadata.
        doc = pymupdf.open(pdf_path)

        for index, page in enumerate(doc):
            pdf_page_number = index + 1
            printed_number = extract_printed_page_number(page)

            page_lookup[(filename, pdf_page_number)] = printed_number

            total_pages += 1

            if printed_number is not None:
                identified += 1

        doc.close()
        print(f"Processed: {filename}")

    print("\nUpdating extracted-page metadata...")
    pages = load_jsonl(EXTRACTED_FILE)

    for record in pages:
        key = (record["source_file"], record["page_number"])
        record["printed_page_number"] = page_lookup.get(key)

    save_jsonl(EXTRACTED_FILE, pages)

    print("Updating chunk metadata...")
    chunks = load_jsonl(CHUNKS_FILE)

    for record in chunks:
        key = (record["source_file"], record["page_number"])
        record["printed_page_number"] = page_lookup.get(key)

    save_jsonl(CHUNKS_FILE, chunks)

    print("Updating embedding metadata...")
    embeddings = load_jsonl(EMBEDDING_FILE)

    for record in embeddings:
        key = (record["source_file"], record["page_number"])
        record["printed_page_number"] = page_lookup.get(key)

    save_jsonl(EMBEDDING_FILE, embeddings)

    print("\n========== PAGE NUMBER SUMMARY ==========")
    print(f"PDF pages inspected: {total_pages}")
    print(f"Printed page numbers identified: {identified}")
    print(f"Not identified: {total_pages - identified}")
    print(f"Extracted-page records updated: {len(pages)}")
    print(f"Chunk records updated: {len(chunks)}")
    print(f"Embedding metadata records updated: {len(embeddings)}")
    print("=========================================")


if __name__ == "__main__":
    main()
