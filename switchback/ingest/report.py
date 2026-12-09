"""``results/ingest_summary.json``: row counts, BigQuery storage and measured publication lags.

The protocol (Section 7, availability-adjusted lead time) assumed these lags, and asked Phase 2
to verify them:

* FAERS: available 13 weeks after receipt (quarterly publication);
* SDUD: 26 weeks after the end of the quarter;
* regulatory actions: 0 weeks, or the posting date where the source records one.

Lags are measured only from **dates and publication metadata**, never from signal values or
outcome counts, so this check does not look at outcome data.
"""

from __future__ import annotations

import datetime as dt
import statistics
from typing import Any

import pyarrow.parquet as pq

from switchback.ingest.manifest import load_manifest
from switchback.ingest.paths import STAGED_DIR

ASSUMED_LAG_WEEKS = {"faers": 13, "sdud": 26, "regulatory": 0}


def _staged(source: str, table: str, columns: list[str]) -> list[dict[str, Any]] | None:
    path = STAGED_DIR / source / f"{table}.parquet"
    if not path.is_file():
        return None
    rows: list[dict[str, Any]] = pq.read_table(path, columns=columns).to_pylist()
    return rows


def _quantiles(values: list[float]) -> dict[str, float | int] | None:
    if not values:
        return None
    ordered = sorted(values)
    q1, median, q3 = statistics.quantiles(ordered, n=4) if len(ordered) > 1 else (ordered[0],) * 3
    return {"n": len(ordered), "p25": q1, "median": median, "p75": q3, "max": ordered[-1]}


def _quarter_end(year: int, quarter: int) -> dt.date:
    month = quarter * 3
    next_month = dt.date(year + (month == 12), month % 12 + 1, 1)
    return next_month - dt.timedelta(days=1)


def faers_lag(manifest: Any) -> dict[str, Any]:
    """Latest receive date in openFDA versus the day it was retrieved."""
    record = manifest.sources.get("openfda_faers")
    if record is None or not record.source_version:
        return {"status": "not ingested"}
    latest_text = record.source_version.rsplit(" ", 1)[-1]
    if not latest_text.isdigit():
        return {"status": "latest receivedate unknown"}
    latest = dt.date(int(latest_text[:4]), int(latest_text[4:6]), int(latest_text[6:]))
    retrieved = dt.date.fromisoformat(record.retrieved_at_utc[:10])
    weeks = (retrieved - latest).days / 7
    return {
        "latest_receivedate": latest.isoformat(),
        "retrieved": retrieved.isoformat(),
        "lag_weeks_at_retrieval": round(weeks, 1),
        "assumed_weeks": ASSUMED_LAG_WEEKS["faers"],
        "note": "openFDA republishes FAERS quarterly, so the lag at retrieval varies between "
        "about one and two quarters depending on the day of retrieval.",
    }


def sdud_lag(manifest: Any) -> dict[str, Any]:
    """Latest quarter present in the newest SDUD file versus CMS's modified date for it."""
    rows = _staged("sdud", "utilization", ["year", "quarter"])
    record = manifest.sources.get("sdud")
    if rows is None or record is None:
        return {"status": "not ingested"}
    latest_year, latest_quarter = max((r["year"], r["quarter"]) for r in rows)
    modified = {
        int(item.split(":", 1)[0]): item.split(":", 1)[1]
        for item in (record.source_version or "").split("; ")
        if ":" in item
    }
    stamp = modified.get(latest_year, "")
    published = dt.date.fromisoformat(stamp[:10]) if len(stamp) >= 10 else None
    end = _quarter_end(latest_year, latest_quarter)
    return {
        "latest_quarter_in_snapshot": f"{latest_year}Q{latest_quarter}",
        "quarter_end": end.isoformat(),
        "file_modified": published.isoformat() if published else None,
        "lag_weeks_quarter_end_to_file": round((published - end).days / 7, 1)
        if published
        else None,
        "assumed_weeks": ASSUMED_LAG_WEEKS["sdud"],
        "note": "Measured on the last year ingested (2025). CMS restates files, so a quarter "
        "can change after its first appearance.",
    }


