
from __future__ import annotations

import argparse
import csv
import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from src.preprocessing.unit_conversion import (
    UNIT_TO_CRORE,
    normalise_printed_unit,
    to_inr_crore,
)

ROOT = Path(__file__).resolve().parents[2]
COMPANY_ALIASES = {"Tech_Mahindra": "TECHM", "Tech Mahindra": "TECHM", "HCLTECH": "HCLT"}

APPROVED_STATUSES = {
    "identity_checked",
    "hand_verified",
    "manual_override",
}

def parse_inr_unit(unit):
    """Backward-compatible wrapper around the single shared unit converter."""
    scale = normalise_printed_unit(unit)
    return f"INR {scale}", Decimal(str(UNIT_TO_CRORE[scale]))



def read_csv(path):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(rows, path, fields):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def parse_value(value):
    raw = (value or "").strip().replace(",", "").replace(" ", "")

    if not raw:
        raise ValueError("printed_value_missing")

    negative = raw.startswith("(") and raw.endswith(")")

    if negative:
        raw = raw[1:-1]

    try:
        number = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError("printed_value_not_numeric") from exc

    if not number.is_finite():
        raise ValueError("printed_value_not_finite")

    return -abs(number) if negative else number


def prepare(review_rows, manifest_rows):
    manifest_by_id = {
        row["document_id"]: row
        for row in manifest_rows
        if row.get("document_id")
    }

    if len(manifest_by_id) != len([
        row for row in manifest_rows if row.get("document_id")
    ]):
        raise ValueError("Duplicate document_id in source manifest.")

    prepared = []
    rejected = []
    seen = set()

    for number, row in enumerate(review_rows, start=2):

        decision = row.get("reviewer_decision", "").strip().upper()

        approved_flag = (
            row.get("approved_for_database", "").strip().lower()
            in {"true", "1", "yes"}
        )

        if decision != "APPROVE" or not approved_flag:
            continue

        status = row.get("validation_status", "").strip()

        if status not in APPROVED_STATUSES:
            rejected.append({
                "review_row": number,
                "reason": "non_publishable_validation_status",
            })
            continue

        company = row.get("company", "").strip()
        fy = row.get("financial_year", "").strip()
        item = row.get("line_item", "").strip()
        document_id = row.get("document_id", "").strip()
        source_file = row.get("source_file", "").strip()

        value_printed = (
            row.get("verified_current_year_value_as_printed", "").strip()
            or row.get("current_year_value_as_printed", "").strip()
        )

        unit_printed = (
            row.get("verified_unit_as_printed", "").strip()
            or row.get("unit_as_printed", "").strip()
        )

        reporting_basis = (
            row.get("verified_reporting_basis", "").strip().lower()
            or row.get("reporting_basis", "").strip().lower()
        )

        framework = (
            row.get("verified_accounting_framework", "").strip()
            or row.get("accounting_framework", "").strip()
        )

        page = (
            row.get("verified_pdf_page", "").strip()
            or row.get("pdf_page", "").strip()
        )

        reason = None

        if not company or not fy or not item:
            reason = "company_year_or_line_item_missing"
        elif reporting_basis != "consolidated":
            reason = "reporting_basis_not_explicitly_confirmed_consolidated"
        elif framework.lower() != "ind as":
            reason = "accounting_framework_not_confirmed_ind_as"
        elif not source_file or not document_id:
            reason = "source_provenance_missing"
        elif not page.isdigit() or int(page) < 1:
            reason = "invalid_pdf_page"

        manifest = manifest_by_id.get(document_id)

        if reason is None and manifest is None:
            reason = "document_id_not_in_manifest"

        if reason is None and COMPANY_ALIASES.get(manifest.get("ticker", ""), manifest.get("ticker", "")) != COMPANY_ALIASES.get(company, company):
            reason = "manifest_company_mismatch"

        if reason is None and manifest.get("filename") != source_file:
            reason = "manifest_filename_mismatch"

        role = row.get("fact_role", "primary").strip()

        if role not in {"primary", "comparative"}:
            reason = reason or "invalid_fact_role"

        if reason is None:
            expected_fy = fy

            if role == "comparative":
                try:
                    expected_fy = f"FY{int(fy[2:]) + 1}"
                except (ValueError, IndexError):
                    reason = "invalid_comparative_financial_year"

            if reason is None and manifest.get("financial_year") != expected_fy:
                reason = "manifest_financial_year_mismatch"

        try:
            if reason is None:
                printed_value = parse_value(value_printed)
                canonical_unit, _ = parse_inr_unit(unit_printed)
                value_crore = Decimal(str(to_inr_crore(printed_value, unit_printed)))
        except ValueError as exc:
            reason = (
                "currency_not_explicitly_inr"
                if "Non-INR currency" in str(exc)
                else str(exc)
            )

        key = (company, fy, item, role)

        if reason is None and key in seen:
            reason = "duplicate_company_year_line_item_requires_restatement_resolution"

        if reason:
            rejected.append({
                "review_row": number,
                "company": company,
                "financial_year": fy,
                "line_item": item,
                "reason": reason,
            })
            continue

        seen.add(key)

        prepared.append({
            "company": company,
            "financial_year": fy,
            "line_item": item,
            "statement_type": row.get("statement_type", ""),
            "value_crore": str(value_crore),
            "value_as_printed": str(printed_value),
            "unit_as_printed": canonical_unit,
            "source_file": source_file,
            "document_id": document_id,
            "pdf_page": str(int(page)),
            "printed_page": row.get("printed_page", ""),
            "reporting_basis": "consolidated",
            "accounting_framework": "Ind AS",
            "validation_status": "hand_verified",
            "approved_for_database": "true",
            "fact_role": role,
            "restated": row.get("restated", "false"),
            "one_off": row.get("one_off", "false"),
            "one_off_treatment": row.get("one_off_treatment", "none"),
            "sign_adjusted": row.get("sign_adjusted", "false"),
            "original_value_as_parsed": row.get("original_value_as_parsed", ""),
            "override_reason": "",
            "override_reviewer": row.get("reviewer_name", ""),
            "missing_reason": "",
        })

    return prepared, rejected


