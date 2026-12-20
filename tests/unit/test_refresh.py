"""Unit tests for the scheduled refresh check (no network, fake BigQuery client)."""

from __future__ import annotations

import datetime as dt
from types import SimpleNamespace

import pytest

from switchback import refresh

NOW = dt.datetime(2026, 12, 20, 6, 30, 15, 123456, tzinfo=dt.UTC)


def test_keep_alive_datasets_skips_scratch_and_foreign() -> None:
    ids = ["raw_fda", "sb_marts", "sb_spike", "other", "sb_assertions"]
    assert refresh.keep_alive_datasets(ids) == ["raw_fda", "sb_assertions", "sb_marts"]


def test_expiry_target_is_under_the_sandbox_limit() -> None:
    target = refresh.expiry_target(NOW)
    assert target - NOW < dt.timedelta(days=60)
    assert target.microsecond == 0


def test_alter_statement_and_identifier_check() -> None:
    sql = refresh.alter_statement("p-1", "raw_fda", "listing", refresh.expiry_target(NOW))
    assert sql == (
        "ALTER TABLE `p-1.raw_fda.listing` "
        "SET OPTIONS (expiration_timestamp = TIMESTAMP '2027-02-17 06:30:15 UTC');"
    )
    with pytest.raises(ValueError):
        refresh.alter_statement("p", "raw_fda", "x`; DROP", NOW)


class FakeClient:
    project = "proj"

    def __init__(self) -> None:
        self.scripts: list[str] = []

    def list_datasets(self) -> list[SimpleNamespace]:
        return [SimpleNamespace(dataset_id=d) for d in ("raw_fda", "sb_assertions", "sb_spike")]

    def list_tables(self, dataset: str) -> list[SimpleNamespace]:
        if dataset == "raw_fda":
            return [
                SimpleNamespace(table_id="a", table_type="TABLE"),
                SimpleNamespace(table_id="b", table_type="TABLE"),
            ]
        return [SimpleNamespace(table_id="v", table_type="VIEW")]

    def query(self, script: str) -> SimpleNamespace:
        self.scripts.append(script)
        return SimpleNamespace(result=lambda: None)


def test_keep_alive_one_script_per_dataset_tables_only() -> None:
    client = FakeClient()
    result = refresh.keep_alive(client, NOW)
    assert result["tables"] == ["raw_fda.a", "raw_fda.b"]
    assert result["tables_per_dataset"] == {"raw_fda": 2, "sb_assertions": 0}
    assert len(client.scripts) == 1 and client.scripts[0].count("ALTER TABLE") == 2


def test_keep_alive_dry_run_runs_no_query() -> None:
    client = FakeClient()
    refresh.keep_alive(client, NOW, dry_run=True)
    assert client.scripts == []


def test_freshness_compares_export_dates() -> None:
    summary = {
        "sources": {
            "openfda_enforcement": {"source_version": "openFDA export 2026-12-08"},
            "openfda_ndc": {"source_version": "openFDA export 2026-12-18"},
            "openfda_faers_bulk": {"source_version": "no date here"},
        }
    }
    index = {
        "results": {
            "drug": {
                "enforcement": {"export_date": "2026-12-16"},
                "ndc": {"export_date": "2026-12-18"},
                "event": {"export_date": "2026-12-16"},
            }
        }
    }
    rows = {
        r["source"]: r for r in refresh.freshness(refresh.snapshot_export_dates(summary), index)
    }
    assert rows["openfda_enforcement"]["upstream_newer"] is True
    assert rows["openfda_ndc"]["upstream_newer"] is False
    assert rows["openfda_faers_bulk"]["snapshot_export_date"] is None
    assert rows["openfda_faers_bulk"]["upstream_newer"] is False


def test_snapshot_dates_from_committed_summary() -> None:
    dates = refresh.snapshot_export_dates(refresh.load_summary())
    assert dates["openfda_enforcement"] == "2026-12-08"
