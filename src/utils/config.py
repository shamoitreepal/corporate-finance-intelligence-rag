"""Configuration loading and validation.

YAML null values are preserved as Python None. Values that are undecided may
remain None during project setup; use require_value() at the point where a
specific setting becomes necessary.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Mapping

import yaml

from src.utils.paths import find_repo_root, resolve_repo_path


_CONFIG_FILES = {
    "settings": Path("configs/settings.yaml"),
    "companies": Path("configs/companies.yaml"),
    "model": Path("configs/model_config.yaml"),
}


def _load_yaml(path: Path) -> dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as file:
            content = yaml.safe_load(file)
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Required configuration file not found: {path}") from exc
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML in configuration file '{path}': {exc}") from exc

    if not isinstance(content, dict):
        raise ValueError(f"Configuration file must contain a YAML mapping: {path}")
    return content


def _require_mapping(data: Mapping[str, Any], key: str, source: str) -> Mapping[str, Any]:
    value = data.get(key)
    if not isinstance(value, Mapping):
        raise ValueError(f"Missing or invalid required section '{key}' in {source}.")
    return value


def _validate_configs(settings: dict, companies: dict, model: dict) -> None:
    """Validate required configuration structure without rejecting intentional nulls."""
    project = _require_mapping(settings, "project", "settings.yaml")
    for key in ("name", "title"):
        if not isinstance(project.get(key), str) or not project[key].strip():
            raise ValueError(f"settings.yaml: project.{key} must be a non-empty string.")

    paths = _require_mapping(settings, "paths", "settings.yaml")
    required_path_keys = (
        "data_raw", "annual_reports_dir", "data_interim", "data_processed",
        "statements_dir", "text_dir", "index_dir", "cache_dir", "manifest_dir",
        "database_dir", "database_file", "gold_sets_dir", "eval_results_dir",
        "reports_dir", "logs_dir",
    )
    for key in required_path_keys:
        if not isinstance(paths.get(key), str) or not paths[key].strip():
            raise ValueError(f"settings.yaml: paths.{key} must be a non-empty relative path.")

    reporting = _require_mapping(settings, "reporting", "settings.yaml")
    for key in ("fy_start", "fy_end", "basis", "accounting_framework", "reporting_currency", "normalised_unit"):
        if reporting.get(key) is None:
            raise ValueError(f"settings.yaml: reporting.{key} is required and cannot be null.")

    company_defaults = _require_mapping(companies, "defaults", "companies.yaml")
    company_list = companies.get("companies")
    if not isinstance(company_list, list) or not company_list:
        raise ValueError("companies.yaml: companies must be a non-empty list.")
    seen_tickers: set[str] = set()
    for index, company in enumerate(company_list):
        if not isinstance(company, dict):
            raise ValueError(f"companies.yaml: companies[{index}] must be a mapping.")
        for key in ("ticker", "legal_name", "nse_symbol"):
            if not isinstance(company.get(key), str) or not company[key].strip():
                raise ValueError(f"companies.yaml: companies[{index}].{key} must be a non-empty string.")
        ticker = company["ticker"]
        if ticker in seen_tickers:
            raise ValueError(f"companies.yaml: duplicate ticker '{ticker}'.")
        seen_tickers.add(ticker)

    embedding = _require_mapping(model, "embedding", "model_config.yaml")
    for key in ("library", "model_name", "device"):
        if not isinstance(embedding.get(key), str) or not embedding[key].strip():
            raise ValueError(f"model_config.yaml: embedding.{key} must be a non-empty string.")

    index_config = _require_mapping(model, "index", "model_config.yaml")
    for key in ("faiss_file", "chunks_file", "bm25_file"):
        if not isinstance(index_config.get(key), str) or not index_config[key].strip():
            raise ValueError(f"model_config.yaml: index.{key} must be a non-empty relative path.")

    llm = _require_mapping(model, "llm", "model_config.yaml")
    for key in ("provider", "api_key_env"):
        if not isinstance(llm.get(key), str) or not llm[key].strip():
            raise ValueError(f"model_config.yaml: llm.{key} must be a non-empty string.")

    if not isinstance(company_defaults, Mapping):  # kept explicit for readable validation errors
        raise ValueError("companies.yaml: defaults must be a mapping.")


def _resolve_config_paths(settings: dict, model: dict, repo_root: Path) -> None:
    """Replace declared path strings with absolute Path objects inside the repo."""
    for key, value in settings["paths"].items():
        if value is not None:
            settings["paths"][key] = resolve_repo_path(value, repo_root)

    for key, value in model.get("index", {}).items():
        if value is not None:
            model["index"][key] = resolve_repo_path(value, repo_root)

    llm = model.get("llm", {})
    for key in ("cache_dir", "prompts_dir"):
        value = llm.get(key)
        if value is not None:
            llm[key] = resolve_repo_path(value, repo_root)


def load_configs(repo_root: str | Path | None = None) -> dict[str, Any]:
    """Load, validate and resolve all three project YAML configurations.

    Returns a dictionary with ``repo_root``, ``settings``, ``companies`` and
    ``model`` keys. Configured path values are returned as pathlib.Path objects.
    """
    root = Path(repo_root).expanduser().resolve() if repo_root else find_repo_root()
    loaded = {
        name: _load_yaml(root / relative_path)
        for name, relative_path in _CONFIG_FILES.items()
    }
    _validate_configs(loaded["settings"], loaded["companies"], loaded["model"])
    _resolve_config_paths(loaded["settings"], loaded["model"], root)
    loaded["repo_root"] = root
    return loaded


def require_value(config: Mapping[str, Any], dotted_key: str) -> Any:
    """Return a configured value or raise a clear error if missing/null.

    Example: require_value(configs['model'], 'llm.model_name').
    """
    current: Any = config
    for part in dotted_key.split("."):
        if not isinstance(current, Mapping) or part not in current:
            raise KeyError(f"Required configuration value '{dotted_key}' is missing.")
        current = current[part]
    if current is None:
        raise ValueError(
            f"Required configuration value '{dotted_key}' is null. Set it in the relevant YAML file before use."
        )
    if isinstance(current, str) and not current.strip():
        raise ValueError(f"Required configuration value '{dotted_key}' is empty.")
    return current



def load_local_env(repo_root: str | Path | None = None, env_file: str = ".env") -> None:
    """Load KEY=VALUE pairs from a local env file without a third-party dependency.

    Existing process environment variables always take precedence. The file is
    optional and must never be committed; secrets are not returned or logged.
    """
    root = Path(repo_root).expanduser().resolve() if repo_root else find_repo_root()
    path = root / env_file
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


def get_gemini_api_key(
    model_config: Mapping[str, Any] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
) -> str:
    """Read the Gemini key using the env-var name in model_config.

    The key itself is never logged or printed. By default, model_config is
    loaded from the project configuration.
    """
    if model_config is None:
        model_config = load_configs()["model"]
    env_name = require_value(model_config, "llm.api_key_env")
    environment = os.environ if environ is None else environ
    api_key = environment.get(env_name)
    if not api_key:
        raise RuntimeError(
            f"Environment variable '{env_name}' is not set. Set it locally before making Gemini API calls."
        )
    return api_key
