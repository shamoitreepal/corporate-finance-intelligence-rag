
import csv
import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

from hybrid_retrieval import hybrid_retrieve


# ==================================================
# 1. CONFIGURATION
# ==================================================

ROOT = Path(__file__).resolve().parents[2]

load_dotenv(ROOT / ".env")

MODEL_NAME = "gemini-3.8-flash"

CHUNKS_FILE = ROOT / "data" / "processed" / "chunks.jsonl"
INCOME_FILE = ROOT / "data" / "processed" / "income_statement_data.csv"
RATIOS_FILE = ROOT / "data" / "processed" / "financial_ratios.csv"

EXCLUDE_TERMS = [
    "safe harbor clause",
    "forward-looking statements",
    "internal financial control systems",
]

RISK_TERMS = [
    "key risks",
    "mitigation",
    "impact on the company",
    "risk (r)",
    "risks (r)",
]


# ==================================================
# 2. LOAD REPORT CHUNKS
# ==================================================

def load_chunks():

    chunks = []

    with open(CHUNKS_FILE, "r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                chunks.append(json.loads(line))

    return chunks


# ==================================================
# 3. LOAD STRUCTURED FINANCIAL DATA
# ==================================================

def load_csv(path):

    if not path.exists():
        return []

    with open(path, "r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def filter_records(records, company=None, financial_year=None):

    filtered = []

    for row in records:

        if company and row.get("company", "").lower() != company.lower():
            continue

        if financial_year and row.get("financial_year", "").lower() != financial_year.lower():
            continue

        filtered.append(row)

    return filtered


def format_financial_data(company=None, financial_year=None):

    income_records = filter_records(
        load_csv(INCOME_FILE),
        company,
        financial_year,
    )

    ratio_records = filter_records(
        load_csv(RATIOS_FILE),
        company,
        financial_year,
    )

    sections = []

    if income_records:

        lines = [
            "STRUCTURED INCOME STATEMENT DATA",
            "Amounts are in INR crore.",
        ]

        fields = [
            "revenue",
            "other_operating_income",
            "other_income",
            "total_income",
            "employee_costs",
            "finance_costs",
            "depreciation",
            "total_expenses",
            "exceptional_items",
            "profit_before_tax",
            "tax_expense",
            "profit_for_year",
        ]

        for row in income_records:

            lines.append(
                f"\nCompany: {row.get('company')}"
                f"\nFinancial year: {row.get('financial_year')}"
                f"\nSource: {row.get('source_note', 'Income statement dataset')}"
                f"\nPDF page: {row.get('pdf_page', 'Not specified')}"
            )

            for field in fields:

                value = row.get(field, "")

                if value is not None and str(value).strip():
                    lines.append(f"{field}: {value}")

        sections.append("\n".join(lines))

    if ratio_records:

        lines = [
            "STRUCTURED FINANCIAL RATIOS",
            "All ratio values are percentages.",
            "PBT margin = profit before tax / revenue.",
            "PAT margin = profit for the year / revenue.",
            "These calculated margins are not operating margins.",
        ]

        fields = [
            "revenue_growth_pct",
            "pbt_margin_pct",
            "profit_for_year_margin_pct",
            "total_expenses_to_revenue_pct",
            "employee_cost_to_revenue_pct",
            "finance_cost_to_revenue_pct",
            "depreciation_to_revenue_pct",
        ]

        for row in ratio_records:

            lines.append(
                f"\nCompany: {row.get('company')}"
                f"\nFinancial year: {row.get('financial_year')}"
            )

            for field in fields:

                value = row.get(field, "")

                if value is not None and str(value).strip():
                    lines.append(f"{field}: {value}%")

        sections.append("\n".join(lines))

    if not sections:
        return "No matching structured financial records were found."

    return "\n\n".join(sections)


# ==================================================
# 4. IDENTIFY RISK-RELATED PASSAGES
# ==================================================

def is_relevant_risk_passage(text):

    text_lower = text.lower()

    if any(term in text_lower for term in EXCLUDE_TERMS):
        return False

    return any(term in text_lower for term in RISK_TERMS)


# ==================================================
# 5. EXPAND ADJACENT CHUNKS
# ==================================================

def expand_adjacent_chunks(results, all_chunks):

    chunk_id_lookup = {
        chunk["chunk_id"]: chunk
        for chunk in all_chunks
    }

    page_lookup = {}

    for chunk in all_chunks:

        key = (
            chunk["company"],
            chunk["financial_year"],
            chunk["source_file"],
            chunk["page_number"],
            chunk["chunk_number"],
        )

        page_lookup[key] = chunk

    expanded = {}

    for result in results:

        original = chunk_id_lookup.get(result["chunk_id"])

        if original is None:
            continue

        company = original["company"]
        year = original["financial_year"]
        source_file = original["source_file"]
        page_number = original["page_number"]
        chunk_number = original["chunk_number"]

        for number in (
            chunk_number - 1,
            chunk_number,
            chunk_number + 1,
        ):

            key = (
                company,
                year,
                source_file,
                page_number,
                number,
            )

            neighbour = page_lookup.get(key)

            if neighbour is not None:
                expanded[neighbour["chunk_id"]] = neighbour

    return sorted(
        expanded.values(),
        key=lambda x: (
            x["company"],
            x["financial_year"],
            x["source_file"],
            x["page_number"],
            x["chunk_number"],
        )
    )


# ==================================================
# 6. PREPARE REPORT EVIDENCE AND CITATIONS
# ==================================================

def prepare_evidence(results, all_chunks):

    relevant = [
        result
        for result in results
        if is_relevant_risk_passage(result["text"])
    ]

    if not relevant:
        relevant = results

    relevant = expand_adjacent_chunks(
        relevant,
        all_chunks,
    )

    evidence = []
    sources = {}

    for i, result in enumerate(relevant, start=1):

        source_id = f"S{i}"

        company = result["company"]
        year = result["financial_year"]
        pdf_page = result["page_number"]

        if (
            company == "TCS"
            and year == "FY2026"
            and pdf_page == 67
        ):

            citation = (
                f"[{company}, {year}, Annual Report, "
                f"PDF p. {pdf_page} (printed p. 97)]"
            )

        else:

            citation = (
                f"[{company}, {year}, Annual Report, "
                f"PDF p. {pdf_page}]"
            )

        sources[source_id] = citation

        evidence.append(
            f"""
[{source_id}]
Company: {company}
Financial year: {year}
PDF page: {pdf_page}
Chunk number: {result['chunk_number']}
Source file: {result['source_file']}

Passage:
{result['text']}
"""
        )

    return "\n".join(evidence), sources


# ==================================================
# 7. REPLACE EVIDENCE LABELS WITH CITATIONS
# ==================================================

def replace_citations(answer, sources):

    def replace_group(match):

        content = match.group(1).strip()

        labels = [
            label.strip()
            for label in content.split(",")
        ]

        if not labels:
            return match.group(0)

        citations = []

        for label in labels:

            if label not in sources:
                return match.group(0)

            citations.append(sources[label])

        return " ".join(citations)

    return re.sub(
        r"\[([^\[\]]+)\]",
        replace_group,
        answer,
    )


# ==================================================
# 8. GENERATE ANSWER
# ==================================================

def is_structured_only_request(question):
    """
    Detect explicit structured-data-only restrictions.
    """

    question_lower = question.lower()

    patterns = [
        r"structured financial data only",
        r"structured data only",
        r"financial dataset only",
        r"csv data only",
        r"using only the structured",
        r"use only the structured",
        r"based only on the structured",
        r"based on structured financial data alone",
    ]

    return any(
        re.search(pattern, question_lower)
        for pattern in patterns
    )


def generate_structured_only_answer(
    question,
    company=None,
    financial_year=None,
):
    """
    Answer exclusively from structured CSV datasets.
    Annual-report retrieval is completely bypassed.
    """

    print("\nStructured-data-only request detected.")
    print("Skipping annual-report retrieval.")

    financial_data = format_financial_data(
        company=company,
        financial_year=financial_year,
    )

    if "No matching structured financial records were found." in financial_data:
        return (
            "No matching structured financial records were found. "
            "Check the company and financial-year filters."
        )

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY not found. Check your .env file."
        )

    prompt = f"""
You are a financial research assistant analysing five Indian IT companies:
TCS, Infosys, Wipro, HCLTech and Tech Mahindra.

STRICT SOURCE RESTRICTION:

The user has explicitly requested an answer using structured financial
data only.

You must use ONLY the structured financial data provided below.
Do not use annual reports, external knowledge, remembered information,
or assumptions.

Do not mention or cite annual reports.
Do not create annual-report citations or evidence labels.
Do not make qualitative claims about business segments, geography,
management commentary, exceptional events, risks, or other disclosures.

If the structured data does not contain information needed to answer
part of the question, state that it is unavailable in the structured data.

QUESTION:
{question}

STRUCTURED FINANCIAL DATA:
{financial_data}

INSTRUCTIONS:

1. Use only the supplied structured financial data.
2. All income statement amounts are in INR crore.
3. All ratio values are percentages.
4. PBT margin means profit before tax divided by revenue.
5. PAT margin means profit for the year divided by revenue.
6. Never call PBT margin or PAT margin an operating margin.
7. Do not invent values or fill missing values with zero.
8. FY2022 revenue growth is unavailable because FY2021 is outside
   the structured dataset.
9. Clearly identify the company and financial year for each figure.
10. For year-on-year comparisons, calculate changes only from values
    available in the supplied data.
11. Distinguish percentage changes from percentage-point changes.
12. If calculating a margin change, report the difference in percentage
    points and, where useful, in basis points.
13. You may calculate arithmetic comparisons from the supplied figures,
    but do not present arithmetic associations as proven causal explanations.
14. Do not add qualitative explanations unsupported by the structured data.
15. Identify the structured financial dataset as the source.
16. Keep the answer concise, professional and clearly structured.
"""

    print("\nGenerating structured-data-only answer with Gemini...")

    client = genai.Client(api_key=api_key)

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.2,
        ),
    )

    answer = response.text

    if not answer:
        return "Gemini returned an empty response."

    return answer


