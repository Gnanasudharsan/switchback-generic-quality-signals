"""Unit tests for the scheduled refresh check (no network, fake BigQuery client)."""

from __future__ import annotations

import datetime as dt
from types import SimpleNamespace

import pytest

from switchback import refresh

NOW = dt.datetime(2026, 12, 20, 6, 30, 15, 123456, tzinfo=dt.UTC)


def test_checked_datasets_skips_scratch_and_foreign() -> None:
    ids = ["raw_fda", "sb_marts", "sb_spike", "other", "sb_assertions"]
    assert refresh.checked_datasets(ids) == ["raw_fda", "sb_assertions", "sb_marts"]


class FakeClient:
    """Metadata-only fake: datasets, tables (with a view), and expiries."""

    project = "proj"

    def __init__(self) -> None:
        self.expires = {
            "raw_fda.a": dt.datetime(2027, 2, 7, tzinfo=dt.UTC),
            "raw_fda.b": dt.datetime(2026, 12, 25, tzinfo=dt.UTC),
        }

    def list_datasets(self) -> list[SimpleNamespace]:
        return [SimpleNamespace(dataset_id=d) for d in ("raw_fda", "sb_assertions", "sb_spike")]

    def list_tables(self, dataset: str) -> list[SimpleNamespace]:
        if dataset == "raw_fda":
            return [
                SimpleNamespace(table_id="a", table_type="TABLE", reference="raw_fda.a"),
                SimpleNamespace(table_id="b", table_type="TABLE", reference="raw_fda.b"),
            ]
        return [SimpleNamespace(table_id="v", table_type="VIEW", reference=f"{dataset}.v")]

    def get_table(self, ref: str) -> SimpleNamespace:
        return SimpleNamespace(expires=self.expires[ref])

    def query(self, sql: str) -> None:
        raise AssertionError("the refresh check must not run queries")


def test_table_expiries_tables_only_sorted_soonest_first() -> None:
    rows = refresh.table_expiries(FakeClient())
    assert [r["table"] for r in rows] == ["raw_fda.b", "raw_fda.a"]


def test_expiring_flags_within_warn_days() -> None:
    rows = refresh.table_expiries(FakeClient())
    flagged = refresh.expiring(rows, NOW, warn_days=14)
    assert [r["table"] for r in flagged] == ["raw_fda.b"]
    assert flagged[0]["days_left"] == 4.7
    assert refresh.expiring(rows, NOW, warn_days=3) == []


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


def test_fetch_refuses_non_https() -> None:
    with pytest.raises(ValueError):
        refresh.fetch_download_index("file:///etc/passwd")
