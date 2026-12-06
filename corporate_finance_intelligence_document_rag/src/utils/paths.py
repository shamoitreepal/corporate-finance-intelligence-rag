"""Repository path helpers for the Corporate Finance Intelligence project."""

from __future__ import annotations

from pathlib import Path


_REPO_MARKERS = ("configs", "docs", "src")


def find_repo_root(start_path: str | Path | None = None) -> Path:
    """Find the repository root by walking upwards from *start_path*.

    If no path is supplied, discovery starts from this file. The root is
    identified by the presence of the project's configs/, docs/ and src/
    directories.
    """
    start = Path(start_path).expanduser() if start_path is not None else Path(__file__)
    if start.is_file():
        start = start.parent
    start = start.resolve()

    for candidate in (start, *start.parents):
        if all((candidate / marker).is_dir() for marker in _REPO_MARKERS):
            return candidate

    raise FileNotFoundError(
        f"Could not locate project root from '{start}'. Expected directories: "
        f"{', '.join(_REPO_MARKERS)}."
    )


def resolve_repo_path(
    path_value: str | Path,
    repo_root: str | Path | None = None,
    *,
    must_exist: bool = False,
) -> Path:
    """Resolve a configured relative path against the repository root.

    Absolute paths and paths escaping the repository are rejected so project
    configuration remains portable and generated files stay inside the repo.
    """
    if path_value is None:  # defensive: callers should handle optional paths
        raise ValueError("A null path cannot be resolved.")

    raw_path = Path(path_value).expanduser()
    if raw_path.is_absolute():
        raise ValueError(f"Configured paths must be relative, got: {raw_path}")

    root = Path(repo_root).expanduser().resolve() if repo_root else find_repo_root()
    resolved = (root / raw_path).resolve()

    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(
            f"Configured path '{path_value}' escapes the repository root '{root}'."
        ) from exc

    if must_exist and not resolved.exists():
        raise FileNotFoundError(f"Configured path does not exist: {resolved}")

    return resolved


def ensure_directory(path: str | Path) -> Path:
    """Create *path* and its parents if needed, then return the resolved path."""
    directory = Path(path).expanduser().resolve()
    directory.mkdir(parents=True, exist_ok=True)
    return directory
