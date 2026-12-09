"""Shared plumbing for source ingestors: run context, parsing helpers, and the finish step."""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from switchback.config import Settings
from switchback.ingest import bq
from switchback.ingest.http import PoliteClient
from switchback.ingest.manifest import (
    FileRecord,
    SourceRecord,
    TableRecord,
    now_utc,
    relative_to_data,
    save_source,
)
from switchback.ingest.validate import StageResult


@dataclass
class IngestContext:
    """Everything an ingestor needs. ``load=False`` stages files without touching BigQuery."""

    settings: Settings
    http: PoliteClient
    load: bool = True
    log: Callable[[str], None] = print
    _bq_client: Any = field(default=None, repr=False)

    def bigquery(self) -> Any:
        """Lazily created BigQuery client (only when loading)."""
        if self._bq_client is None:
            self._bq_client = bq.client_for(self.settings)
        return self._bq_client

    def openfda_key(self) -> str | None:
        """The openFDA key value, for request parameters only. Never log it."""
        key = self.settings.openfda_api_key
        return key.get_secret_value() if key else None


def parse_yyyymmdd(value: Any) -> dt.date | None:
    """Parse openFDA ``YYYYMMDD`` dates; empty or malformed values become ``None``."""
    if value is None:
        return None
    text = str(value).strip()
    if not re.fullmatch(r"\d{8}", text):
        return None
    try:
        return dt.date(int(text[:4]), int(text[4:6]), int(text[6:]))
    except ValueError:
        return None


def parse_us_date(value: Any) -> dt.date | None:
    """Parse ``MM/DD/YYYY`` dates (fda.gov listings); otherwise ``None``."""
    if value is None:
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    match = re.fullmatch(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*", str(value))
    if not match:
        return None
    month, day, year = (int(g) for g in match.groups())
    try:
        return dt.date(year, month, day)
    except ValueError:
        return None


def clean_text(value: Any) -> str | None:
    """Strip whitespace; empty strings become ``None``."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def as_list(value: Any) -> list[str]:
    """Coerce an optional scalar or list into a list of non-empty strings."""
    if value is None:
        return []
    items = value if isinstance(value, list) else [value]
    return [str(item).strip() for item in items if str(item).strip()]


def finish(
    ctx: IngestContext,
    source: str,
    dataset: str,
    files: list[FileRecord],
    stages: list[StageResult],
    source_version: str | None = None,
    access: str = "automated",
    notes: list[str] | None = None,
    descriptions: dict[str, str] | None = None,
    layouts: dict[str, bq.TableLayout] | None = None,
) -> SourceRecord:
    """Load staged tables (if ``ctx.load``) and write the source's manifest entry."""
    tables: list[TableRecord] = []
    if ctx.load and stages:
        bq.ensure_dataset(ctx.bigquery(), dataset, f"Switchback raw layer: {dataset}")
    for stage in stages:
        table_id = None
        if ctx.load:
            result = bq.load_parquet(
                ctx.bigquery(),
                stage.staged_path,
                dataset,
                stage.table,
                (descriptions or {}).get(stage.table, ""),
                (layouts or {}).get(stage.table),
            )
            table_id = result["table_id"]
            ctx.log(f"  loaded {table_id}: {result['rows']} rows, {result['bytes']} bytes")
        tables.append(
            TableRecord(
                name=stage.table,
                rows_valid=stage.rows_valid,
                rows_rejected=stage.rows_rejected,
                staged_path=relative_to_data(stage.staged_path),
                bigquery_table=table_id,
            )
        )
        ctx.log(f"  {stage.table}: {stage.rows_valid} valid, {stage.rows_rejected} rejected")
    record = SourceRecord(
        source=source,
        retrieved_at_utc=now_utc(),
        source_version=source_version,
        access=access,
        files=files,
        tables=tables,
        notes=notes or [],
        complete=True,
    )
    save_source(record)
    return record
