from pathlib import Path
import hashlib
import pandas as pd
import fitz

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "reports" / "source_manifest.csv"
PDF_ROOT = ROOT / "data" / "raw" / "annual_reports"
AUDIT = ROOT / "reports" / "financial_fact_evidence_audit.csv"
OUTPUT = ROOT / "reports" / "source_manifest_validation.csv"

if not MANIFEST.exists():
    raise FileNotFoundError(MANIFEST)

manifest = pd.read_csv(MANIFEST).fillna("")
required = ["document_id", "ticker", "financial_year", "relative_path", "filename"]
missing = [c for c in required if c not in manifest.columns]

if missing:
    raise ValueError(f"Manifest is missing columns: {missing}")

if manifest["document_id"].duplicated().any():
    raise ValueError("Duplicate document_id values found in source_manifest.csv")

if manifest["relative_path"].duplicated().any():
    raise ValueError("Duplicate relative_path values found in source_manifest.csv")

results = []

for _, row in manifest.iterrows():
    relative_path = str(row["relative_path"]).replace("\\", "/")
    pdf_path = PDF_ROOT / relative_path

    result = {
        "document_id": row["document_id"],
        "ticker": row["ticker"],
        "financial_year": row["financial_year"],
        "filename": row["filename"],
        "relative_path": relative_path,
        "file_exists": pdf_path.is_file(),
        "file_size_bytes": None,
        "sha256": None,
        "pdf_opens": False,
        "page_count": None,
        "validation_status": ""
    }

    if not pdf_path.is_file():
        result["validation_status"] = "FILE_NOT_FOUND"
        results.append(result)
        continue

    result["file_size_bytes"] = pdf_path.stat().st_size

    try:
        digest = hashlib.sha256()
        with open(pdf_path, "rb") as f:
            for block in iter(lambda: f.read(1024 * 1024), b""):
                digest.update(block)
        result["sha256"] = digest.hexdigest()

        with fitz.open(pdf_path) as doc:
            result["pdf_opens"] = True
            result["page_count"] = len(doc)
            result["validation_status"] = (
                "VALID" if len(doc) > 0 else "EMPTY_PDF"
            )

    except Exception as exc:
        result["validation_status"] = (
            "PDF_OPEN_ERROR: " + str(exc)[:250]
        )

    results.append(result)

out = pd.DataFrame(results)
out.to_csv(OUTPUT, index=False, encoding="utf-8-sig")

print("\n--- SOURCE MANIFEST VALIDATION ---")
print("Manifest rows:", len(manifest))
print("PDFs found:", int(out["file_exists"].sum()))
print("PDFs successfully opened:", int(out["pdf_opens"].sum()))
print("Total pages:", int(out["page_count"].fillna(0).sum()))
print("\nValidation status:")
print(out["validation_status"].value_counts().to_string())

print("\n--- NON-VALID FILES ---")
problems = out[out["validation_status"] != "VALID"]
if problems.empty:
    print("None")
else:
    print(problems[
        ["ticker", "financial_year", "relative_path", "validation_status"]
    ].to_string(index=False))

print("\nDetailed report:", OUTPUT)
