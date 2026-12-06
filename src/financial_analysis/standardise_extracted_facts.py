"""Phase 3: standardise extracted annual-report facts without auto-approval.

This module consumes the Phase 2 extractor outputs. It preserves printed values,
components, signs, dash values, uncertainty flags and provenance. INR-crore
values are explicitly labelled candidates; no row is approved for publication.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import yaml

from src.preprocessing.unit_conversion import to_inr_crore

ROOT = Path(__file__).resolve().parents[2]
STATEMENTS = {"income_statement", "balance_sheet", "cash_flow"}
COMPANY_ALIASES = {
    "Tech_Mahindra": "TECHM",
    "Tech Mahindra": "TECHM",
    "HCLTECH": "HCLT",
}
SIGN_MAGNITUDE_ITEMS = {
    "cost_of_sales", "employee_costs", "finance_costs",
    "depreciation_amortisation", "total_expenses",
    "purchase_ppe", "purchase_intangibles",
    "purchase_ppe_and_intangibles",
}

KNOWN_FLAGS = {
    "wrapped_label",
    "column_order_unverified",
    "single_value",
    "overlong_numeric_block",
    "duplicate_label_occurrence",
    "enumerator_like_value",
    "value_unparsed",
    "glyph_repaired_digit_U+03EC_family",
    "trailing_enumerator_dropped",
    "marker_unverified",
    "unit_from_sibling_statement",
}


def read_csv(path: str | Path) -> list[dict[str, str]]:
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(rows: list[dict[str, Any]], path: str | Path) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        target.write_text("", encoding="utf-8")
        return
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def parse_printed_number(value: Any) -> Decimal:
    """Parse a printed numeric token without changing its sign."""
    token = str(value or "").strip().replace(",", "").replace(" ", "")
    if not token:
        raise ValueError("blank_numeric_value")
    negative = token.startswith("(") and token.endswith(")")
    if negative:
        token = token[1:-1]
    try:
        number = Decimal(token)
    except InvalidOperation as exc:
        raise ValueError("invalid_numeric_value") from exc
    if not number.is_finite():
        raise ValueError("non_finite_numeric_value")
    return -abs(number) if negative else number


def _flags(row: dict[str, str]) -> set[str]:
    return {x.strip() for x in (row.get("flags") or "").split(";") if x.strip()}


def _component(row: dict[str, str]) -> str:
    return (row.get("component") or "").strip()


def _key(row: dict[str, str]) -> tuple[str, str, str, str, str]:
    return (
        COMPANY_ALIASES.get(row["company"], row["company"]),
        row["financial_year"],
        row["statement_type"],
        row["line_item"],
        _component(row),
    )


def _unit_label(scale: str) -> str:
    if scale not in {"crore", "million", "lakh", "billion", "thousand"}:
        raise ValueError(f"Unsupported extracted unit scale: {scale!r}")
    return f"INR {scale}"


def _canonical_vocabulary(line_item_map: dict) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for statement, items in line_item_map.items():
        for canonical in items:
            if canonical in mapping and mapping[canonical] != statement:
                raise ValueError(
                    f"Canonical item {canonical!r} appears under multiple statements."
                )
            mapping[canonical] = statement
    return mapping


def _unique_component_value(
    group: list[dict[str, Any]], item: str
) -> Decimal | None:
    matches = [
        r for r in group
        if r["line_item"] == item and not r["component"]
        and r["value_kind"] == "number"
        and r["value_crore_candidate"] not in ("", None)
    ]
    if len(matches) != 1:
        return None
    return Decimal(str(matches[0]["value_crore_candidate"]))


def _identity_checks(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Run only identities whose required, unambiguous inputs are present."""
    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in candidates:
        if row["fact_role"] == "primary":
            groups[(row["company"], row["financial_year"], row["statement_type"])].append(row)

    checks: list[dict[str, Any]] = []

    def add(company, fy, statement, name, status, detail):
        checks.append({
            "company": company,
            "financial_year": fy,
            "statement_type": statement,
            "check_name": name,
            "check_status": status,
            "detail": detail,
        })

    for (company, fy, statement), group in sorted(groups.items()):
        # Identities are only meaningful when all required facts have verified
        # same-statement currency/scale and no extraction-risk flags.
        usable = all(
            r["value_kind"] == "number"
            and r["currency_status"] == "verified_inr"
            and r["unit_status"] == "on_page_verified"
            and not r["flags"]
            for r in group
            if r["line_item"] in {
                "total_assets", "total_equity_and_liabilities",
                "total_equity", "total_liabilities", "total_income",
                "revenue", "other_income", "operating_cash_flow",
                "investing_cash_flow", "financing_cash_flow",
                "net_change_cash", "opening_cash", "closing_cash",
            }
        )

        if statement == "balance_sheet":
            assets = _unique_component_value(group, "total_assets")
            eq_liab = _unique_component_value(group, "total_equity_and_liabilities")
            equity = _unique_component_value(group, "total_equity")
            liabilities = _unique_component_value(group, "total_liabilities")

            if assets is not None and eq_liab is not None:
                if not usable:
                    add(company, fy, statement, "assets_equals_equity_and_liabilities",
                        "inconclusive", "One or more relevant rows have unit or extraction flags.")
                else:
                    diff = assets - eq_liab
                    add(company, fy, statement, "assets_equals_equity_and_liabilities",
                        "pass" if abs(diff) <= Decimal("0.5") else "review",
                        f"Difference INR crore candidate: {diff}")

            elif assets is not None and equity is not None and liabilities is not None:
                if not usable:
                    add(company, fy, statement, "assets_equals_equity_plus_liabilities",
                        "inconclusive", "One or more relevant rows have unit or extraction flags.")
                else:
                    diff = assets - equity - liabilities
                    add(company, fy, statement, "assets_equals_equity_plus_liabilities",
                        "pass" if abs(diff) <= Decimal("0.5") else "review",
                        f"Difference INR crore candidate: {diff}")

        elif statement == "income_statement":
            total_income = _unique_component_value(group, "total_income")
            revenue = _unique_component_value(group, "revenue")
            other_income = _unique_component_value(group, "other_income")
            if None not in (total_income, revenue, other_income):
                if not usable:
                    add(company, fy, statement, "total_income_equals_revenue_plus_other_income",
                        "inconclusive", "One or more relevant rows have unit or extraction flags.")
                else:
                    diff = total_income - revenue - other_income
                    add(company, fy, statement, "total_income_equals_revenue_plus_other_income",
                        "pass" if abs(diff) <= Decimal("0.5") else "review",
                        f"Difference INR crore candidate: {diff}")

        elif statement == "cash_flow":
            cfo = _unique_component_value(group, "operating_cash_flow")
            cfi = _unique_component_value(group, "investing_cash_flow")
            cff = _unique_component_value(group, "financing_cash_flow")
            net_change = _unique_component_value(group, "net_change_cash")
            opening = _unique_component_value(group, "opening_cash")
            closing = _unique_component_value(group, "closing_cash")

            if None not in (cfo, cfi, cff, net_change):
                if not usable:
                    add(company, fy, statement, "cash_flow_net_change_identity",
                        "inconclusive", "One or more relevant rows have unit or extraction flags.")
                else:
                    diff = cfo + cfi + cff - net_change
                    add(company, fy, statement, "cash_flow_net_change_identity",
                        "pass" if abs(diff) <= Decimal("0.5") else "review",
                        f"Difference INR crore candidate: {diff}")

            if None not in (opening, net_change, closing):
                if not usable:
                    add(company, fy, statement, "cash_opening_plus_change_equals_closing",
                        "inconclusive", "One or more relevant rows have unit or extraction flags.")
                else:
                    diff = opening + net_change - closing
                    add(company, fy, statement, "cash_opening_plus_change_equals_closing",
                        "pass" if abs(diff) <= Decimal("0.5") else "review",
                        f"Difference INR crore candidate: {diff}")

    return checks


