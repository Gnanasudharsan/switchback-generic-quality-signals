"""Batch-load staged Parquet files into BigQuery ``raw_*`` datasets.

Sandbox rules (ADR 0001): batch load jobs only, ``WRITE_TRUNCATE`` so every load replaces the
table, no streaming and no DML. Tables expire after 60 days in the sandbox, so ``make ingest``
must always be able to rebuild every table from local files.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from google.cloud import bigquery

from switchback.config import Settings

_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,1023}")
SANDBOX_STORAGE_LIMIT_BYTES = 10 * 1024**3  # 10 GiB free storage
SANDBOX_QUERY_LIMIT_BYTES = 1024**4  # 1 TiB of queries per month
SANDBOX_TABLE_LIFETIME = dt.timedelta(days=60)


@dataclass(frozen=True)
class TableLayout:
    """Partitioning and clustering for a large table.

    Only **integer-range** partitioning is used. The sandbox expires each time partition 60
    days after its partition date, so a table partitioned by a historical DATE loses its old
    rows at load time (tested on a scratch dataset, D-010). Integer ranges, such as a year,
    are not subject to partition expiration.
    """

    range_field: str | None = None
    range_start: int = 2000
    range_end: int = 2031
    range_interval: int = 1
    clustering: tuple[str, ...] = ()


def _check_identifier(value: str) -> str:
    if not _IDENTIFIER.fullmatch(value):
        raise ValueError(f"invalid BigQuery identifier: {value!r}")
    return value


def client_for(settings: Settings) -> bigquery.Client:
    """BigQuery client for the configured sandbox project (Application Default Credentials)."""
    if settings.gcp_project_id is None:
        raise RuntimeError("GCP_PROJECT_ID is not set in the keys file")
    return bigquery.Client(project=settings.gcp_project_id, location=settings.bq_location)


def ensure_dataset(client: bigquery.Client, dataset: str, description: str = "") -> None:
    """Create the dataset if it does not exist (idempotent)."""
    ref = bigquery.Dataset(f"{client.project}.{_check_identifier(dataset)}")
    ref.location = client.location
    ref.description = description
    client.create_dataset(ref, exists_ok=True)


def _layout_matches(table: Any, layout: TableLayout | None) -> bool:
    wanted_range = layout.range_field if layout else None
    current_range = table.range_partitioning.field if table.range_partitioning else None
    wanted_cluster = list(layout.clustering) if layout and layout.clustering else None
    return bool(
        current_range == wanted_range
        and (table.clustering_fields or None) == wanted_cluster
        and table.time_partitioning is None
    )


def load_parquet(
    client: bigquery.Client,
    path: Path,
    dataset: str,
    table: str,
    description: str = "",
    layout: TableLayout | None = None,
) -> dict[str, Any]:
    """Replace ``dataset.table`` with one Parquet file via a load job, then reset its expiry.

    If the existing table has a different partitioning or clustering, it is dropped first
    (BigQuery cannot change a table's partitioning in place). Only Switchback's own ``raw_*``
    tables are ever replaced this way, and they are rebuilt from local files.
    """
    table_id = f"{client.project}.{_check_identifier(dataset)}.{_check_identifier(table)}"
    config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.PARQUET,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
    )
    options = bigquery.ParquetOptions()  # type: ignore[no-untyped-call]
    options.enable_list_inference = True
    config.parquet_options = options
    if layout and layout.range_field:
        config.range_partitioning = bigquery.RangePartitioning(
            field=layout.range_field,
            range_=bigquery.PartitionRange(
                start=layout.range_start, end=layout.range_end, interval=layout.range_interval
            ),
        )
    if layout and layout.clustering:
        config.clustering_fields = list(layout.clustering)
    existing = client.get_table(table_id) if _table_exists(client, table_id) else None
    if existing is not None and not _layout_matches(existing, layout):
        client.delete_table(table_id)
    with path.open("rb") as handle:
        job = client.load_table_from_file(handle, table_id, job_config=config)
    job.result()
    loaded = client.get_table(table_id)
    # A truncating load keeps the old expiry; push it back to the sandbox maximum so a
    # rebuild really buys another 60 days.
    loaded.expires = dt.datetime.now(dt.UTC) + SANDBOX_TABLE_LIFETIME - dt.timedelta(minutes=5)
    fields = ["expires"]
    if description:
        loaded.description = description
        fields.append("description")
    client.update_table(loaded, fields)
    return {"table_id": table_id, "rows": loaded.num_rows, "bytes": loaded.num_bytes}


def _table_exists(client: bigquery.Client, table_id: str) -> bool:
    from google.api_core.exceptions import NotFound

    try:
        client.get_table(table_id)
    except NotFound:
        return False
    return True


def table_expiries(client: bigquery.Client, prefix: str = "raw_") -> list[dict[str, Any]]:
    """Expiry time of every table in datasets starting with ``prefix`` (metadata only)."""
    rows = []
    for dataset in client.list_datasets():
        if not dataset.dataset_id.startswith(prefix):
            continue
        for item in client.list_tables(dataset.dataset_id):
            table = client.get_table(item.reference)
            rows.append(
                {
                    "table": f"{dataset.dataset_id}.{item.table_id}",
                    "expires_utc": table.expires.isoformat() if table.expires else None,
                    "bytes": int(table.num_bytes or 0),
                }
            )
    return sorted(rows, key=lambda r: r["expires_utc"] or "")


def expiry_warnings(
    expiries: list[dict[str, Any]], now: dt.datetime, warn_days: int = 14
) -> list[dict[str, Any]]:
    """Tables that expire within ``warn_days`` of ``now`` (or have no expiry recorded)."""
    limit = now + dt.timedelta(days=warn_days)
    flagged = []
    for row in expiries:
        expires = row["expires_utc"]
        if expires is None:
            continue
        when = dt.datetime.fromisoformat(expires)
        if when <= limit:
            flagged.append({**row, "days_left": round((when - now).total_seconds() / 86400, 1)})
    return flagged


def month_query_bytes(client: bigquery.Client) -> dict[str, Any]:
    """Bytes billed by queries this calendar month (JOBS view; this query bills ~10 MB)."""
    location = client.location.lower()
    if not re.fullmatch(r"[a-z0-9-]+", location):
        raise ValueError(f"unexpected BigQuery location {client.location!r}")
    # Only the validated location is interpolated.
    sql = (
        "SELECT COUNT(*) AS jobs, IFNULL(SUM(total_bytes_billed), 0) AS billed "  # noqa: S608
        f"FROM `region-{location}`.INFORMATION_SCHEMA.JOBS_BY_PROJECT "
        "WHERE creation_time >= TIMESTAMP_TRUNC(CURRENT_TIMESTAMP(), MONTH) "
        "AND job_type = 'QUERY'"
    )
    row = next(iter(client.query(sql).result()))
    billed = int(row["billed"])
    return {
        "jobs": int(row["jobs"]),
        "bytes_billed": billed,
        "monthly_free_bytes": SANDBOX_QUERY_LIMIT_BYTES,
        "share_of_allowance": billed / SANDBOX_QUERY_LIMIT_BYTES,
    }


def storage_report(client: bigquery.Client, prefix: str = "raw_") -> dict[str, Any]:
    """Logical bytes per table across datasets starting with ``prefix`` (metadata calls only)."""
    tables: dict[str, int] = {}
    for dataset in client.list_datasets():
        if not dataset.dataset_id.startswith(prefix):
            continue
        for item in client.list_tables(dataset.dataset_id):
            table = client.get_table(item.reference)
            tables[f"{dataset.dataset_id}.{item.table_id}"] = int(table.num_bytes or 0)
    total = sum(tables.values())
    datasets: dict[str, int] = {}
    for name, size in tables.items():
        datasets[name.split(".")[0]] = datasets.get(name.split(".")[0], 0) + size
    largest = sorted(tables.items(), key=lambda item: -item[1])[:10]
    return {
        "datasets": dict(sorted(datasets.items())),
        "largest_tables": dict(largest),
        "tables": dict(sorted(tables.items())),
        "total_bytes": total,
        "sandbox_limit_bytes": SANDBOX_STORAGE_LIMIT_BYTES,
        "share_of_limit": total / SANDBOX_STORAGE_LIMIT_BYTES,
    }
