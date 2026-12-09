"""Pure helpers in switchback.ingest.bq (no cloud calls)."""

from __future__ import annotations

import datetime as dt
from types import SimpleNamespace

from switchback.ingest.bq import TableLayout, _layout_matches, expiry_warnings

NOW = dt.datetime(2026, 12, 9, tzinfo=dt.UTC)


def test_expiry_warning_within_14_days() -> None:
    rows = [
        {"table": "raw_a.t", "expires_utc": (NOW + dt.timedelta(days=13)).isoformat(), "bytes": 1},
        {"table": "raw_b.t", "expires_utc": (NOW + dt.timedelta(days=40)).isoformat(), "bytes": 1},
        {"table": "raw_c.t", "expires_utc": None, "bytes": 1},
    ]
    flagged = expiry_warnings(rows, NOW, warn_days=14)
    assert [r["table"] for r in flagged] == ["raw_a.t"]
    assert flagged[0]["days_left"] == 13.0


def test_layout_match_detects_partition_change() -> None:
    layout = TableLayout(range_field="year", clustering=("ingredient_rxcui",))
    plain = SimpleNamespace(range_partitioning=None, clustering_fields=None, time_partitioning=None)
    assert _layout_matches(plain, None)
    assert not _layout_matches(plain, layout)
    ranged = SimpleNamespace(
        range_partitioning=SimpleNamespace(field="year"),
        clustering_fields=["ingredient_rxcui"],
        time_partitioning=None,
    )
    assert _layout_matches(ranged, layout)
