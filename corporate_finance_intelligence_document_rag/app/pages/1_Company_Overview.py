import streamlit as st
import pandas as pd

from dashboard_data import company_options, financial_facts, YEARS

st.set_page_config(page_title="Company Overview", layout="wide")
st.title("Company Overview")
companies = company_options()
company = st.selectbox("Company", companies)
year = st.selectbox("Financial year", ["All years"] + YEARS)
data = financial_facts(company, None if year == "All years" else year)

if data is None:
    st.info("DuckDB is unavailable. Build the database after source review.")
elif data.empty:
    st.info("No validated financial facts are available for this selection.")
else:
    st.dataframe(data, use_container_width=True, hide_index=True)
    st.caption("Every row retains its original printed value/unit, source PDF and PDF page.")
