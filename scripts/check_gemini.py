"""Check Gemini configuration and optionally make one live API request.

Safe by default: no network request is made unless --live is supplied.
The API key is read from the project's ignored .env file or process environment
and is never printed.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.utils.config import get_gemini_api_key, load_configs, load_local_env, require_value


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="Send one minimal request to the configured Gemini model (may incur API usage).",
    )
    args = parser.parse_args()

    try:
        load_local_env(ROOT)
        configs = load_configs(ROOT)
        model_cfg = configs["model"]
        llm_cfg = model_cfg["llm"]
        model_name = require_value(model_cfg, "llm.model_name")
        api_key = get_gemini_api_key(model_cfg)
    except Exception as exc:
        print(f"Gemini preflight: BLOCKED — {exc}")
        return 2

    try:
        from google import genai
    except ImportError:
        print("Gemini preflight: BLOCKED — google-genai is not installed.")
        print("Install with: python -m pip install google-genai")
        return 2

    print("Gemini preflight: PASSED")
    print(f"Provider: {llm_cfg.get('provider', 'not specified')}")
    print(f"Configured model: {model_name}")
    print("API key: present (value hidden)")
    print("SDK: installed")

    if not args.live:
        print("Live API check: skipped (safe preflight only)")
        print("To verify model access, run: python scripts/check_gemini.py --live")
        return 0

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents="Reply with exactly: GEMINI_CONNECTION_OK",
        )
        answer = (getattr(response, "text", None) or "").strip()
        if not answer:
            print("Live API check: FAILED — Gemini returned an empty response.")
            return 1
        print("Live API check: PASSED")
        print(f"Model response: {answer[:200]}")
        return 0
    except Exception as exc:
        # Avoid printing request objects or credentials; report a concise SDK error.
        print(f"Live API check: FAILED — {type(exc).__name__}: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
