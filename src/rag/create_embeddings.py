
from pathlib import Path
import json
import time

import numpy as np
from google import genai
from google.genai import types


# ==================================================
# 1. PROJECT PATHS AND SETTINGS
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = PROJECT_ROOT / "data" / "processed" / "chunks.jsonl"

EMBEDDINGS_FILE = (
    PROJECT_ROOT / "data" / "processed" / "chunk_embeddings.npy"
)

INDEX_FILE = (
    PROJECT_ROOT / "data" / "processed" / "embedding_index.jsonl"
)

MODEL_NAME = "gemini-embedding-2"

BATCH_SIZE = 64
VECTOR_DIMENSIONS = 3072

MAX_RETRIES = 5
RETRY_WAIT_SECONDS = 60
BATCH_WAIT_SECONDS = 2


# ==================================================
# 2. LOAD API KEY
# ==================================================

def load_api_key():

    env_file = PROJECT_ROOT / ".env"

    if not env_file.exists():
        raise FileNotFoundError(".env file not found.")

    for line in env_file.read_text(
        encoding="utf-8"
    ).splitlines():

        line = line.strip()

        if line.startswith("GEMINI_API_KEY="):

            key = (
                line.split("=", 1)[1]
                .strip()
                .strip('"')
                .strip("'")
            )

            if key and key != "your_gemini_api_key_here":
                return key

    raise ValueError(
        "Valid GEMINI_API_KEY not found in .env"
    )


# ==================================================
# 3. LOAD REPORT CHUNKS
# ==================================================

def load_chunks():

    records = []

    with INPUT_FILE.open(
        "r",
        encoding="utf-8"
    ) as file:

        for line in file:

            if line.strip():
                records.append(json.loads(line))

    return records


# ==================================================
# 4. GENERATE EMBEDDINGS FOR ONE BATCH
# ==================================================

def generate_batch(client, batch_records):

    contents = [

        types.Content(
            parts=[
                types.Part.from_text(
                    text=record["text"]
                )
            ]
        )

        for record in batch_records
    ]

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            response = client.models.embed_content(
                model=MODEL_NAME,
                contents=contents
            )

            embeddings = response.embeddings

            if (
                embeddings is None
                or len(embeddings) != len(batch_records)
            ):

                raise ValueError(
                    "Embedding count does not match batch size."
                )

            vectors = np.asarray(
                [
                    item.values
                    for item in embeddings
                ],
                dtype=np.float32
            )

            expected_shape = (
                len(batch_records),
                VECTOR_DIMENSIONS
            )

            if vectors.shape != expected_shape:

                raise ValueError(
                    f"Unexpected embedding shape: {vectors.shape}"
                )

            # Normalize embeddings for cosine similarity.
            norms = np.linalg.norm(
                vectors,
                axis=1,
                keepdims=True
            )

            if np.any(norms == 0):

                raise ValueError(
                    "A zero-length embedding was returned."
                )

            vectors = vectors / norms

            return vectors

        except Exception as error:

            if attempt == MAX_RETRIES:

                raise RuntimeError(
                    f"Batch failed after {MAX_RETRIES} attempts: {error}"
                ) from error

            wait_seconds = RETRY_WAIT_SECONDS * attempt

            print(
                f"\nRequest failed on attempt "
                f"{attempt}/{MAX_RETRIES}."
            )

            print("Error:", error)

            print(
                f"Waiting {wait_seconds} seconds before retrying..."
            )

            time.sleep(wait_seconds)


# ==================================================
# 5. SAVE CHUNK METADATA
# ==================================================

def save_metadata(file, records):

    for record in records:

        metadata = {

            "chunk_id": record["chunk_id"],

            "company": record["company"],

            "financial_year": record["financial_year"],

            "source_file": record["source_file"],

            "page_number": record["page_number"],

            "chunk_number": record["chunk_number"]

        }

        file.write(
            json.dumps(
                metadata,
                ensure_ascii=False
            ) + "\n"
        )

    file.flush()


# ==================================================
# 6. VERIFY EXISTING PROGRESS
# ==================================================

