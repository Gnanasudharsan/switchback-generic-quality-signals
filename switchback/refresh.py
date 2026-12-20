"""Scheduled refresh check (Phase 9, ADR 0008): keep sandbox tables alive, report freshness.

A full rebuild cannot run in GitHub Actions: two sources are manual downloads (import alerts,
inspections) and firm resolution reads the staged files of every source from local disk. So the
weekly job does the two things that can run unattended:

1. **Keep-alive.** Extend the expiry of every BigQuery table in the Switchback datasets to
   ``now + 59 days`` with ``ALTER TABLE ... SET OPTIONS``. The sandbox refuses 60 days or more
   (measured, see the ADR). The data is not read, copied or changed; only the expiry moves.
2. **Freshness.** Compare openFDA's published export dates with the dates of the snapshot this
   repo was built from (``results/ingest_summary.json``). A newer upstream export is reported,
   not loaded: loading it is the local rebuild in ``docs/runbook.md``.

The job's service account has a custom role without ``bigquery.tables.getData``, so it cannot
read table contents even by mistake.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import urllib.request
from pathlib import Path
from typing import Any

from switchback.provenance import REPO_ROOT

KEEP_ALIVE_DAYS = 59
"""The sandbox rejects an expiry of 60 days or more from now."""

KEEP_ALIVE_DATASET_PREFIXES = ("raw_", "sb_")
SKIPPED_DATASETS = frozenset({"sb_spike"})
"""Phase 0 feasibility scratch tables: left to expire."""

OPENFDA_DOWNLOAD_INDEX = "https://api.fda.gov/download.json"

# Snapshot source name (in results/ingest_summary.json) -> openFDA download index endpoint.
OPENFDA_ENDPOINTS = {
    "openfda_enforcement": "enforcement",
    "openfda_ndc": "ndc",
    "openfda_faers_bulk": "event",
}

INGEST_SUMMARY = REPO_ROOT / "results" / "ingest_summary.json"

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def keep_alive_datasets(dataset_ids: list[str]) -> list[str]:
    """Datasets whose tables the job keeps alive (Switchback datasets, minus scratch)."""
    return sorted(
        d
        for d in dataset_ids
        if d.startswith(KEEP_ALIVE_DATASET_PREFIXES) and d not in SKIPPED_DATASETS
    )


def expiry_target(now: dt.datetime, days: int = KEEP_ALIVE_DAYS) -> dt.datetime:
    """The new expiry: ``days`` after ``now``, truncated to whole seconds."""
    return (now + dt.timedelta(days=days)).replace(microsecond=0)


def alter_statement(project: str, dataset: str, table: str, expires: dt.datetime) -> str:
    """One ``ALTER TABLE`` statement that sets the table's expiry (DDL, allowed in the sandbox)."""
    for part in (project, dataset, table):
        if not re.fullmatch(r"[A-Za-z0-9_\-]+", part):
            raise ValueError(f"invalid BigQuery identifier: {part!r}")
    stamp = expires.astimezone(dt.UTC).strftime("%Y-%m-%d %H:%M:%S")
    return (
        f"ALTER TABLE `{project}.{dataset}.{table}` "
        f"SET OPTIONS (expiration_timestamp = TIMESTAMP '{stamp} UTC');"
    )


def keep_alive(client: Any, now: dt.datetime, dry_run: bool = False) -> dict[str, Any]:
    """Extend the expiry of every table in the kept datasets; one script job per dataset."""
    target = expiry_target(now)
    datasets = keep_alive_datasets([d.dataset_id for d in client.list_datasets()])
    per_dataset: dict[str, list[str]] = {}
    for dataset in datasets:
        tables = [t.table_id for t in client.list_tables(dataset) if t.table_type == "TABLE"]
        per_dataset[dataset] = tables
        if not tables or dry_run:
            continue
        script = "\n".join(alter_statement(client.project, dataset, t, target) for t in tables)
        client.query(script).result()
    return {
        "expiry_set_to_utc": target.isoformat(),
        "days": KEEP_ALIVE_DAYS,
        "dry_run": dry_run,
        "tables_per_dataset": {d: len(t) for d, t in per_dataset.items()},
        "tables_total": sum(len(t) for t in per_dataset.values()),
        "tables": [f"{d}.{t}" for d, tables in per_dataset.items() for t in tables],
    }


def soonest_expiry(client: Any, tables: list[str]) -> str | None:
    """The earliest expiry among ``tables`` ("dataset.table"), read back from table metadata."""
    expiries = [client.get_table(t).expires for t in tables]
    known = [e for e in expiries if e is not None]
    return min(known).isoformat() if known else None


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
    alive = report["keep_alive"]
    lines.append(
        f"Kept alive: {alive['tables_total']} tables, expiry set to {alive['expiry_set_to_utc']}"
        + (" (dry run)" if alive["dry_run"] else "")
    )
    lines.append(f"Soonest expiry after the run: {report['soonest_expiry_utc']}")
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
