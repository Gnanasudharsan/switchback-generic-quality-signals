"""Backtest steps that run in BigQuery: unit upload, S1 (ARIMA_PLUS) and MGPS cells.

Scratch tables and models live in the ``sb_backtest`` dataset and are created with batch load
jobs or ``CREATE OR REPLACE`` (sandbox rules, ADR 0001). S1 fits one multi-series ARIMA_PLUS
model per model key (``Spec.s1_model_key``): each assessable unit is one series, trained on its
baseline weeks only; ``ML.DETECT_ANOMALIES`` then scores the detection weeks as new data at each
threshold the analyses need (protocol Section 6; the prediction interval depends on the
threshold, so each threshold is its own detection query).
"""

from __future__ import annotations

import datetime as dt
import hashlib
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from switchback.backtest.analysis import Inputs, faers_assessable, s1_detect_key, total_series
from switchback.backtest.design import Spec
from switchback.backtest.units import BacktestUnit, as_date
from switchback.backtest.warehouse import (
    SCRATCH_DATASET,
    STAGE_DIR,
    Row,
    cached_query,
    is_cached,
)
from switchback.signals import arima, mgps

Log = Callable[[str], None]


def short_hash(value: object) -> str:
    return hashlib.sha256(repr(value).encode()).hexdigest()[:10]


def upload(
    client: Any, rows: list[Row], schema: pa.Schema, table: str, stage_dir: Path = STAGE_DIR
) -> str:
    """Batch-load rows into ``sb_backtest.<table>`` (WRITE_TRUNCATE); returns the table id."""
    from switchback.ingest import bq

    path = stage_dir / "uploads" / f"{table}.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), path)
    bq.ensure_dataset(client, SCRATCH_DATASET, "Switchback backtest scratch tables (Phase 5)")
    bq.load_parquet(
        client,
        path,
        SCRATCH_DATASET,
        table,
        description="Backtest scratch table; rebuilt by make backtest",
    )
    return f"{client.project}.{SCRATCH_DATASET}.{table}"


UNITS_SCHEMA = pa.schema(
    [
        ("unit_id", pa.string()),
        ("firm_key", pa.string()),
        ("ingredient_rxcui", pa.string()),
        ("t0", pa.date32()),
    ]
)
SERIES_SCHEMA = pa.schema(
    [
        ("series_key", pa.string()),
        ("week", pa.int64()),
        ("week_start", pa.date32()),
        ("reports", pa.int64()),
    ]
)
BLOCKS_SCHEMA = pa.schema(
    [("t0", pa.date32()), ("block_start", pa.int64()), ("block_end", pa.int64())]
)


def same_upload(
    rows: list[Row], schema: pa.Schema, table: str, stage_dir: Path = STAGE_DIR
) -> bool:
    """True if the last upload of ``table`` from this stage dir had exactly these rows."""
    path = stage_dir / "uploads" / f"{table}.parquet"
    if not path.exists():
        return False
    previous = pq.read_table(path).to_pylist()
    return bool(previous == pa.Table.from_pylist(rows, schema=schema).to_pylist())


def upload_units(client: Any, units: list[BacktestUnit], name: str) -> str:
    rows = [
        {
            "unit_id": u.unit_id,
            "firm_key": u.firm_key,
            "ingredient_rxcui": u.ingredient_rxcui,
            "t0": u.t0,
        }
        for u in units
    ]
    return upload(client, rows, UNITS_SCHEMA, f"units_{name}")


def series_rows(units: list[BacktestUnit], spec: Spec, data: Inputs, keys: set[str]) -> list[Row]:
    """Weekly rows (zeros filled) from the baseline start to week -1 for the given units."""
    rows: list[Row] = []
    start = spec.windows.baseline[0]
    for unit in units:
        if unit.unit_id not in keys:
            continue
        series = total_series(unit, spec, data)
        for week in range(start, 0):
            rows.append(
                {
                    "series_key": unit.unit_id,
                    "week": week,
                    "week_start": unit.t0 + dt.timedelta(days=7 * week),
                    "reports": series.get(week, 0),
                }
            )
    return rows


