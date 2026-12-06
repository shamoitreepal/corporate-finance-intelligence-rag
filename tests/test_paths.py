from pathlib import Path

import pytest

from src.utils.paths import find_repo_root, resolve_repo_path


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_repo_root_is_detected():
    assert find_repo_root(REPO_ROOT / "src" / "utils") == REPO_ROOT


def test_relative_path_resolves_against_repo_root():
    resolved = resolve_repo_path("data/raw", REPO_ROOT)
    assert resolved == (REPO_ROOT / "data/raw").resolve()


def test_absolute_configured_path_is_rejected():
    with pytest.raises(ValueError, match="must be relative"):
        resolve_repo_path(REPO_ROOT / "data", REPO_ROOT)


def test_path_escape_is_rejected():
    with pytest.raises(ValueError, match="escapes"):
        resolve_repo_path("../outside", REPO_ROOT)
