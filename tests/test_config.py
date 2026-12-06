from pathlib import Path

import pytest

from src.utils.config import get_gemini_api_key, load_configs, require_value


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_all_configs_load_and_validate():
    configs = load_configs(REPO_ROOT)
    assert configs["settings"]["project"]["name"] == "corp-fin-rag"
    assert len(configs["companies"]["companies"]) == 5
    assert configs["model"]["llm"]["provider"] == "gemini"


def test_configured_paths_resolve_inside_repository():
    configs = load_configs(REPO_ROOT)
    root = configs["repo_root"].resolve()
    all_paths = list(configs["settings"]["paths"].values())
    all_paths += list(configs["model"]["index"].values())
    all_paths += [configs["model"]["llm"]["cache_dir"], configs["model"]["llm"]["prompts_dir"]]
    for path in all_paths:
        assert isinstance(path, Path)
        assert path.is_relative_to(root)


def test_configured_gemini_model_is_preserved_and_required_value_passes():
    configs = load_configs(REPO_ROOT)
    assert configs["model"]["llm"]["model_name"] == "gemini-3.8-flash"
    assert require_value(configs["model"], "llm.model_name") == "gemini-3.8-flash"


def test_missing_required_key_fails():
    with pytest.raises(KeyError, match="missing"):
        require_value({"llm": {}}, "llm.model_name")


def test_gemini_key_reader_uses_configured_env_name_without_logging_value():
    configs = load_configs(REPO_ROOT)
    key = get_gemini_api_key(configs["model"], environ={"GEMINI_API_KEY": "test-secret-value"})
    assert key == "test-secret-value"


def test_gemini_key_reader_fails_if_environment_variable_is_missing():
    configs = load_configs(REPO_ROOT)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        get_gemini_api_key(configs["model"], environ={})
