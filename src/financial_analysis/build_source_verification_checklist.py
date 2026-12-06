
from pathlib import Path
import pandas as pd

# Project paths
ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports"

INPUT = REPORTS / "prioritised_verification_queue.csv"


def main():

    # Check input
    if not INPUT.exists():
        raise FileNotFoundError(
            f"Input file not found: {INPUT}"
        )

    df = pd.read_csv(INPUT).fillna("")

    required = [
        "category",
        "priority",
        "fact_id",
        "company",
        "financial_year",
        "statement_type",
        "line_item",
        "reason",
        "source_file",
        "pdf_page",
        "printed_page",
    ]

    missing = [col for col in required if col not in df.columns]

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    # Select facts requiring source verification
    facts = df[
        (df["category"] == "fact_review")
        & (df["priority"].isin(["HIGH", "MEDIUM"]))
    ].copy()

    # Remove duplicate records for the same fact
    facts["fact_id"] = facts["fact_id"].astype(str)

    facts = facts.sort_values(
        ["priority", "company", "financial_year"]
    )

    rows = []

    for fact_id, group in facts.groupby("fact_id", sort=False):

        first = group.iloc[0]

        flags = sorted({
            flag.strip()
            for value in group["reason"].astype(str)
            for flag in value.split(";")
            if flag.strip()
        })

        rows.append({
            "priority": first["priority"],
            "company": first["company"],
            "financial_year": first["financial_year"],
            "statement_type": first["statement_type"],
            "line_item": first["line_item"],
            "fact_id": fact_id,
            "verification_flags": "; ".join(flags),
            "source_file": first["source_file"],
            "pdf_page": first["pdf_page"],
            "printed_page": first["printed_page"],
            "status": "source_verification_required",
        })

    checklist = pd.DataFrame(rows)

    checklist = checklist.sort_values(
        ["priority", "company", "financial_year"]
    )

    # Save fact-level checklist
    checklist_path = REPORTS / "source_verification_checklist.csv"
    checklist.to_csv(checklist_path, index=False)

    # Group facts by source page
    page_columns = [
        "priority",
        "company",
        "financial_year",
        "source_file",
        "pdf_page",
        "printed_page",
    ]

    if checklist.empty:
        pages = pd.DataFrame(columns=page_columns + [
            "facts_to_check",
            "line_items",
            "verification_flags",
        ])
    else:
        pages = (
            checklist.groupby(page_columns, dropna=False)
            .agg(
                facts_to_check=("fact_id", "count"),
                line_items=(
                    "line_item",
                    lambda s: "; ".join(sorted(set(map(str, s))))
                ),
                verification_flags=(
                    "verification_flags",
                    lambda s: "; ".join(sorted({
                        flag.strip()
                        for value in s
                        for flag in value.split(";")
                        if flag.strip()
                    }))
                ),
            )
            .reset_index()
        )

    # Save page-level worklist
    page_path = REPORTS / "source_page_worklist.csv"
    pages.to_csv(page_path, index=False)

    # Summary
    print("\nSOURCE VERIFICATION WORKLIST CREATED")
    print("------------------------------------")
    print(f"Flagged unique facts: {len(checklist)}")
    print(f"Source pages to inspect: {len(pages)}")
    print(f"High priority facts: {(checklist['priority'] == 'HIGH').sum()}")
    print(f"Medium priority facts: {(checklist['priority'] == 'MEDIUM').sum()}")
    print(f"\nFact checklist: {checklist_path}")
    print(f"Page worklist: {page_path}")


if __name__ == "__main__":
    main()
