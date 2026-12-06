from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "reports" / "financial_fact_evidence_audit.csv"
OUTPUT = ROOT / "reports" / "financial_fact_value_review.csv"

df = pd.read_csv(SOURCE)

required = [
    "company", "financial_year", "statement_type", "line_item",
    "source_file", "document_id", "pdf_page",
    "audit_status", "audit_label_found",
    "audit_current_value_found", "audit_comparative_value_found",
    "audit_unit_detected", "audit_unit_matches_candidate"
]

missing = [c for c in required if c not in df.columns]
if missing:
    raise ValueError(f"Missing audit columns: {missing}")

# Prioritise evidence-match candidates, but retain all rows for traceability.
df["review_priority"] = df["audit_status"].map({
    "EVIDENCE_MATCH_REVIEW_REQUIRED": 1,
    "REVIEW_COMPARATIVE_VALUE": 2,
    "REVIEW_UNIT_CONFLICT": 3,
    "REVIEW_VALUE_NOT_FOUND": 4
})

df = df.sort_values(
    ["review_priority", "company", "financial_year", "line_item"],
    na_position="last"
).copy()

# Explicit reviewer fields. All remain blank until manually verified.
review_fields = {
    "reviewer_decision": "",
    "verified_current_year_value_as_printed": "",
    "verified_comparative_value_as_printed": "",
    "verified_unit_as_printed": "",
    "verified_reporting_basis": "",
    "verified_accounting_framework": "",
    "verified_financial_year_column": "",
    "verified_pdf_page": "",
    "reviewer_comments": "",
    "reviewer_name": "",
    "review_date": "",
    "validation_status": "parsed_unverified",
    "approved_for_database": False
}

for column, default in review_fields.items():
    df[column] = default

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(OUTPUT, index=False, encoding="utf-8-sig")

print("Review queue created:", OUTPUT)
print("Total rows:", len(df))
print("\nAudit categories:")
print(df["audit_status"].value_counts().to_string())
print("\nEvidence-match candidates:",
      int((df["audit_status"] == "EVIDENCE_MATCH_REVIEW_REQUIRED").sum()))
print("\nApproved automatically: 0")
