"""Streamlit landing page for the Corporate Finance Intelligence system."""
import streamlit as st

from dashboard_data import DATABASE_FILE, database_rows, company_options

st.set_page_config(page_title="Corporate Finance Intelligence", page_icon="📊", layout="wide")
st.title("Corporate Finance Intelligence — Document RAG")
st.caption("Evidence-grounded research across 25 annual reports from five Indian IT companies")
st.success("Document-RAG release: annual-report retrieval, company/FY filtering, and evidence-grounded research assistant.")
st.warning("Structured financial analytics are not enabled in this release. Financial facts are awaiting source-level verification and approval; ratios, peer comparisons and anomaly findings are therefore unavailable.")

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

st.subheader("Research workspace")
st.markdown(
    "- **Financial Research Assistant:** document-grounded answers from retrieved annual-report passages.\n"
    "- **Company Overview, Financial Health, Comparative Analysis and Anomaly Investigation:** reserved for a future release after the underlying financial observations are verified and approved."
)
st.caption("This release does not publish numerical financial analysis. No financial values are inferred or fabricated.")
