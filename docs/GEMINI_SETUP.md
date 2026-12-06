# Gemini integration setup

The project already routes answers through `GeminiAnswerAssembler` in
`src/orchestration/assemble.py`. The Streamlit Financial Research Assistant
calls the validated orchestrator, which retrieves evidence, generates a
Gemini response, and checks numeric claims and citations before displaying it.

## 1. Install the SDK

From the project root:

```powershell
python -m pip install google-genai
```

## 2. Configure the API key locally

Copy `.env.example` to `.env`, then edit `.env` and put your key after
`GEMINI_API_KEY=`. Keep `.env` private. It is already excluded by `.gitignore`.
Do not share the key in chat, screenshots, or source files.

PowerShell alternative for the current terminal session:

```powershell
$env:GEMINI_API_KEY = "YOUR_KEY"
```

## 3. Run the safe preflight

```powershell
python scripts/check_gemini.py
```

This checks the project configuration, key presence, and SDK installation.
It does not send a request or print the key.

## 4. Verify live model access

```powershell
python scripts/check_gemini.py --live
```

This makes one minimal Gemini API request using the exact model configured
in `configs/model_config.yaml`. It may incur a small amount of API usage.
If it fails, read the model/access error before changing the configured model.

## 5. Run the app

```powershell
python -m streamlit run app/app.py
```

Open **Financial Research Assistant**, enter a supported question, and select
Research. The answer path uses the configured Gemini model and the project's
existing numeric/citation validation.

## Important safeguards

- Never commit `.env` or put the API key in YAML or Python files.
- The configured daily-call cap and evidence-hash cache remain active in
  `GeminiAnswerAssembler`.
- A failed validation causes a constrained retry; if validation still fails,
  the orchestrator abstains rather than presenting an ungrounded answer.
- Numeric financial answers still require the verified DuckDB financial
  database. Gemini does not replace missing or unapproved financial facts.
- The configured model identifier is tested by `--live`; do not assume the
  model is accessible merely because the SDK and key are present.
