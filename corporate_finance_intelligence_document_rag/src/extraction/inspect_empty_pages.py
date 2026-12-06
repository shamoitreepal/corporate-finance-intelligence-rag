
from pathlib import Path
import json
import pymupdf


PROJECT_ROOT = Path(__file__).resolve().parents[2]

EXTRACTED_FILE = (
    PROJECT_ROOT / "data" / "processed" / "extracted_pages.jsonl"
)

REPORT_DIR = (
    PROJECT_ROOT / "data" / "raw" / "annual_reports"
)


def inspect_empty_pages():

    empty_pages = []

    # Read the extracted JSONL file.
    with EXTRACTED_FILE.open("r", encoding="utf-8") as file:

        for line in file:

            record = json.loads(line)

            if not record["text"].strip():

                empty_pages.append(record)

    print("\n========== EMPTY PAGE INSPECTION ==========")

    for record in empty_pages:

        pdf_path = (
            REPORT_DIR
            / record["company"]
            / record["source_file"]
        )

        page_number = record["page_number"]

        with pymupdf.open(pdf_path) as pdf:

            page = pdf[page_number - 1]

            images = page.get_images(full=True)
            drawings = page.get_drawings()

            print("\n-------------------------------------------")
            print("Company:", record["company"])
            print("Financial year:", record["financial_year"])
            print("PDF page:", page_number)
            print("Embedded images:", len(images))
            print("Drawing elements:", len(drawings))
            print("Page dimensions:", page.rect)

    print("\nTotal empty pages inspected:", len(empty_pages))
    print("===========================================\n")


if __name__ == "__main__":
    inspect_empty_pages()
