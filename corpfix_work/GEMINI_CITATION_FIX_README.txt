GEMINI CITATION PROMPT FIX

Files in this patch:
- src/orchestration/assemble.py
- tests/test_gemini_citation_prompt.py

Apply:
1. Extract this ZIP into D:\corp-fin-rag-updated and allow it to overwrite the existing assemble.py.
2. From the project root, run:
   python -m pytest -q tests/test_gemini_citation_prompt.py
3. If that passes, rerun the same Gemini question:
   python scripts/ask_document_question.py "What cybersecurity risks does Infosys discuss in FY2025, and what controls does it describe to manage them?" --mode hybrid --answer-mode gemini

What changed:
- Makes the exact square-bracket chunk-ID citation format explicit and mandatory sentence by sentence.
- Prints the exact allow-listed chunk IDs in the prompt.
- Adds a final citation self-check instruction.
- Bumps the prompt version so an older cached response generated under the previous prompt is not reused.

Safety:
- The deterministic answer validator is unchanged.
- Unsupported numbers and invalid citations are still rejected.
- No evidence is auto-approved and no financial data gates are changed.

Validation performed here:
- Focused new tests passed.
- Python syntax compilation passed.
- A wider test selection included one unrelated failure because the supplied project snapshot lacks the top-level evaluation package (ModuleNotFoundError: evaluation). This patch does not modify that package.
- No live Gemini call was made during patch validation.
