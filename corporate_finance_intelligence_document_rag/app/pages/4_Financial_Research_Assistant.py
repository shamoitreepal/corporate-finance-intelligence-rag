import streamlit as st

from src.orchestration.factory import build_orchestrator
from src.orchestration.query_router import classify_query

st.set_page_config(page_title="Financial Research Assistant", layout="wide")
st.title("Financial Research Assistant")
st.caption("Document-RAG release: answers are grounded in retrieved annual-report passages. Structured financial analytics are awaiting verified source data.")
st.info("Use qualitative questions about strategy, risks, outlook, liquidity, capex and management disclosures. Numeric financial queries and hybrid numeric comparisons remain disabled until financial facts are reviewed and approved.")

question = st.text_area("Research question")
if st.button("Research", type="primary"):
    if not question.strip():
        st.warning("Enter a question.")
    else:
        route = classify_query(question)
        if route.get("route") in {"NUMERIC", "HYBRID"}:
            st.warning("This release supports document-grounded research only. Numeric financial analysis will be enabled after the underlying financial facts are verified and approved.")
            st.stop()
        try:
            orchestrator = build_orchestrator()
            with st.spinner("Retrieving evidence and validating the answer..."):
                result = orchestrator.answer(question)
            st.markdown(result["answer"] or "Evidence retrieved; no answer assembler is configured.")
            st.caption(f"Route: {result['route']} | Abstained: {result.get('abstained', False)}")
            if result.get("validation"):
                st.json(result["validation"])
            with st.expander("Structured financial evidence"):
                st.json(result.get("numeric_evidence", []))
            with st.expander("Retrieved annual-report evidence"):
                st.json(result.get("document_evidence", []))
        except Exception as exc:
            st.error(f"Research pipeline unavailable: {exc}")
            st.info(
                "Check that the bundled RAG assets are present, the configured model is available, "
                "and GEMINI_API_KEY is set in your local .env file."
            )