# Backward-compatible public name used by the existing test suite.
# New project workflow: src.financial_analysis.standardise_extracted_facts.
prepare_standardised_facts = prepare


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--review", default="reports/financial_fact_value_review.csv")
    parser.add_argument("--manifest", default="reports/source_manifest.csv")
    parser.add_argument("--output", default="data/processed/standardised_financial_facts.csv")
    parser.add_argument("--rejections", default="reports/financial_fact_preparation_rejections.csv")
    args = parser.parse_args()

    review_rows = read_csv(ROOT / args.review)
    manifest_rows = read_csv(ROOT / args.manifest)

    prepared, rejected = prepare(review_rows, manifest_rows)

    fields = [
        "company", "financial_year", "line_item", "statement_type",
        "value_crore", "value_as_printed", "unit_as_printed",
        "source_file", "document_id", "pdf_page", "printed_page",
        "reporting_basis", "accounting_framework", "validation_status",
        "approved_for_database", "fact_role", "restated", "one_off",
        "one_off_treatment", "sign_adjusted", "original_value_as_parsed",
        "override_reason", "override_reviewer", "missing_reason",
    ]

    write_csv(prepared, ROOT / args.output, fields)

    write_csv(
        rejected,
        ROOT / args.rejections,
        ["review_row", "company", "financial_year", "line_item", "reason"],
    )

    print(json.dumps({
        "approved_facts_prepared": len(prepared),
        "approved_facts_rejected": len(rejected),
        "output": args.output,
        "rejections": args.rejections,
        "database_build_allowed": bool(prepared),
    }, indent=2))

    if not prepared:
        raise SystemExit("No explicitly approved facts are available.")


if __name__ == "__main__":
    main()
