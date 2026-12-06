
from pathlib import Path
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

FACTS = ROOT / "data/processed/standardised_financial_fact_candidates.csv"
REPORTS = ROOT / "reports"

IDENTITY = REPORTS / "phase3_statement_identity_checks.csv"
MISSING = REPORTS / "phase3_missing_fact_candidates.csv"
RESTATEMENTS = REPORTS / "phase3_restatement_candidates.csv"


def read_csv(path):
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def main():
    facts = read_csv(FACTS)
    identity = read_csv(IDENTITY)
    missing = read_csv(MISSING)
    restatements = read_csv(RESTATEMENTS)

    exceptions = []

    # 1. Candidate facts requiring further review
    if not facts.empty:
        review = facts[
            (facts["approval_status"] != "approved")
            | (facts["unit_status"] != "verified_inr")
            | (facts["currency_status"] != "verified_inr")
            | (facts["confidence"] == "review")
            | (facts["crossyear_status"].isin([
                "mismatch_parse_risk",
                "restatement_candidate"
            ]))
        ].copy()

        for _, r in review.iterrows():
            reasons = str(r.get("review_reasons", ""))
            exceptions.append({
                "category": "fact_review",
                "company": r.get("company"),
                "financial_year": r.get("financial_year"),
                "statement_type": r.get("statement_type"),
                "line_item": r.get("line_item"),
                "fact_id": r.get("fact_id"),
                "reason": reasons,
                "source_file": r.get("source_file"),
                "pdf_page": r.get("pdf_page"),
                "printed_page": r.get("printed_page"),
                "status": "requires_review"
            })

    # 2. Accounting identity checks that did not pass
    for _, r in identity.iterrows():
        if str(r.get("check_status", "")).lower() != "pass":
            exceptions.append({
                "category": "accounting_identity",
                "company": r.get("company"),
                "financial_year": r.get("financial_year"),
                "statement_type": r.get("statement_type"),
                "line_item": r.get("check_name"),
                "fact_id": "",
                "reason": r.get("detail"),
                "source_file": "",
                "pdf_page": "",
                "printed_page": "",
                "status": r.get("check_status")
            })

    # 3. Missing facts
    for _, r in missing.iterrows():
        exceptions.append({
            "category": "missing_fact",
            "company": r.get("company"),
            "financial_year": r.get("financial_year"),
            "statement_type": r.get("statement_type"),
            "line_item": r.get("line_item"),
            "fact_id": "",
            "reason": r.get("missing_reason"),
            "source_file": "",
            "pdf_page": "",
            "printed_page": "",
            "status": "unavailable_or_not_extracted"
        })

    # 4. Cross-year mismatches / restatement candidates
    for _, r in restatements.iterrows():
        exceptions.append({
            "category": "cross_year_difference",
            "company": r.get("company"),
            "financial_year": r.get("financial_year"),
            "statement_type": r.get("statement_type"),
            "line_item": r.get("line_item"),
            "fact_id": "",
            "reason": (
                f"Primary: {r.get('primary_value_as_printed')}; "
                f"Comparative: {r.get('comparative_value_as_printed')}; "
                f"Status: {r.get('crossyear_status')}"
            ),
            "source_file": "",
            "pdf_page": r.get("primary_pdf_page"),
            "printed_page": "",
            "status": r.get("resolution_status")
        })

    queue = pd.DataFrame(exceptions)
    queue_path = REPORTS / "verification_exception_queue.csv"
    queue.to_csv(queue_path, index=False)

    summary = {
        "candidate_facts": len(facts),
        "approved_facts": int(
            facts["approval_status"].eq("approved").sum()
        ) if not facts.empty else 0,
        "fact_review_candidates": int(
            facts["approval_status"].ne("approved").sum()
        ) if not facts.empty else 0,
        "accounting_checks": len(identity),
        "accounting_checks_passed": int(
            identity["check_status"].eq("pass").sum()
        ) if not identity.empty else 0,
        "missing_fact_records": len(missing),
        "restatement_candidates": len(restatements),
        "exception_queue_rows": len(queue),
        "database_publication_authorised": False
    }

    (REPORTS / "verification_summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8"
    )

    print(json.dumps(summary, indent=2))
    print(f"\nException queue: {queue_path}")


if __name__ == "__main__":
    main()
