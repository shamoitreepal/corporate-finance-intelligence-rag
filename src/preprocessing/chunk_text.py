
from pathlib import Path
import json


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "extracted_pages.jsonl"
)

OUTPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "chunks.jsonl"
)


# --------------------------------------------------
# 2. CHUNKING SETTINGS
# --------------------------------------------------

CHUNK_SIZE = 1500
CHUNK_OVERLAP = 200


# --------------------------------------------------
# 3. SPLIT TEXT INTO CHUNKS
# --------------------------------------------------

def split_into_chunks(text):

    text = " ".join(text.split())

    if not text:
        return []

    chunks = []
    start = 0
    text_length = len(text)

    while start < text_length:

        end = min(start + CHUNK_SIZE, text_length)

        # Prefer ending at a word boundary.
        if end < text_length:
            boundary = text.rfind(" ", start, end)

            if boundary > start:
                end = boundary

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= text_length:
            break

        # Move forward while retaining overlap.
        start = max(0, end - CHUNK_OVERLAP)

    return chunks


# --------------------------------------------------
# 4. PROCESS EXTRACTED PAGES
# --------------------------------------------------

def create_chunks():

    total_pages = 0
    empty_pages = 0
    total_chunks = 0

    company_counts = {}

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with INPUT_FILE.open("r", encoding="utf-8") as source, \
         OUTPUT_FILE.open("w", encoding="utf-8") as output:

        for line in source:

            record = json.loads(line)
            total_pages += 1

            page_text = record["text"]

            # Skip pages without extractable text.
            if not page_text.strip():
                empty_pages += 1
                continue

            page_chunks = split_into_chunks(page_text)

            for index, chunk_text in enumerate(
                page_chunks,
                start=1,
            ):

                chunk_record = {
                    "chunk_id": (
                        f"{record['company']}_"
                        f"{record['financial_year']}_"
                        f"{record['page_number']}_"
                        f"{index}"
                    ),
                    "company": record["company"],
                    "financial_year": record["financial_year"],
                    "source_file": record["source_file"],
                    "page_number": record["page_number"],
                    "chunk_number": index,
                    "text": chunk_text,
                    "character_count": len(chunk_text),
                }

                output.write(
                    json.dumps(
                        chunk_record,
                        ensure_ascii=False,
                    ) + "\n"
                )

                total_chunks += 1

                company = record["company"]
                company_counts[company] = (
                    company_counts.get(company, 0) + 1
                )

    # --------------------------------------------------
    # 5. PRINT SUMMARY
    # --------------------------------------------------

    print("\n========== CHUNKING SUMMARY ==========")

    print("Pages processed:", total_pages)
    print("Empty pages skipped:", empty_pages)
    print("Total chunks created:", total_chunks)

    print("\nChunks by company:")

    for company, count in company_counts.items():
        print(f"{company}: {count}")

    print("\nChunk size:", CHUNK_SIZE, "characters")
    print("Chunk overlap:", CHUNK_OVERLAP, "characters")

    print("\nOutput saved to:")
    print(OUTPUT_FILE)

    print("======================================\n")


if __name__ == "__main__":
    create_chunks()
