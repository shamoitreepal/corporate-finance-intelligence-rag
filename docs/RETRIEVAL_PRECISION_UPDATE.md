# Retrieval precision update — v9

The cybersecurity-focused BM25 path now detects common forward-looking disclaimer and glossary/definition passages. These passages are excluded from the candidate ranking only when at least one substantive cybersecurity passage is available for the same filtered company/FY corpus. If no substantive passage exists, the earlier evidence remains available as a fallback.

This is a content-based heuristic, not a claim that all disclaimer or glossary text is irrelevant. It does not use hard-coded page numbers and does not alter other query types. Existing corpus assets and indexes remain unchanged.

Validation: run the project's full pytest suite locally. Relevance still requires human judgement across the 25 company/FY slices; metadata coverage alone is not a relevance evaluation.
