"""Validate every backtest query before the analysis-v1 tag, without reading outcome data.

1. BigQuery *dry runs* (``dry_run=True``) of the static, FAERS-weekly, ingredient-weekly and MGPS
   queries: BigQuery parses the SQL and checks it against the real schemas, reads no rows, and
   reports the bytes the real query would scan (sandbox budget, 1 TiB/month). The unit and block
   tables they reference are one-row synthetic tables (an invented unit, firm and ingredient).
2. S1 end to end on one synthetic series (an invented weekly count with a planted spike):
   ``CREATE OR REPLACE MODEL`` and ``ML.DETECT_ANOMALIES`` exactly as the backtest builds them.

Writes ``results/backtest_dry_run.json``. Run: ``uv run python infra/audit/backtest_dry_run.py``
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from google.cloud import bigquery

from switchback.backtest import bq_steps, warehouse
from switchback.backtest.run import FIRM_SERIES_PAIRS_SQL
from switchback.backtest.units import as_date
from switchback.config import load_settings
from switchback.ingest import bq
from switchback.provenance import REPO_ROOT, current_provenance, write_results
from switchback.signals import arima

T0 = dt.date(2019, 6, 3)


def main() -> None:
    settings = load_settings()
    client = bq.client_for(settings)
    project = str(client.project)
    units_table = bq_steps.upload(
        client,
        [{"unit_id": "synthetic", "firm_key": "SYNTHETIC", "ingredient_rxcui": "0", "t0": T0}],
        bq_steps.UNITS_SCHEMA,
        "units_dry_run",
    )
    blocks_table = bq_steps.upload(
        client,
        [{"t0": T0, "block_start": -52, "block_end": -40}],
        bq_steps.BLOCKS_SCHEMA,
        "blocks_dry_run",
    )
    queries = {
        "events_recovered": warehouse.EVENTS_SQL.format(project=project, table="fct_recall_events"),
        "events_current": warehouse.EVENTS_SQL.format(
            project=project, table="fct_recall_events_sensitivity"
        ),
        "exclusions": warehouse.EXCLUSIONS_SQL.format(project=project),
        "s5_actions": warehouse.S5_ACTIONS_SQL.format(project=project),
        "sdud": warehouse.SDUD_SQL.format(project=project),
        "too_long": warehouse.TOO_LONG_SQL.format(project=project),
        "bulk_pairs": warehouse.BULK_PAIRS_SQL.format(project=project),
        "firm_series_pairs": FIRM_SERIES_PAIRS_SQL.format(project=project),
        "weekly": warehouse.weekly_sql(project, units_table),
        "ingredient_weekly": warehouse.ingredient_weekly_sql(project, units_table),
        "mgps_cells": warehouse.mgps_cells_sql(project, blocks_table),
    }
    dry: dict[str, Any] = {}
    config = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
    for name, sql in queries.items():
        job = client.query(sql, job_config=config)
        dry[name] = {"valid": True, "bytes_processed": int(job.total_bytes_processed or 0)}
        print(f"  dry run ok: {name} ({dry[name]['bytes_processed'] / 1e6:.1f} MB)")

    # S1 on one invented series: flat at 3 per week, then a spike in W.
    rows = []
    for week in range(-104, 0):
        reports = 3 if week < -10 else 30
        rows.append(
            {
                "series_key": "synthetic",
                "week": week,
                "week_start": T0 + dt.timedelta(days=7 * week),
                "reports": reports,
            }
        )
    series = bq_steps.upload(client, rows, bq_steps.SERIES_SCHEMA, "s1_series_dry_run")
    model = f"{project}.{warehouse.SCRATCH_DATASET}.s1_model_dry_run"
    client.query(arima.model_sql(model, series)).result()
    detected = [dict(r.items()) for r in client.query(arima.detect_sql(model, series)).result()]
    weeks = sorted((as_date(r["week_start"]) - T0).days // 7 for r in detected)
    print(f"  S1 synthetic: anomalous weeks {weeks}")
    write_results(
        REPO_ROOT / "results" / "backtest_dry_run.json",
        {
            "purpose": "SQL validation before analysis-v1; no outcome data read",
            "dry_runs": dry,
            "total_bytes_if_run": sum(d["bytes_processed"] for d in dry.values()),
            "s1_synthetic": {"planted_spike_weeks": list(range(-10, 0)), "flagged_weeks": weeks},
        },
        current_provenance(),
    )


if __name__ == "__main__":
    main()
