
import streamlit as st
import pandas as pd

from dashboard_data import company_options, financial_facts, YEARS

st.set_page_config(
    page_title="Company Overview",
    page_icon="📊",
    layout="wide"
)

st.title("Company Overview")
st.caption(
    "Explore validated financial information extracted from "
    "the annual reports of Indian IT companies."
)

# Filters
col1, col2 = st.columns(2)

with col1:
    companies = company_options()
    company = st.selectbox("Company", companies)

with col2:
    year = st.selectbox(
        "Financial year",
        ["All years"] + list(YEARS)
    )

# Retrieve financial data
try:
    data = financial_facts(
        company,
        None if year == "All years" else year
    )

    if data is None:
        st.info(
            "### Financial database pending source verification\n\n"
            "The financial database has not yet been built because "
            "the extracted financial facts are awaiting verification "
            "and approval.\n\n"
            "**This is expected at the current project stage.** "
            "No unverified financial figures have been loaded."
        )

    elif data.empty:
        st.info(
            "No validated financial facts are currently available "
            "for this company and financial year."
        )

    else:
        st.subheader(f"{company} — Financial Information")

        st.dataframe(
            data,
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            "Every displayed observation retains its original printed "
            "value and unit, source PDF and PDF page."
        )

except Exception as exc:
    st.error(
        "The financial information could not be retrieved."
    )
    st.caption(f"Technical details: {exc}")

# Project status
st.divider()

with st.expander("About the financial data"):
    st.write(
        """
        The financial-analysis module is an extension of the
        Corporate Finance Intelligence RAG system.

        Financial observations are not loaded automatically.
        They must first pass source verification and approval.

        The document-based research assistant remains available
        independently of this financial database.
        """
    )
