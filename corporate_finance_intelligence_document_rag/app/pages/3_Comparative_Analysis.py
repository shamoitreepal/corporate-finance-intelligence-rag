import streamlit as st
import pandas as pd
import plotly.express as px

from dashboard_data import YEARS, benchmark_facts

st.set_page_config(page_title="Comparative Analysis", layout="wide")
st.title("Comparative Analysis")
year = st.selectbox("Financial year", YEARS, index=len(YEARS)-1)
metric = st.selectbox("Metric", [
    "total_debt", "net_debt", "free_cash_flow", "ebitda", "ebit",
    "gross_profit", "operating_profit", "revenue_growth_pct", "pbt_margin_pct", "pat_margin_pct",
    "ebitda_margin_pct", "adjusted_ebitda_margin_pct",
    "total_expenses_to_revenue_pct", "employee_cost_to_revenue_pct",
    "finance_cost_to_revenue_pct", "depreciation_to_revenue_pct",
    "current_ratio", "debt_to_equity",
    "roe_pct", "roa_pct", "roce_pct", "fcf_margin_pct",
])
data = benchmark_facts(year, metric)

if data is None:
    st.info("DuckDB is unavailable. Build the database after source review.")
elif data.empty:
    st.info("No comparable validated peer observations exist for this metric/year.")
else:
    frame = pd.DataFrame(data)
    fig = px.bar(frame, x="company", y="value", color="company",
                 title=f"{metric} — {year}", hover_data=["peer_median", "peer_rank", "rank_direction"])
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(frame, use_container_width=True, hide_index=True)
    warnings = frame["comparability_warning"].dropna().unique().tolist()
    if warnings:
        st.warning("; ".join(warnings))
