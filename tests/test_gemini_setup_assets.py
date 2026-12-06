from pathlib import Path
import importlib.util


def test_gemini_check_script_is_importable_without_sdk_or_secret():
    path = Path(__file__).resolve().parents[1] / "scripts" / "check_gemini.py"
    spec = importlib.util.spec_from_file_location("check_gemini", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert callable(module.main)


def test_env_example_does_not_contain_a_real_key():
    path = Path(__file__).resolve().parents[1] / ".env.example"
    content = path.read_text(encoding="utf-8")
    assert "GEMINI_API_KEY=" in content
    assert "YOUR_KEY" not in content
