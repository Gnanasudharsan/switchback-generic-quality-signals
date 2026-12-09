"""Batch-load staged Parquet files into BigQuery ``raw_*`` datasets.

Sandbox rules (ADR 0001): batch load jobs only, ``WRITE_TRUNCATE`` so every load replaces the
table, no streaming and no DML. Tables expire after 60 days in the sandbox, so ``make ingest``
must always be able to rebuild every table from local files.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from google.cloud import bigquery

from switchback.config import Settings

_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,1023}")
SANDBOX_STORAGE_LIMIT_BYTES = 10 * 1024**3  # 10 GiB free storage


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


def load_parquet(
    client: bigquery.Client, path: Path, dataset: str, table: str, description: str = ""
) -> dict[str, Any]:
    """Replace ``dataset.table`` with the contents of one Parquet file via a load job."""
    table_id = f"{client.project}.{_check_identifier(dataset)}.{_check_identifier(table)}"
    config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.PARQUET,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
    )
    options = bigquery.ParquetOptions()  # type: ignore[no-untyped-call]
    options.enable_list_inference = True
    config.parquet_options = options
    with path.open("rb") as handle:
        job = client.load_table_from_file(handle, table_id, job_config=config)
    job.result()
    loaded = client.get_table(table_id)
    if description:
        loaded.description = description
        client.update_table(loaded, ["description"])
    return {"table_id": table_id, "rows": loaded.num_rows, "bytes": loaded.num_bytes}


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
    return {
        "tables": dict(sorted(tables.items())),
        "total_bytes": total,
        "sandbox_limit_bytes": SANDBOX_STORAGE_LIMIT_BYTES,
        "share_of_limit": total / SANDBOX_STORAGE_LIMIT_BYTES,
    }
