
from pathlib import Path
import pandas as pd
import json

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports"

df = pd.read_csv(REPORTS / "verification_exception_queue.csv")
df["reason"] = df["reason"].fillna("").astype(str).str.lower()

def priority(row):
    category = row["category"]
    reason = row["reason"]

    if category == "cross_year_difference":
        return "HIGH"

    if category == "missing_fact":
        return "MEDIUM"

    if category == "accounting_identity":
        return "MEDIUM"  # inconclusive, not failed

    if any(x in reason for x in [
        "currency_marker_unverified",
        "unit_inferred",
        "column_order_unverified",
        "mismatch_parse_risk"
    ]):
        return "HIGH"

    if any(x in reason for x in [
        "wrapped_label",
        "duplicate_label_occurrence",
        "extractor_confidence_review"
    ]):
        return "MEDIUM"

    if not reason.strip():
        return "LOW"

    return "MEDIUM"


df["priority"] = df.apply(priority, axis=1)

# Preserve all original rows and fact IDs.
df = df.sort_values(
    ["priority", "company", "financial_year"],
    ascending=[True, True, True]
)

output = REPORTS / "prioritised_verification_queue.csv"
df.to_csv(output, index=False)

summary = {
    "total_records": len(df),
    "high_priority": int((df.priority == "HIGH").sum()),
    "medium_priority": int((df.priority == "MEDIUM").sum()),
    "low_priority": int((df.priority == "LOW").sum()),
    "unique_fact_ids": int(df.fact_id.nunique()),
    "approved_facts": 0,
    "automatic_approval": False
}

(REPORTS / "prioritised_verification_summary.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

print(json.dumps(summary, indent=2))
print(f"\nSaved: {output}")
