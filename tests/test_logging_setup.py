from pathlib import Path

from src.utils.logging_setup import setup_logging


def test_logging_writes_to_temporary_file(tmp_path: Path):
    log_path = tmp_path / "logs" / "test.log"
    logger = setup_logging(
        {"logging": {"level": "INFO", "to_file": True, "file": "logs/app.log"}},
        repo_root=tmp_path,
        log_file=log_path,
    )
    logger.info("task05 logging smoke test")

    for handler in logger.handlers:
        handler.flush()

    assert log_path.exists()
    assert "task05 logging smoke test" in log_path.read_text(encoding="utf-8")
