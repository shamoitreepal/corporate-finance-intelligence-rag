import streamlit as st

from dashboard_data import company_options, ratio_facts, YEARS

st.set_page_config(page_title="Financial Health", layout="wide")
st.title("Financial Health")
company = st.selectbox("Company", company_options())
year = st.selectbox("Financial year", ["All years"] + YEARS)
data = ratio_facts(company, None if year == "All years" else year)

if data is None:
    st.info("DuckDB is unavailable. Build the database after source review.")
elif data.empty:
    st.info("No validated ratios are available. Check statement validation and missing-input reasons.")
else:
    st.dataframe(data, use_container_width=True, hide_index=True)
    st.caption("Ratios use documented formulas and validated inputs only. NULL values carry reason codes.")
