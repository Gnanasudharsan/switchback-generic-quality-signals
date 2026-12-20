"""Scheduled refresh check (Phase 9, ADR 0008): table expiry warning and upstream freshness.

A full rebuild cannot run in GitHub Actions: two sources are manual downloads (import alerts,
inspections) and firm resolution reads the staged files of every source from local disk. Extending
table expiry from CI was tried and rejected: the sandbox refused ``ALTER TABLE ... SET OPTIONS
(expiration_timestamp)`` on existing tables even 50 days ahead (D-038). So the weekly job is
read-only:

1. **Expiry.** List every table in the Switchback datasets with its expiry, and fail when one
   expires within 14 days, so GitHub emails the owner to run the local rebuild (docs/runbook.md).
2. **Freshness.** Compare openFDA's published export dates with the dates of the snapshot this
   repo was built from (``results/ingest_summary.json``). A newer upstream export is reported,
   not loaded.

The job's service account has a custom role with metadata permissions only
(``bigquery.datasets.get``, ``bigquery.tables.list``, ``bigquery.tables.get``): it cannot read
table data, run queries, or change or delete anything.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import urllib.request
from pathlib import Path
from typing import Any

from switchback.provenance import REPO_ROOT

WARN_DAYS = 14

CHECKED_DATASET_PREFIXES = ("raw_", "sb_")
SKIPPED_DATASETS = frozenset({"sb_spike"})
"""Phase 0 feasibility scratch tables: left to expire, not checked."""

OPENFDA_DOWNLOAD_INDEX = "https://api.fda.gov/download.json"

# Snapshot source name (in results/ingest_summary.json) -> openFDA download index endpoint.
OPENFDA_ENDPOINTS = {
    "openfda_enforcement": "enforcement",
    "openfda_ndc": "ndc",
    "openfda_faers_bulk": "event",
}

INGEST_SUMMARY = REPO_ROOT / "results" / "ingest_summary.json"

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def checked_datasets(dataset_ids: list[str]) -> list[str]:
    """Datasets whose table expiries the job checks (Switchback datasets, minus scratch)."""
    return sorted(
        d
        for d in dataset_ids
        if d.startswith(CHECKED_DATASET_PREFIXES) and d not in SKIPPED_DATASETS
    )


def table_expiries(client: Any) -> list[dict[str, Any]]:
    """Expiry of every table (not view) in the checked datasets; metadata reads only."""
    rows = []
    for dataset in checked_datasets([d.dataset_id for d in client.list_datasets()]):
        for item in client.list_tables(dataset):
            if item.table_type != "TABLE":
                continue
            expires = client.get_table(item.reference).expires
            rows.append(
                {
                    "table": f"{dataset}.{item.table_id}",
                    "expires_utc": expires.isoformat() if expires else None,
                }
            )
    return sorted(rows, key=lambda r: r["expires_utc"] or "9999")


def expiring(
    rows: list[dict[str, Any]], now: dt.datetime, warn_days: int = WARN_DAYS
) -> list[dict[str, Any]]:
    """Tables that expire within ``warn_days`` of ``now``, with days left."""
    flagged = []
    for row in rows:
        if row["expires_utc"] is None:
            continue
        when = dt.datetime.fromisoformat(row["expires_utc"])
        if when <= now + dt.timedelta(days=warn_days):
            days_left = round((when - now).total_seconds() / 86400, 1)
            flagged.append({**row, "days_left": days_left})
    return flagged


def snapshot_export_dates(summary: dict[str, Any]) -> dict[str, str | None]:
    """The openFDA export date each snapshot source was built from (parsed from source_version)."""
    dates: dict[str, str | None] = {}
    for source in OPENFDA_ENDPOINTS:
        version = summary.get("sources", {}).get(source, {}).get("source_version", "")
        match = _DATE.search(version)
        dates[source] = match.group(0) if match else None
    return dates


def freshness(snapshot: dict[str, str | None], index: dict[str, Any]) -> list[dict[str, Any]]:
    """Per source: snapshot export date, upstream export date, and whether upstream is newer."""
    drug = index.get("results", {}).get("drug", {})
    rows = []
    for source, endpoint in OPENFDA_ENDPOINTS.items():
        upstream = drug.get(endpoint, {}).get("export_date")
        ours = snapshot.get(source)
        rows.append(
            {
                "source": source,
                "snapshot_export_date": ours,
                "upstream_export_date": upstream,
                "upstream_newer": bool(ours and upstream and upstream > ours),
            }
        )
    return rows


def fetch_download_index(url: str = OPENFDA_DOWNLOAD_INDEX) -> dict[str, Any]:
    """openFDA's public download index (one HTTPS request, no API key)."""
    if not url.startswith("https://"):
        raise ValueError(f"refusing non-HTTPS URL: {url}")
    headers = {"User-Agent": "switchback-refresh-check"}
    request = urllib.request.Request(url, headers=headers)  # noqa: S310 (HTTPS checked)
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 (HTTPS checked)
        index: dict[str, Any] = json.load(response)
    return index


def load_summary(path: Path = INGEST_SUMMARY) -> dict[str, Any]:
    """The committed ingest summary of the snapshot this repo was built from."""
    summary: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return summary


def markdown_report(report: dict[str, Any]) -> str:
    """Short Markdown summary for the GitHub Actions job page."""
    lines = ["## Switchback refresh check", ""]
    lines.append(
        f"Tables checked: {report['tables_checked']}; soonest expiry {report['soonest_expiry_utc']}"
    )
    flagged = report["expiring_within_warn_days"]
    if flagged:
        lines.append(
            f"**{len(flagged)} tables expire within {report['warn_days']} days.** "
            "Run the rebuild in docs/runbook.md."
        )
    lines += [
        "",
        "| Source | Snapshot export | Upstream export | Newer upstream |",
        "|---|---|---|---|",
    ]
    for row in report["freshness"]:
        newer = "yes" if row["upstream_newer"] else "no"
        cells = [row["source"], row["snapshot_export_date"], row["upstream_export_date"], newer]
        lines.append("| " + " | ".join(str(c) for c in cells) + " |")
    if any(row["upstream_newer"] for row in report["freshness"]):
        lines += [
            "",
            "Newer public data exists. Rebuild locally (docs/runbook.md); CI does not load it.",
        ]
    return "\n".join(lines) + "\n"
