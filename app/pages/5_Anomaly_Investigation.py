import streamlit as st

from dashboard_data import company_options, anomaly_facts

st.set_page_config(page_title="Anomaly Investigation", layout="wide")
st.title("Anomaly Investigation")
company = st.selectbox("Company", ["All companies"] + company_options())
data = anomaly_facts(None if company == "All companies" else company)

if data is None:
    st.info("DuckDB is unavailable. Build and populate the validated database first.")
elif data.empty:
    st.info("No anomaly signals are available for this selection.")
else:
    st.dataframe(data, use_container_width=True, hide_index=True)
    st.caption("Statistical anomalies are investigation signals only; they are not evidence of misconduct.")
