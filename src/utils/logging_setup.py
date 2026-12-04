"""Project logging configuration."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Mapping

from src.utils.paths import ensure_directory, resolve_repo_path


_PROJECT_LOGGER_NAME = "corp_fin_rag"
_HANDLER_MARKER = "_corp_fin_rag_handler"


def setup_logging(
    settings_config: Mapping[str, Any],
    *,
    repo_root: str | Path,
    log_file: str | Path | None = None,
) -> logging.Logger:
    """Configure project console logging and optional file logging.

    ``settings_config`` may be the complete settings mapping or its ``logging``
    subsection. ``log_file`` is an optional override useful for tests.
    """
    logging_config = settings_config.get("logging", settings_config)
    if not isinstance(logging_config, Mapping):
        raise ValueError("Logging configuration must be a mapping.")

    level_name = str(logging_config.get("level", "INFO")).upper()
    level = getattr(logging, level_name, None)
    if not isinstance(level, int):
        raise ValueError(f"Invalid logging level: {level_name}")

    log_format = logging_config.get(
        "format", "%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    formatter = logging.Formatter(log_format)
    logger = logging.getLogger(_PROJECT_LOGGER_NAME)
    logger.setLevel(level)
    logger.propagate = False

    # Remove only handlers installed by this function, preventing duplicates
    # when configuration is reloaded in notebooks, tests or Streamlit.
    for handler in list(logger.handlers):
        if getattr(handler, _HANDLER_MARKER, False):
            logger.removeHandler(handler)
            handler.close()

    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    setattr(console_handler, _HANDLER_MARKER, True)
    logger.addHandler(console_handler)

    to_file = bool(logging_config.get("to_file", True))
    configured_file = log_file if log_file is not None else logging_config.get("file")
    if to_file and configured_file:
        if log_file is not None:
            file_path = Path(log_file).expanduser().resolve()
        else:
            file_path = resolve_repo_path(configured_file, repo_root)
        ensure_directory(file_path.parent)
        file_handler = logging.FileHandler(file_path, encoding="utf-8")
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        setattr(file_handler, _HANDLER_MARKER, True)
        logger.addHandler(file_handler)

    return logger
