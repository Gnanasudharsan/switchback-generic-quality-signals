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
) -> StageResult:
    """Validate ``rows`` against ``model``; write valid rows to Parquet and rejects to JSONL."""
    valid: list[dict[str, Any]] = []
    rejected_dir.mkdir(parents=True, exist_ok=True)
    rejected_path = rejected_dir / f"{table}.jsonl"
    n_rejected = 0
    with rejected_path.open("w", encoding="utf-8") as rejects:
        for index, row in enumerate(rows):
            try:
                valid.append(model.model_validate(row).model_dump())
            except ValidationError as exc:
                n_rejected += 1
                entry = {
                    "row_index": index,
                    "errors": exc.errors(include_url=False, include_input=False),
                    "row": row,
                }
                rejects.write(json.dumps(entry, default=str) + "\n")
    if n_rejected == 0:
        rejected_path.unlink()
    schema = arrow_schema(model)
    target_dir = out_dir or staged_dir(source)
    target_dir.mkdir(parents=True, exist_ok=True)
    staged_path = target_dir / f"{table}.parquet"
    columns = {name: [row[name] for row in valid] for name in schema.names}
    pq.write_table(pa.Table.from_pydict(columns, schema=schema), staged_path)
    return StageResult(
        table=table,
        rows_valid=len(valid),
        rows_rejected=n_rejected,
        staged_path=staged_path,
        rejected_path=rejected_path if n_rejected else None,
    )
