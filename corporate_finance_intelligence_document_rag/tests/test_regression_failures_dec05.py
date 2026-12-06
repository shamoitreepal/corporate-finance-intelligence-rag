import csv
import json
from pathlib import Path

import pytest

from evaluation.metrics import precision_at_k


def test_precision_at_k_counts_duplicate_chunk_ids_as_nonrelevant_slots():
    assert precision_at_k(["a", "a", "b"], {"a", "b"}, 3) == pytest.approx(2 / 3)


def _write_fact_csv(path, **overrides):
    row = {
        "company_id": "TCS", "financial_year": "FY2025", "line_item_id": "revenue",
        "value_crore": "100", "value_as_printed": "100", "unit_as_printed": "INR crore",
        "document_id": "TCS_FY2025", "pdf_page": "10", "validation_status": "parsed_unverified",
        "reporting_basis": "consolidated", "accounting_framework": "Ind AS",
    }
    row.update(overrides)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)


def test_financial_builder_rejects_unverified_before_database_access(tmp_path, monkeypatch):
    import src.financial_analysis.build_database as builder
    source = tmp_path / "facts.csv"
    _write_fact_csv(source)
    monkeypatch.setattr(builder, "initialise_database", lambda *_: pytest.fail("database accessed"))
    with pytest.raises(ValueError, match="not approved for financial loading"):
        builder.load_financial_facts(source)


def test_financial_builder_rejects_standalone_before_database_access(tmp_path, monkeypatch):
    import src.financial_analysis.build_database as builder
    source = tmp_path / "facts.csv"
    _write_fact_csv(source, validation_status="hand_verified", reporting_basis="standalone")
    monkeypatch.setattr(builder, "initialise_database", lambda *_: pytest.fail("database accessed"))
    with pytest.raises(ValueError, match="not explicitly consolidated"):
        builder.load_financial_facts(source)


def test_anomaly_loader_serialises_page_provenance(monkeypatch):
    import src.financial_analysis.build_database as builder
    class FakeConnection:
        def __init__(self): self.calls = []; self.closed = False
        def executemany(self, sql, rows): self.calls.append((sql, list(rows)))
        def close(self): self.closed = True
    fake = FakeConnection()
    monkeypatch.setattr(builder, "initialise_database", lambda _path: fake)
    count = builder.load_anomaly_results([{
        "company_id":"TCS", "financial_year":"FY2025", "metric":"revenue",
        "observed":100.0, "unit":"INR crore", "method":"historical_MAD_and_peer_MAD",
        "source_pages":[12,13], "interpretation":"Investigation signal only.",
    }], database_file="ignored.duckdb")
    assert count == 1
    assert json.loads(fake.calls[0][1][0][-2]) == [12,13]
    assert fake.closed


def test_env_example_exists_and_does_not_contain_real_key():
    path = Path(__file__).resolve().parents[1] / ".env.example"
    content = path.read_text(encoding="utf-8")
    assert "GEMINI_API_KEY=" in content
    assert "AIza" not in content