def standardise_extracted_facts(
    extracted_rows: list[dict[str, str]],
    crossyear_rows: list[dict[str, str]],
    coverage_rows: list[dict[str, str]],
    manifest_rows: list[dict[str, str]],
    line_item_map: dict,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    if not extracted_rows:
        raise ValueError("Phase 2 extracted-facts file is empty.")

    required = {
        "fact_id", "company", "source_fy", "financial_year", "fact_role",
        "statement_type", "line_item", "component", "value_as_printed",
        "value_kind", "unit_scale", "unit_evidence", "currency_marker",
        "unit_status", "document_id", "source_file", "pdf_page",
        "flags", "confidence", "approval_status",
    }
    missing = required - set(extracted_rows[0])
    if missing:
        raise ValueError(f"Extractor CSV missing columns: {sorted(missing)}")

    vocabulary = _canonical_vocabulary(line_item_map)
    manifest_by_id = {r["document_id"]: r for r in manifest_rows}
    crossyear_by_key = {
        (
            COMPANY_ALIASES.get(r["company"], r["company"]),
            r["financial_year"],
            r["statement_type"],
            r["line_item"],
            (r.get("component") or "").strip(),
        ): r
        for r in crossyear_rows
    }

    output: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    seen_fact_ids: set[str] = set()

    for line_no, raw in enumerate(extracted_rows, start=2):
        row = dict(raw)
        fact_id = row["fact_id"]
        if not fact_id or fact_id in seen_fact_ids:
            raise ValueError(f"Missing or duplicate fact_id at extractor row {line_no}.")
        seen_fact_ids.add(fact_id)

        company = COMPANY_ALIASES.get(row["company"], row["company"])
        if row["statement_type"] not in STATEMENTS:
            raise ValueError(f"Invalid statement type at row {line_no}.")
        if row["line_item"] not in vocabulary:
            issues.append({
                "fact_id": fact_id,
                "issue_type": "canonical_vocabulary_gap",
                "detail": f"{row['line_item']} is absent from line_item_map.yaml",
            })
        elif vocabulary[row["line_item"]] != row["statement_type"]:
            raise ValueError(
                f"Statement vocabulary conflict for {row['line_item']} at row {line_no}."
            )

        manifest = manifest_by_id.get(row["document_id"])
        if manifest is None:
            raise ValueError(f"Unknown document_id {row['document_id']} at row {line_no}.")

        manifest_company = COMPANY_ALIASES.get(manifest["ticker"], manifest["ticker"])
        if company != manifest_company:
            raise ValueError(f"Company/document mismatch for {fact_id}.")
        if row["source_fy"] != manifest["financial_year"]:
            raise ValueError(f"Source FY/document mismatch for {fact_id}.")
        if row["source_file"] != manifest["filename"]:
            raise ValueError(f"Source filename/document mismatch for {fact_id}.")

        source_year = int(row["source_fy"][2:])
        expected_financial_year = (
            f"FY{source_year}" if row["fact_role"] == "primary"
            else f"FY{source_year - 1}"
        )
        if row["fact_role"] not in {"primary", "comparative"}:
            raise ValueError(f"Invalid fact_role for {fact_id}.")
        if row["financial_year"] != expected_financial_year:
            raise ValueError(f"Financial-year column mismatch for {fact_id}.")
        if not row["pdf_page"].isdigit() or int(row["pdf_page"]) < 1:
            raise ValueError(f"Invalid PDF page for {fact_id}.")

        value_kind = row["value_kind"]
        numeric_value: Decimal | None = None
        candidate_crore_as_printed: Decimal | None = None
        candidate_crore: Decimal | None = None
        sign_adjusted = False
        currency_status = (
            "verified_inr" if row["currency_marker"] == "rupee_marker"
            else "marker_unverified"
        )
        if value_kind == "number":
            numeric_value = parse_printed_number(row["value_as_printed"])
            candidate_crore_as_printed = Decimal(str(to_inr_crore(
                numeric_value, _unit_label(row["unit_scale"])
            )))
            sign_adjusted = (
                row["line_item"] in SIGN_MAGNITUDE_ITEMS
                and candidate_crore_as_printed < 0
            )
            candidate_crore = (
                abs(candidate_crore_as_printed)
                if sign_adjusted else candidate_crore_as_printed
            )
        elif value_kind not in {"dash", "unparsed"}:
            raise ValueError(f"Unknown value_kind {value_kind!r} for {fact_id}.")

        flags = sorted(_flags(row))
        cross = crossyear_by_key.get(_key({
            **row, "company": company
        }))
        cross_status = cross["status"] if cross else "not_available"

        review_reasons = []
        if value_kind != "number":
            review_reasons.append(f"value_kind_{value_kind}")
        if currency_status != "verified_inr":
            review_reasons.append("currency_marker_unverified")
        if row["unit_status"] != "on_page_verified":
            review_reasons.append(f"unit_{row['unit_status']}")
        if row["confidence"] != "high":
            review_reasons.append("extractor_confidence_review")
        if flags:
            review_reasons.extend(f"flag_{flag}" for flag in flags)
        if cross_status in {"mismatch_parse_risk", "restatement_candidate", "non_numeric"}:
            review_reasons.append(f"crossyear_{cross_status}")
        if cross_status == "not_available":
            review_reasons.append("crossyear_check_missing")

        # Even a clean automated result remains unreviewed. Automated checks
        # are triage, not evidence of human approval or PDF-image verification.
        output.append({
            "fact_id": fact_id,
            "company": company,
            "financial_year": row["financial_year"],
            "source_fy": row["source_fy"],
            "fact_role": row["fact_role"],
            "statement_type": row["statement_type"],
            "line_item": row["line_item"],
            "component": row["component"],
            "matched_label": row["matched_label"],
            "value_as_printed": str(numeric_value) if numeric_value is not None else "",
            "value_kind": value_kind,
            "unit_scale": row["unit_scale"],
            "unit_as_printed": _unit_label(row["unit_scale"]),
            "value_crore_as_printed_candidate": (
                str(candidate_crore_as_printed)
                if candidate_crore_as_printed is not None else ""
            ),
            "value_crore_candidate": (
                str(candidate_crore) if candidate_crore is not None else ""
            ),
            "sign_adjusted_candidate": sign_adjusted,
            "currency_marker": row["currency_marker"],
            "currency_status": currency_status,
            "unit_evidence": row["unit_evidence"],
            "unit_status": row["unit_status"],
            "flags": ";".join(flags),
            "confidence": row["confidence"],
            "crossyear_status": cross_status,
            "automated_review_status": "review_required" if review_reasons else "low_risk_candidate",
            "review_reasons": ";".join(review_reasons),
            "validation_status": "parsed_unverified",
            "approval_status": "unreviewed",
            "approved_for_database": "false",
            "document_id": row["document_id"],
            "source_file": row["source_file"],
            "pdf_page": int(row["pdf_page"]),
            "printed_page": row["printed_page"],
        })

    # Statement identities run only on primary-year rows.
    checks = _identity_checks(output)
    checks_by_group: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for check in checks:
        checks_by_group[(check["company"], check["financial_year"], check["statement_type"])].append(check)

    for candidate in output:
        group_checks = checks_by_group.get((
            candidate["company"], candidate["financial_year"], candidate["statement_type"]
        ), [])
        relevant = [
            check for check in group_checks
            if check["check_status"] in {"review", "inconclusive"}
        ]
        if relevant and candidate["fact_role"] == "primary":
            candidate["automated_review_status"] = "review_required"
            reasons = [candidate["review_reasons"]] if candidate["review_reasons"] else []
            reasons.extend(f"identity_{c['check_name']}_{c['check_status']}" for c in relevant)
            candidate["review_reasons"] = ";".join(reasons)

    # Cross-year mismatches are explicitly surfaced; they are not called
    # restatements unless the extractor classified them as a restatement candidate.
    restatements = []
    for row in crossyear_rows:
        if row["status"] in {"mismatch_parse_risk", "restatement_candidate"}:
            restatements.append({
                "company": COMPANY_ALIASES.get(row["company"], row["company"]),
                "financial_year": row["financial_year"],
                "statement_type": row["statement_type"],
                "line_item": row["line_item"],
                "component": row.get("component", ""),
                "crossyear_status": row["status"],
                "primary_value_as_printed": row["primary_value"],
                "comparative_value_as_printed": row["comparative_value"],
                "primary_source_fy": row["primary_source_fy"],
                "comparative_source_fy": row["comparative_source_fy"],
                "primary_pdf_page": row["primary_page"],
                "comparative_pdf_page": row["comparative_page"],
                "primary_flags": row["primary_flags"],
                "resolution_status": "unresolved_requires_review",
            })

    missing_items = []
    for coverage in coverage_rows:
        items = [x for x in (coverage.get("missing_items") or "").split(";") if x]
        for item in items:
            missing_items.append({
                "company": COMPANY_ALIASES.get(coverage["company"], coverage["company"]),
                "financial_year": coverage["source_fy"],
                "statement_type": coverage["statement_type"],
                "document_id": coverage["document_id"],
                "line_item": item,
                "missing_reason": "not_extracted_from_text_layer",
                "approval_status": "unreviewed",
            })

    # One audit check per fact records source/role/cross-year checks.
    for candidate in output:
        issues.append({
            "fact_id": candidate["fact_id"],
            "issue_type": "automated_triage",
            "detail": candidate["review_reasons"] or "No automated risk flag; still unreviewed.",
        })

    return output, checks, restatements, missing_items


def run(input_dir: Path = ROOT / "reports",
        output_dir: Path = ROOT / "data" / "processed") -> dict[str, Any]:
    line_map_path = ROOT / "configs" / "line_item_map.yaml"
    with line_map_path.open("r", encoding="utf-8") as handle:
        line_item_map = yaml.safe_load(handle)

    candidates, checks, restatements, missing = standardise_extracted_facts(
        read_csv(input_dir / "statement_facts_extracted.csv"),
        read_csv(input_dir / "statement_crossyear_check.csv"),
        read_csv(input_dir / "statement_extraction_coverage.csv"),
        read_csv(input_dir / "source_manifest.csv"),
        line_item_map,
    )

    write_csv(candidates, output_dir / "standardised_financial_fact_candidates.csv")
    write_csv(checks, ROOT / "reports" / "phase3_statement_identity_checks.csv")
    write_csv(restatements, ROOT / "reports" / "phase3_restatement_candidates.csv")
    write_csv(missing, ROOT / "reports" / "phase3_missing_fact_candidates.csv")

    summary = {
        "candidate_rows": len(candidates),
        "primary_rows": sum(r["fact_role"] == "primary" for r in candidates),
        "comparative_rows": sum(r["fact_role"] == "comparative" for r in candidates),
        "low_risk_candidates": sum(r["automated_review_status"] == "low_risk_candidate" for r in candidates),
        "review_required": sum(r["automated_review_status"] == "review_required" for r in candidates),
        "all_rows_unreviewed": all(r["approval_status"] == "unreviewed" for r in candidates),
        "approved_rows": sum(r["approved_for_database"] == "true" for r in candidates),
        "identity_checks": len(checks),
        "identity_check_statuses": {},
        "restatement_or_parse_risk_candidates": len(restatements),
        "missing_fact_candidates": len(missing),
        "database_publishable_rows": 0,
    }
    for check in checks:
        summary["identity_check_statuses"][check["check_status"]] = (
            summary["identity_check_statuses"].get(check["check_status"], 0) + 1
        )
    summary_path = ROOT / "reports" / "phase3_standardisation_summary.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports-dir", type=Path, default=ROOT / "reports")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data" / "processed")
    args = parser.parse_args()
    result = run(args.reports_dir, args.output_dir)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