def run_s1(
    client: Any,
    units: list[BacktestUnit],
    specs: list[Spec],
    data: Inputs,
    run_query: Callable[[str], list[Row]],
    log: Log,
    stage_dir: Path = STAGE_DIR,
) -> None:
    """Fill ``data.s1`` and ``data.s1_assessable`` for every detection key of ``specs``.

    All specs must share one unit build. Models are grouped by ``s1_model_key``.
    """
    by_model: dict[tuple[object, ...], list[Spec]] = defaultdict(list)
    for spec in specs:
        by_model[spec.s1_model_key].append(spec)
    for model_key, group in by_model.items():
        tag = short_hash(model_key)
        assessable_by_detect: dict[tuple[object, ...], set[str]] = {}
        for spec in group:
            assessable_by_detect[s1_detect_key(spec)] = {
                u.unit_id for u in units if faers_assessable(u, spec, data)
            }
        union = set().union(*assessable_by_detect.values())
        detect_needed = {s1_detect_key(s): s for s in group}
        if all(k in data.s1 for k in detect_needed):
            continue
        rows = series_rows(units, group[0], data, union)
        series_name = f"s1_series_{tag}"
        series_table = f"{client.project}.{SCRATCH_DATASET}.{series_name}"
        model = f"{client.project}.{SCRATCH_DATASET}.s1_model_{tag}"
        detect_sqls = {
            key: arima.detect_sql(model, series_table, spec.s1_threshold, spec.windows.detection)
            for key, spec in detect_needed.items()
        }
        reusable = same_upload(rows, SERIES_SCHEMA, series_name, stage_dir) and all(
            is_cached(f"s1_detect_{short_hash(key)}", sql, stage_dir)
            for key, sql in detect_sqls.items()
        )
        if reusable:
            # D-024: identical series and identical detection SQL, so the cached detections are
            # those of this model; the model is not trained again.
            log(f"  S1 model {tag}: {len(union)} series, detections reused from the cache")
        else:
            log(f"  S1 model {tag}: {len(union)} series, {len(detect_needed)} detection runs")
            series_table = upload(client, rows, SERIES_SCHEMA, series_name, stage_dir)
            run_query(
                arima.model_sql(
                    model,
                    series_table,
                    sa10=not group[0].s1_clean,
                    baseline=group[0].windows.baseline,
                )
            )
        for detect_key, sql in detect_sqls.items():
            detections = cached_query(
                f"s1_detect_{short_hash(detect_key)}", sql, run_query, stage_dir
            )
            t0_of = {u.unit_id: u.t0 for u in units}
            anomalous: dict[str, list[int]] = defaultdict(list)
            for row in detections:
                key = row["series_key"]
                if key in assessable_by_detect[detect_key]:
                    week = (as_date(row["week_start"]) - t0_of[key]).days // 7
                    anomalous[key].append(week)
            data.s1[detect_key] = dict(anomalous)
            data.s1_assessable[detect_key] = assessable_by_detect[detect_key]


def run_mgps(
    client: Any,
    units: list[BacktestUnit],
    spec: Spec,
    data: Inputs,
    run_query: Callable[[str], list[Row]],
    project: str,
    log: Log,
) -> dict[str, Any]:
    """EB05 for every unit and S2 block (firm-level attribution, all reports), with one
    two-gamma prior fitted per distinct calendar block over all cells with N >= 1 (truncated
    likelihood at N* = 1, as validated against openEBGM in D-020)."""
    from switchback.backtest.warehouse import mgps_cells_sql

    blocks = sorted({(u.t0, s, e) for u in units for s, e in spec.windows.blocks()})
    table = upload(
        client,
        [{"t0": t, "block_start": s, "block_end": e} for t, s, e in blocks],
        BLOCKS_SCHEMA,
        f"mgps_blocks_{short_hash(blocks)}",
    )
    rows = cached_query(
        f"mgps_cells_{short_hash(blocks)}", mgps_cells_sql(project, table), run_query
    )
    cells: dict[tuple[str, int], list[Row]] = defaultdict(list)
    for row in rows:
        cells[(str(row["t0"]), int(row["block_start"]))].append(row)
    wanted: dict[tuple[str, int], list[BacktestUnit]] = defaultdict(list)
    for unit in units:
        for start, _ in spec.windows.blocks():
            wanted[(unit.t0.isoformat(), start)].append(unit)
    fits = failed = 0
    for done, (key, block_units) in enumerate(sorted(wanted.items(), key=lambda kv: kv[0])):
        if done % 200 == 0:
            log(f"  MGPS block {done}/{len(wanted)}")
        block_cells = cells.get(key, [])
        lookup = {(c["firm_key"], c["ingredient_rxcui"]): c for c in block_cells}
        if len(block_cells) < 5:
            failed += 1
            continue
        try:
            theta = mgps.fit(
                [float(c["n"]) for c in block_cells], [float(c["e"]) for c in block_cells], n_star=1
            )
        except ValueError:
            failed += 1
            continue
        fits += 1
        for unit in block_units:
            cell = lookup.get((unit.firm_key, unit.ingredient_rxcui))
            if cell is None or not cell["e"]:
                continue
            n, e = int(cell["n"]), float(cell["e"])
            data.mgps_eb05[(unit.unit_id, key[1])] = (mgps.eb_quantile(theta, n, e), n)
    return {
        "blocks": len(wanted),
        "prior_fits": fits,
        "blocks_without_fit": failed,
        "cells": len(rows),
    }
