"""Streamlit landing page for the Corporate Finance Intelligence system."""
import streamlit as st

from dashboard_data import DATABASE_FILE, database_rows, company_options

st.set_page_config(page_title="Corporate Finance Intelligence", page_icon="📊", layout="wide")
st.title("Corporate Finance Intelligence")
st.caption("Financial performance analysis and evidence-grounded annual-report research")

if not DATABASE_FILE.exists():
    st.warning(
        "The validated DuckDB database has not been built yet. Restore the source PDFs, "
        "review statement facts and follow docs/reproducibility.md."
    )
else:
    counts = {}
    for table in ("dim_company", "dim_fy", "fact_financials", "fact_ratios", "fact_benchmarks", "fact_anomalies"):
        result = database_rows(f"SELECT COUNT(*) AS n FROM {table}")
        counts[table] = 0 if result is None or result.empty else int(result.iloc[0]["n"])
    cols = st.columns(4)
    cols[0].metric("Companies", counts["dim_company"])
    cols[1].metric("Financial facts", counts["fact_financials"])
    cols[2].metric("Validated ratios", counts["fact_ratios"])
    cols[3].metric("Anomaly signals", counts["fact_anomalies"])
    if counts["fact_financials"] == 0:
        st.info(
            "The document corpus can be available while structured financial facts are still under review. "
            "Numerical analysis, ratios, peer comparisons and anomaly results remain unavailable until facts are approved."
        )

st.subheader("Research workspace")
st.markdown(
    "- **Company Overview:** source-traceable financial statement facts.\n"
    "- **Financial Health:** validated profitability, liquidity, leverage and efficiency ratios.\n"
    "- **Comparative Analysis:** peer ranks, medians and deviations.\n"
    "- **Financial Research Assistant:** numeric SQL tools plus cited annual-report retrieval.\n"
    "- **Anomaly Investigation:** statistical flags for further investigation, not misconduct findings."
)
st.caption("All numerical dashboard values are read from validated DuckDB outputs; the UI performs no financial calculations.")