def sdud_latest_available(http: Any, today: dt.date) -> dict[str, Any]:
    """Newest SDUD quarter CMS has published as of ``today`` (row-count metadata only)."""
    from switchback.ingest.sources.sdud import METASTORE

    items = http.get(METASTORE, {"show-reference-ids": "false"}, use_cache=False).json()
    years = {}
    for item in items:
        title = str(item.get("title", ""))
        if title.startswith("State Drug Utilization Data ") and title[-4:].isdigit():
            years[int(title[-4:])] = (item.get("identifier"), item.get("modified"))
    latest_year = max(years)
    identifier, modified = years[latest_year]
    present = []
    for quarter in (1, 2, 3, 4):
        reply = http.get(
            f"https://data.medicaid.gov/api/1/datastore/query/{identifier}/0",
            {
                "conditions[0][property]": "quarter",
                "conditions[0][value]": str(quarter),
                "limit": "1",
                "count": "true",
                "results": "false",
            },
            use_cache=False,
        ).json()
        if int(reply.get("count") or 0) > 0:
            present.append(quarter)
    if not present:
        return {"status": f"no quarters published yet for {latest_year}"}
    end = _quarter_end(latest_year, max(present))
    return {
        "checked_on": today.isoformat(),
        "latest_published_quarter": f"{latest_year}Q{max(present)}",
        "quarter_end": end.isoformat(),
        "file_modified": str(modified)[:10],
        "weeks_since_quarter_end": round((today - end).days / 7, 1),
        "next_quarter_published": False,
        "assumed_weeks": ASSUMED_LAG_WEEKS["sdud"],
    }


def regulatory_lags() -> dict[str, Any]:
    """Posting lags for warning letters (posted - issued) and recalls (report - initiation)."""
    result: dict[str, Any] = {"assumed_weeks": ASSUMED_LAG_WEEKS["regulatory"]}
    letters = _staged("fda_warning_letters", "listing", ["posted_date", "letter_issue_date"])
    if letters is not None:
        days = [
            float((r["posted_date"] - r["letter_issue_date"]).days)
            for r in letters
            if r["posted_date"] and r["letter_issue_date"]
        ]
        weeks = _quantiles([d / 7 for d in days])
        result["warning_letters_posted_minus_issued_weeks"] = weeks
        issue_dates = [r["letter_issue_date"] for r in letters if r["letter_issue_date"]]
        result["warning_letters_issue_date_range"] = (
            [min(issue_dates).isoformat(), max(issue_dates).isoformat()] if issue_dates else None
        )
    recalls = _staged(
        "openfda_enforcement",
        "enforcement",
        ["recall_initiation_date", "report_date", "center_classification_date"],
    )
    if recalls is not None:
        to_report = [
            float((r["report_date"] - r["recall_initiation_date"]).days) / 7
            for r in recalls
            if r["report_date"] and r["recall_initiation_date"]
        ]
        result["recalls_report_minus_initiation_weeks"] = _quantiles(to_report)
    result["import_alerts"] = "date_published is itself the posting date (lag 0 by definition)"
    return result


def build_summary(
    storage: dict[str, Any] | None, sdud_live: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Assemble the summary from the manifest and staged files."""
    manifest = load_manifest()
    sources = {
        name: {
            "access": record.access,
            "source_version": record.source_version,
            "retrieved_at_utc": record.retrieved_at_utc,
            "tables": {
                t.name: {"rows_valid": t.rows_valid, "rows_rejected": t.rows_rejected}
                for t in record.tables
            },
            "complete": record.complete,
        }
        for name, record in manifest.sources.items()
    }
    return {
        "sources": sources,
        "bigquery_storage": storage,
        "publication_lags": {
            "faers": faers_lag(manifest),
            "sdud": sdud_lag(manifest),
            "sdud_live": sdud_live,
            "regulatory": regulatory_lags(),
        },
    }