def verify_existing_metadata(records, completed):

    print("Verifying saved metadata...")

    with INDEX_FILE.open(
        "r",
        encoding="utf-8"
    ) as file:

        for position, line in enumerate(file):

            if position >= completed:
                break

            saved = json.loads(line)

            expected_id = records[position]["chunk_id"]

            if saved["chunk_id"] != expected_id:

                raise ValueError(
                    f"Metadata mismatch at position {position}."
                )

    print("Metadata verification successful.")


# ==================================================
# 7. MAIN EMBEDDING PROCESS
# ==================================================

def create_embeddings():

    print("\nLoading report chunks...")

    records = load_chunks()

    total_chunks = len(records)

    if total_chunks == 0:
        raise ValueError("No chunks found.")

    print("Total chunks:", total_chunks)

    # Connect to Gemini.
    api_key = load_api_key()

    client = genai.Client(
        api_key=api_key
    )

    # Check existing output files.
    embeddings_exist = EMBEDDINGS_FILE.exists()
    index_exists = INDEX_FILE.exists()

    if embeddings_exist != index_exists:

        raise RuntimeError(
            "Only one output file exists. "
            "Check both files before continuing."
        )

    # --------------------------------------------------
    # Resume existing embedding process.
    # --------------------------------------------------

    if embeddings_exist and index_exists:

        print("\nExisting embedding files found.")

        vectors = np.load(
            EMBEDDINGS_FILE,
            mmap_mode="r+"
        )

        expected_shape = (
            total_chunks,
            VECTOR_DIMENSIONS
        )

        if vectors.shape != expected_shape:

            raise ValueError(
                "Existing embedding array has an unexpected shape."
            )

        with INDEX_FILE.open(
            "r",
            encoding="utf-8"
        ) as file:

            completed = sum(
                1
                for line in file
                if line.strip()
            )

        if completed > total_chunks:

            raise ValueError(
                "Metadata contains more records than source chunks."
            )

        print(
            "Previously completed chunks:",
            completed
        )

        verify_existing_metadata(
            records,
            completed
        )

    # --------------------------------------------------
    # Create new embedding storage if needed.
    # --------------------------------------------------

    else:

        print("\nCreating new embedding storage...")

        vectors = np.lib.format.open_memmap(
            EMBEDDINGS_FILE,
            mode="w+",
            dtype=np.float32,
            shape=(
                total_chunks,
                VECTOR_DIMENSIONS
            )
        )

        completed = 0

    # --------------------------------------------------
    # Start or resume processing.
    # --------------------------------------------------

    index_mode = (
        "a" if completed > 0 else "w"
    )

    print("\n========== EMBEDDING PROCESS ==========")

    print("Model:", MODEL_NAME)

    print("Batch size:", BATCH_SIZE)

    print("Previously completed:", completed)

    print("Remaining chunks:", total_chunks - completed)

    print("=======================================\n")

    with INDEX_FILE.open(
        index_mode,
        encoding="utf-8"
    ) as index_file:

        for start in range(
            completed,
            total_chunks,
            BATCH_SIZE
        ):

            end = min(
                start + BATCH_SIZE,
                total_chunks
            )

            batch_records = records[start:end]

            print(
                f"\nProcessing chunks "
                f"{start + 1:,} to {end:,}..."
            )

            batch_vectors = generate_batch(
                client,
                batch_records
            )

            # Save embeddings in original chunk order.
            vectors[start:end] = batch_vectors

            vectors.flush()

            # Save matching metadata.
            save_metadata(
                index_file,
                batch_records
            )

            completed = end

            percentage = (
                completed / total_chunks
            ) * 100

            print(
                f"Completed: {completed:,}/{total_chunks:,} "
                f"({percentage:.2f}%)"
            )

            # Pause before the next batch.
            if completed < total_chunks:

                time.sleep(
                    BATCH_WAIT_SECONDS
                )

    # --------------------------------------------------
    # Final summary.
    # --------------------------------------------------

    print("\n========== EMBEDDING SUMMARY ==========")

    print("Chunks embedded:", completed)

    print("Vector dimensions:", VECTOR_DIMENSIONS)

    print("Embedding array shape:", vectors.shape)

    print("Embedding file:", EMBEDDINGS_FILE)

    print("Metadata file:", INDEX_FILE)

    print("=======================================\n")


# ==================================================
# 8. EXECUTION
# ==================================================

if __name__ == "__main__":

    create_embeddings()
