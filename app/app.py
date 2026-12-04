
import csv
import sys
from pathlib import Path

import streamlit as st


# ==================================================
# 1. CONFIGURATION
# ==================================================

ROOT = Path(__file__).resolve().parents[1]

RAG_PATH = ROOT / "src" / "rag"
sys.path.insert(0, str(RAG_PATH))

from generate_answer import generate_answer

INCOME_FILE = ROOT / "data" / "processed" / "income_statement_data.csv"
RATIOS_FILE = ROOT / "data" / "processed" / "financial_ratios.csv"

COMPANIES = [
    "TCS",
    "Infosys",
    "Wipro",
    "HCLTech",
    "Tech_Mahindra",
]

YEARS = [
    "FY2022",
    "FY2023",
    "FY2024",
    "FY2025",
    "FY2026",
]


# ==================================================
# 2. LOAD DATA
# ==================================================

def load_csv(path):

    if not path.exists():
        return []

    with open(path, "r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


income_data = load_csv(INCOME_FILE)
ratio_data = load_csv(RATIOS_FILE)


def get_value(row, field):

    value = row.get(field, "")

    if value is None or str(value).strip() == "":
        return None

    try:
        return float(value)
    except ValueError:
        return None


def format_number(value):

    if value is None:
        return "N/A"

    return f"₹{value:,.2f} Cr"


def format_percentage(value):

    if value is None:
        return "N/A"

    return f"{value:.2f}%"


# ==================================================
# 3. PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Corporate Finance Intelligence",
    page_icon="📊",
    layout="wide",
)

st.title("Corporate Finance Intelligence")
st.caption(
    "Financial Performance Analysis and Retrieval-Augmented Generation "
    "for Indian IT Companies | FY2022–FY2026"
)


# ==================================================
# 4. SIDEBAR FILTERS
# ==================================================

st.sidebar.header("Analysis Filters")

selected_company = st.sidebar.selectbox(
    "Select Company",
    ["All Companies"] + COMPANIES,
)

selected_year = st.sidebar.selectbox(
    "Select Financial Year",
    ["All Years"] + YEARS,
)


# ==================================================
# 5. FILTER DATA
# ==================================================

filtered_ratios = [
    row for row in ratio_data
    if (
        selected_company == "All Companies"
        or row["company"] == selected_company
    )
    and (
        selected_year == "All Years"
        or row["financial_year"] == selected_year
    )
]

filtered_income = [
    row for row in income_data
    if (
        selected_company == "All Companies"
        or row["company"] == selected_company
    )
    and (
        selected_year == "All Years"
        or row["financial_year"] == selected_year
    )
]


# ==================================================
# 6. FINANCIAL PERFORMANCE
# ==================================================

st.header("Financial Performance")

if selected_company != "All Companies" and selected_year != "All Years":

    income_row = next(
        (
            row for row in filtered_income
            if row["company"] == selected_company
            and row["financial_year"] == selected_year
        ),
        None,
    )

    ratio_row = next(
        (
            row for row in filtered_ratios
            if row["company"] == selected_company
            and row["financial_year"] == selected_year
        ),
        None,
    )

    if income_row and ratio_row:

        revenue = get_value(income_row, "revenue")
        pbt = get_value(income_row, "profit_before_tax")
        pat = get_value(income_row, "profit_for_year")

        pbt_margin = get_value(ratio_row, "pbt_margin_pct")
        pat_margin = get_value(ratio_row, "profit_for_year_margin_pct")

        col1, col2, col3, col4, col5 = st.columns(5)

        col1.metric("Revenue", format_number(revenue))
        col2.metric("PBT", format_number(pbt))
        col3.metric("PAT", format_number(pat))
        col4.metric("PBT Margin", format_percentage(pbt_margin))
        col5.metric("PAT Margin", format_percentage(pat_margin))

    else:
        st.warning("Financial data not available for this selection.")

else:

    col1, col2, col3 = st.columns(3)

    col1.metric("Companies", "5")
    col2.metric("Financial Years", "5")
    col3.metric("Company-Year Records", str(len(filtered_ratios)))


# ==================================================
# 7. COMPANY COMPARISON
# ==================================================

