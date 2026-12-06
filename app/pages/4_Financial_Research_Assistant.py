"""Evidence-grounded research assistant with selectable retrieval strategy."""
import pandas as pd
import streamlit as st

from src.orchestration.factory import build_orchestrator

st.set_page_config(page_title="Financial Research Assistant", layout="wide")
st.title("Financial Research Assistant")
st.caption(
    "NUMERIC uses whitelisted DuckDB tools; DOCUMENT uses annual-report retrieval; "
    "HYBRID uses both. Numerical claims remain gated by validated database facts."
)

retrieval_label = st.selectbox(
    "Document retrieval strategy",
    ["BM25 (keyword)", "Dense (embeddings)", "Hybrid (dense + BM25)"],
    index=0,
    help=(
        "BM25 works without loading the embedding model and is useful for a local smoke test. "
        "Dense and Hybrid require the configured Sentence Transformers model."
    ),
)
retrieval_mode = {
    "BM25 (keyword)": "bm25",
    "Dense (embeddings)": "dense",
    "Hybrid (dense + BM25)": "hybrid",
}[retrieval_label]

answer_label = st.selectbox(
    "Answer generation",
    ["Local evidence-only (no API)", "Gemini generated answer"],
    index=0,
    help=(
        "Local mode performs retrieval and displays source evidence without an LLM. "
        "Gemini mode generates a grounded narrative and requires GEMINI_API_KEY."
    ),
)
answer_mode = "local" if answer_label.startswith("Local") else "gemini"

question = st.text_area(
    "Research question",
    placeholder="Example: What risks does the FY2025 annual report identify for Infosys?",
)
if st.button("Research", type="primary"):
    if not question.strip():
        st.warning("Enter a question.")
    else:
        try:
            orchestrator = build_orchestrator(retrieval_mode=retrieval_mode, answer_mode=answer_mode)
            with st.spinner("Retrieving evidence and validating the answer..."):
                result = orchestrator.answer(question)
            if result.get("abstained"):
                st.warning(result.get("answer") or "The system abstained.")
            else:
                st.markdown(result.get("answer") or "Evidence retrieved; no answer was generated.")
            st.caption(
                f"Route: {result['route']} | Retrieval: {retrieval_label} | "
                f"Abstained: {result.get('abstained', False)}"
            )
            if result.get("validation"):
                st.json(result["validation"])

            numeric = result.get("numeric_evidence", [])
            documents = result.get("document_evidence", [])
            with st.expander(f"Structured financial evidence ({len(numeric)})"):
                if numeric:
                    st.dataframe(pd.json_normalize(numeric), use_container_width=True, hide_index=True)
                else:
                    st.info("No structured financial evidence was retrieved.")
            with st.expander(f"Annual-report evidence ({len(documents)})", expanded=True):
                if documents:
                    citation_rows = []
                    for item in documents:
                        citation_rows.append({
                            "Company": item.get("company") or item.get("ticker"),
                            "Financial year": item.get("financial_year"),
                            "Section": item.get("section"),
                            "PDF page": item.get("page_start", item.get("page_number")),
                            "Source file": item.get("source_file"),
                            "Chunk ID": item.get("chunk_id"),
                            "Passage": item.get("text", ""),
                        })
                    st.dataframe(
                        pd.DataFrame(citation_rows),
                        use_container_width=True,
                        hide_index=True,
                        column_config={"Passage": st.column_config.TextColumn(width="large")},
                    )
                else:
                    st.info("No annual-report passages were retrieved.")
        except Exception as exc:
            st.error(f"Research pipeline unavailable: {exc}")
            st.info(
                "Check the DuckDB document database, restored RAG assets, selected retrieval "
                "dependencies, Gemini model configuration and GEMINI_API_KEY."
            )
