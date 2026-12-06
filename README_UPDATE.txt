CORPORATE FINANCE RAG — RETRIEVAL PRECISION UPDATE

This update improves BM25 retrieval for cybersecurity-specific questions.

INSTALL:
1. Close or stop the Streamlit app (Ctrl+C in its terminal).
2. Extract this ZIP into D:\corp-fin-rag-updated.
3. Choose Replace files if Windows asks.
4. In VS Code terminal, run:
   python -m pytest -q
5. Then test:
   python scripts/ask_document_question.py "What cybersecurity risks does Infosys discuss in FY2025?" --mode bm25 --answer-mode local
6. Restart dashboard:
   python -m streamlit run app/app.py

The update does not rebuild indexes, alter source PDFs, approve financial facts,
or require additional packages. It changes only cybersecurity-specific BM25
candidate filtering/ranking. Other query types retain the existing BM25 logic.
