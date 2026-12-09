"""Validate parsed rows with Pydantic, log rejects, and stage valid rows as Parquet.

Every source parses its raw files into plain dicts, then calls :func:`validate_and_stage`.
Rows that fail validation are never silently dropped: each goes to
``data/rejected/<table>.jsonl`` with the validation errors, and the counts go to the manifest.
The Parquet schema is derived from the Pydantic model, so the BigQuery column types follow the
record definitions in ``switchback/ingest/records.py``.
"""

from __future__ import annotations

import datetime as dt
import json
import types
import typing
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
from pydantic import BaseModel, ValidationError

from switchback.ingest.paths import REJECTED_DIR, staged_dir

_SCALARS: dict[type, pa.DataType] = {
    str: pa.string(),
    int: pa.int64(),
    float: pa.float64(),
    bool: pa.bool_(),
    dt.date: pa.date32(),
    dt.datetime: pa.timestamp("s", tz="UTC"),
}


def _arrow_type(annotation: Any) -> pa.DataType:
    """Map a field annotation (``X``, ``X | None``, ``list[X]``) to an Arrow type."""
    origin = typing.get_origin(annotation)
    if origin in (typing.Union, types.UnionType):
        inner = [a for a in typing.get_args(annotation) if a is not type(None)]
        if len(inner) != 1:
            raise TypeError(f"unsupported union {annotation}")
        return _arrow_type(inner[0])
    if origin is list:
        (item,) = typing.get_args(annotation)
        return pa.list_(_arrow_type(item))
    if annotation in _SCALARS:
        return _SCALARS[annotation]
    raise TypeError(f"unsupported annotation {annotation}")


def arrow_schema(model: type[BaseModel]) -> pa.Schema:
    """Arrow schema with one column per model field, in declaration order."""
    return pa.schema(
        [pa.field(name, _arrow_type(f.annotation)) for name, f in model.model_fields.items()]
    )


class StageResult(BaseModel):
    """Outcome of validating one table."""

    table: str
    rows_valid: int
    rows_rejected: int
    staged_path: Path
    rejected_path: Path | None


def validate_and_stage(
    source: str,
    table: str,
    model: type[BaseModel],
    rows: Iterable[dict[str, Any]],
    rejected_dir: Path = REJECTED_DIR,
    out_dir: Path | None = None,
    chunk_rows: int = 200_000,
) -> StageResult:
    """Validate ``rows`` against ``model``; write valid rows to Parquet and rejects to JSONL.

    ``rows`` is consumed lazily and written in row groups of ``chunk_rows``, so memory stays
    bounded even for tens of millions of rows (SDUD).
    """
    rejected_dir.mkdir(parents=True, exist_ok=True)
    rejected_path = rejected_dir / f"{table}.jsonl"
    schema = arrow_schema(model)
    target_dir = out_dir or staged_dir(source)
    target_dir.mkdir(parents=True, exist_ok=True)
    staged_path = target_dir / f"{table}.parquet"
    n_valid = n_rejected = 0
    buffer: list[dict[str, Any]] = []

    def flush(writer: pq.ParquetWriter) -> None:
        columns = {name: [row[name] for row in buffer] for name in schema.names}
        writer.write_table(pa.Table.from_pydict(columns, schema=schema))
        buffer.clear()

    with (
        rejected_path.open("w", encoding="utf-8") as rejects,
        pq.ParquetWriter(staged_path, schema) as writer,
    ):
        for index, row in enumerate(rows):
            try:
                buffer.append(model.model_validate(row).model_dump())
                n_valid += 1
            except ValidationError as exc:
                n_rejected += 1
                entry = {
                    "row_index": index,
                    "errors": exc.errors(include_url=False, include_input=False),
                    "row": row,
                }
                rejects.write(json.dumps(entry, default=str) + "\n")
            if len(buffer) >= chunk_rows:
                flush(writer)
        if buffer or n_valid == 0:
            flush(writer)
    if n_rejected == 0:
        rejected_path.unlink()
    return StageResult(
        table=table,
        rows_valid=n_valid,
        rows_rejected=n_rejected,
        staged_path=staged_path,
        rejected_path=rejected_path if n_rejected else None,
    )