def generate_answer(question, company=None, financial_year=None):

    # Structured-data-only questions bypass report retrieval.
    if is_structured_only_request(question):
        return generate_structured_only_answer(
            question,
            company=company,
            financial_year=financial_year,
        )

    print("\nLoading report chunks...")

    all_chunks = load_chunks()

    print(f"Total chunks loaded: {len(all_chunks)}")

    print("\nRunning hybrid retrieval...")

    results = hybrid_retrieve(
        question,
        company=company,
        financial_year=financial_year,
    )

    print("\nLoading structured financial data...")

    financial_data = format_financial_data(
        company=company,
        financial_year=financial_year,
    )

    if not results and "No matching" in financial_data:
        return "No relevant report passages or financial records were found."

    evidence_text = ""
    sources = {}

    if results:

        print("\nPreparing report evidence...")

        evidence_text, sources = prepare_evidence(
            results,
            all_chunks,
        )

        print(f"Evidence passages prepared: {len(sources)}")

    if not results:
        evidence_text = "No relevant annual-report passages were retrieved."

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY not found. Check your .env file."
        )

    prompt = f"""
You are a financial research assistant analysing five Indian IT companies:
TCS, Infosys, Wipro, HCLTech and Tech Mahindra.

Answer the user's question using the annual-report evidence and structured
financial data supplied below.

QUESTION:
{question}

ANNUAL REPORT EVIDENCE:
{evidence_text}

STRUCTURED FINANCIAL DATA:
{financial_data}

INSTRUCTIONS:

1. Use annual-report passages for qualitative explanations and disclosures.

2. Use structured financial data for financial figures, comparisons,
   margins, growth rates and trends.

3. All income statement amounts are in INR crore.

4. All ratio values are percentages.

5. PBT margin means profit before tax divided by revenue.

6. PAT margin means profit for the year divided by revenue.

7. Never call PBT margin or PAT margin an operating margin.

8. If an annual report separately reports operating margin, identify it
   explicitly as reported operating margin. Do not mix it with calculated
   PBT or PAT margins.

9. Do not invent values or fill missing values with zero.

10. FY2022 revenue growth is unavailable because FY2021 is outside
    the structured dataset.

11. Clearly identify the company and financial year for each figure.

12. For multi-year comparisons, use the available financial years only.

13. Distinguish calculated ratios from annual-report-reported figures.

14. Cite annual-report claims using the supplied evidence labels,
    such as [S1] or [S2].

15. When citing multiple passages, use the labels separately, for example
    [S1] [S2]. Do not combine them into one label.

16. Never invent evidence labels.

17. For structured financial figures, identify the structured dataset
    as the source. Do not invent annual-report citations for calculated
    ratios.

18. If evidence is incomplete, explicitly acknowledge the limitation.

19. Do not claim that identified risks or trends are exhaustive.

20. Keep the answer concise, professional and clearly structured.
"""

    print("\nGenerating answer with Gemini...")

    client = genai.Client(api_key=api_key)

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.2,
        ),
    )

    answer = response.text

    if not answer:
        return "Gemini returned an empty response."

    answer = replace_citations(answer, sources)

    return answer


# ==================================================
# 9. COMMAND-LINE INTERFACE
# ==================================================

if __name__ == "__main__":

    print("\n========== CORPORATE FINANCE RAG ==========")

    question = input(
        "\nEnter your question: "
    ).strip()

    company = input(
        "Company (TCS, Infosys, Wipro, HCLTech, Tech_Mahindra; Enter for all): "
    ).strip()

    financial_year = input(
        "Financial year (e.g. FY2026; Enter for all): "
    ).strip()

    try:

        answer = generate_answer(
            question,
            company=company or None,
            financial_year=financial_year or None,
        )

        print("\n========== GENERATED ANSWER ==========\n")
        print(answer)
        print("\n======================================")

    except Exception as error:

        print("\nERROR:", error)
        raise