st.divider()
st.header("Company Comparison")

if selected_year == "All Years":

    st.subheader("Five-Year Average Financial Ratios")

    for field, label in [
        ("revenue_growth_pct", "Average Revenue Growth"),
        ("pbt_margin_pct", "Average PBT Margin"),
        ("profit_for_year_margin_pct", "Average PAT Margin"),
    ]:

        chart_data = {}

        for company in COMPANIES:

            values = [
                get_value(row, field)
                for row in ratio_data
                if row["company"] == company
            ]

            values = [value for value in values if value is not None]

            if values:
                chart_data[company] = sum(values) / len(values)

        st.subheader(label)

        if chart_data:
            st.bar_chart(chart_data)

else:

    st.subheader(f"Company Comparison — {selected_year}")

    for field, label in [
        ("pbt_margin_pct", "PBT Margin"),
        ("profit_for_year_margin_pct", "PAT Margin"),
        ("revenue_growth_pct", "Revenue Growth"),
    ]:

        chart_data = {}

        for company in COMPANIES:

            row = next(
                (
                    item for item in ratio_data
                    if item["company"] == company
                    and item["financial_year"] == selected_year
                ),
                None,
            )

            if row:
                value = get_value(row, field)

                if value is not None:
                    chart_data[company] = value

        st.subheader(label)

        if chart_data:
            st.bar_chart(chart_data)


# ==================================================
# 8. COMPANY FINANCIAL TREND
# ==================================================

st.divider()
st.header("Financial Trends")

trend_company = (
    selected_company
    if selected_company != "All Companies"
    else st.selectbox("Choose a company for trend analysis", COMPANIES)
)

trend_fields = {
    "Revenue Growth": "revenue_growth_pct",
    "PBT Margin": "pbt_margin_pct",
    "PAT Margin": "profit_for_year_margin_pct",
}

for label, field in trend_fields.items():

    chart_data = {}

    for year in YEARS:

        row = next(
            (
                item for item in ratio_data
                if item["company"] == trend_company
                and item["financial_year"] == year
            ),
            None,
        )

        if row:
            value = get_value(row, field)

            if value is not None:
                chart_data[year] = value

    st.subheader(label)

    if chart_data:
        st.line_chart(chart_data)


# ==================================================
# 9. FINANCIAL DATA TABLE
# ==================================================

st.divider()
st.header("Financial Data")

if filtered_income:

    display_fields = [
        "company",
        "financial_year",
        "revenue",
        "total_income",
        "employee_costs",
        "total_expenses",
        "profit_before_tax",
        "tax_expense",
        "profit_for_year",
    ]

    st.dataframe(
        [
            {
                field: row.get(field, "")
                for field in display_fields
            }
            for row in filtered_income
        ],
        use_container_width=True,
    )


# ==================================================
# 10. RAG QUESTION ANSWERING
# ==================================================

st.divider()
st.header("Ask the Financial Intelligence Assistant")

st.write(
    "Ask questions about company performance, profitability, "
    "annual-report disclosures and financial comparisons."
)

question = st.text_area(
    "Enter your question",
    placeholder=(
        "Example: Compare the profitability trends of TCS and Infosys "
        "during FY2022–FY2026."
    ),
)

rag_company = st.selectbox(
    "Company filter",
    ["All Companies"] + COMPANIES,
)

rag_year = st.selectbox(
    "Financial year filter",
    ["All Years"] + YEARS,
)

if st.button("Generate Answer", type="primary"):

    if not question.strip():

        st.warning("Please enter a question.")

    else:

        with st.spinner("Retrieving evidence and generating answer..."):

            try:

                answer = generate_answer(
                    question,
                    company=(
                        None
                        if rag_company == "All Companies"
                        else rag_company
                    ),
                    financial_year=(
                        None
                        if rag_year == "All Years"
                        else rag_year
                    ),
                )

                st.subheader("Generated Answer")
                st.markdown(answer)

            except Exception as error:

                st.error(f"An error occurred: {error}")


# ==================================================
# 11. FOOTER
# ==================================================

st.divider()

st.caption(
    "Corporate Finance Intelligence | "
    "Five Indian IT Companies | FY2022–FY2026"
)
