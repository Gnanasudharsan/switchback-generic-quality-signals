"""BigQuery inputs for the backtest (read-only queries plus batch-loaded scratch tables).

Every query result is cached as gzipped JSON lines under ``data/staged/backtest/`` together with
its SQL, so the analysis can be re-run from disk and a reviewer can see exactly what was read.
Only ``sb_backtest`` scratch tables are written (batch load jobs and ``CREATE OR REPLACE``, as
the sandbox allows); no Switchback model or raw table is changed.

FAERS counts are binned into weeks relative to each unit's index date in SQL:
``week = FLOOR(days(receive_date - t0) / 7)``, so week -1 ends the day before t0 (Section 5).
"""

from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
import re
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from switchback.provenance import REPO_ROOT

STAGE_DIR = REPO_ROOT / "data" / "staged" / "backtest"
SCRATCH_DATASET = "sb_backtest"
FIRST_WEEK = -156  # earliest week any analysis needs (SA2 W = 104 weeks)
LAST_WEEK = 12  # end of the descriptive post window P
_IDENTIFIER = re.compile(r"^[A-Za-z0-9_.-]+$")

Row = dict[str, Any]
QueryFn = Callable[[str], list[Row]]


def _checked(name: str) -> str:
    if not _IDENTIFIER.match(name):
        raise ValueError(f"not a plain identifier: {name!r}")
    return name


def _json_default(value: object) -> str:
    if isinstance(value, dt.date):
        return value.isoformat()
    raise TypeError(f"cannot serialize {type(value).__name__}")


def write_rows(path: Path, rows: Iterable[Row]) -> int:
    """Write rows as gzipped JSON lines; returns the row count."""
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, default=_json_default, sort_keys=True) + "\n")
            count += 1
    return count


def read_rows(path: Path) -> list[Row]:
    """Read gzipped JSON lines written by ``write_rows``."""
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]


def cached_query(name: str, sql: str, run: QueryFn, stage_dir: Path = STAGE_DIR) -> list[Row]:
    """Run ``sql`` once and cache its rows; a cached result is reused only for identical SQL."""
    digest = hashlib.sha256(sql.encode()).hexdigest()[:16]
    data_path = stage_dir / "queries" / f"{name}.jsonl.gz"
    meta_path = stage_dir / "queries" / f"{name}.json"
    if data_path.exists() and meta_path.exists():
        meta = json.loads(meta_path.read_text())
        if meta.get("sql_sha256_16") == digest:
            return read_rows(data_path)
    rows = run(sql)
    count = write_rows(data_path, rows)
    meta_path.write_text(
        json.dumps(
            {
                "name": name,
                "sql_sha256_16": digest,
                "rows": count,
                "fetched_at_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
                "sql": sql,
            },
            indent=2,
        )
    )
    return rows


# --- Inputs that do not depend on units ------------------------------------------------------

EVENTS_SQL = """
SELECT recall_set, event_key, firm_id, firm_name, s5_assessable, ingredient_rxcui,
       ingredient_name, dose_form_family, t0, first_report_date, primary_reason_category,
       reason_categories, fda_event_ids, recall_numbers, most_severe_class
FROM `{project}.sb_marts.{table}`
ORDER BY event_key
"""

# Control exclusion (Section 4) and sham-date exclusion (SA9): Class I/II drug recalls of any
# product, any warning letter, any import-alert addition (66-40, 99-32; D-008).
EXCLUSIONS_SQL = """
SELECT firm_id, action_type, action_date
FROM `{project}.sb_marts.mart_regulatory_timeline`
WHERE (action_type = 'recall' AND detail IN ('Class I', 'Class II'))
   OR action_type IN ('warning_letter', 'import_alert')
"""

# S5 (Section 6): any warning letter, any import-alert addition, any inspection classified OAI.
# Inspections are dated at their end date (D-016: no decision date exists).
S5_ACTIONS_SQL = """
SELECT firm_id, 'warning_letter' AS action_type, letter_issue_date AS action_date,
       posted_date AS available_date, letter_url AS source_url
FROM `{project}.sb_marts.fct_warning_letters` WHERE firm_id IS NOT NULL
UNION ALL
SELECT firm_id, 'import_alert', date_published, date_published, alert_list_url
FROM `{project}.sb_marts.fct_import_alerts` WHERE firm_id IS NOT NULL
UNION ALL
SELECT firm_id, 'inspection_oai', action_date, action_date,
       'https://datadashboard.fda.gov/ora/cd/inspections.htm'
FROM `{project}.sb_marts.fct_inspections`
WHERE firm_id IS NOT NULL AND classification_code = 'OAI' AND action_date IS NOT NULL
"""

SDUD_SQL = """
SELECT firm_key, firm_id, ingredient_rxcui, family, quarter_index, used, units_reimbursed,
       market_units, share
FROM `{project}.sb_marts.fct_sdud_quarterly_share`
"""

# Firm-level FAERS series that are too long for the API (D-011, D-015): not assessable.
TOO_LONG_SQL = """
SELECT firm_id, ingredient_rxcui, variant
FROM `{project}.sb_staging.stg_faers_firm_series`
WHERE source = 'none'
"""

# Name-level series answered from the bulk files (D-012): the units SA11 can change.
BULK_PAIRS_SQL = """
WITH faers_firm AS (
  SELECT raw_name AS manufacturer_name, ANY_VALUE(firm_id) AS firm_id
  FROM `{project}.sb_staging.stg_firm_mentions`
  WHERE source = 'faers_manufacturer'
  GROUP BY raw_name
)
SELECT DISTINCT m.firm_id, s.ingredient_rxcui
FROM `{project}.raw_openfda.faers_bulk_series` AS b
JOIN `{project}.sb_staging.stg_faers_series` AS s USING (series_id)
JOIN faers_firm AS m ON m.manufacturer_name = s.manufacturer_name
WHERE m.firm_id IS NOT NULL
"""


# SA13 (D-025): the in-scope drug-quality (CGMP) warning letters (the Phase 4 target list:
# drug-quality letters with a letter page; 638 at the Phase 4 crawl).
DRUG_QUALITY_LETTERS_SQL = """
SELECT letter_url
FROM `{project}.sb_marts.fct_warning_letters`
WHERE drug_quality AND letter_url IS NOT NULL
"""


def static_inputs(project: str, run: QueryFn, stage_dir: Path = STAGE_DIR) -> dict[str, list[Row]]:
    """Every input that does not depend on the unit list."""
    project = _checked(project)
    return {
        "events_recovered": cached_query(
            "events_recovered",
            EVENTS_SQL.format(project=project, table="fct_recall_events"),
            run,
            stage_dir,
        ),
        "events_current": cached_query(
            "events_current",
            EVENTS_SQL.format(project=project, table="fct_recall_events_sensitivity"),
            run,
            stage_dir,
        ),
        "exclusions": cached_query(
            "exclusions", EXCLUSIONS_SQL.format(project=project), run, stage_dir
        ),
        "s5_actions": cached_query(
            "s5_actions", S5_ACTIONS_SQL.format(project=project), run, stage_dir
        ),
        "sdud": cached_query("sdud", SDUD_SQL.format(project=project), run, stage_dir),
        "too_long": cached_query("too_long", TOO_LONG_SQL.format(project=project), run, stage_dir),
        "bulk_pairs": cached_query(
            "bulk_pairs", BULK_PAIRS_SQL.format(project=project), run, stage_dir
        ),
        "drug_quality_letters": cached_query(
            "drug_quality_letters", DRUG_QUALITY_LETTERS_SQL.format(project=project), run, stage_dir
        ),
    }


def is_cached(name: str, sql: str, stage_dir: Path = STAGE_DIR) -> bool:
    """True if ``cached_query`` would answer ``sql`` from the cache without querying."""
    digest = hashlib.sha256(sql.encode()).hexdigest()[:16]
    meta_path = stage_dir / "queries" / f"{name}.json"
    data_path = stage_dir / "queries" / f"{name}.jsonl.gz"
    if not (meta_path.exists() and data_path.exists()):
        return False
    return bool(json.loads(meta_path.read_text()).get("sql_sha256_16") == digest)


# --- Unit-dependent FAERS inputs -------------------------------------------------------------

# Daily counts by firm under the three attribution/counting rules S1-S3 can use:
# firm_unique (primary, D-015), name_unique (SA12, bulk series counted api_equivalent, D-012)
# and name_unique_dedup (SA11: the same per-name series, bulk series counted with one record per
# safetyreportid). The dedup rule rebuilds the per-name sum exactly as int_faers_daily_by_firm
# does, swapping only the bulk rows.
DAILY_CTE = """
faers_firm AS (
  SELECT raw_name AS manufacturer_name, ANY_VALUE(firm_id) AS firm_id
  FROM `{project}.sb_staging.stg_firm_mentions`
  WHERE source = 'faers_manufacturer'
  GROUP BY raw_name
),
dedup_daily AS (
  SELECT series_id, receive_date, reports FROM `{project}.sb_staging.stg_faers_daily`
  WHERE source = 'api'
  UNION ALL
  SELECT series_id, receive_date, reports FROM `{project}.raw_openfda.faers_bulk_daily`
  WHERE counting = 'latest_version_dedup'
),
name_dedup AS (
  SELECT m.firm_id AS firm_key, s.ingredient_rxcui, 'name_unique_dedup' AS attribution,
         s.variant, d.receive_date, SUM(d.reports) AS reports
  FROM dedup_daily AS d
  JOIN `{project}.sb_staging.stg_faers_series` AS s USING (series_id)
  LEFT JOIN faers_firm AS m ON m.manufacturer_name = s.manufacturer_name
  WHERE s.attribution != 'ingredient' AND m.firm_id IS NOT NULL
  GROUP BY 1, 2, 3, 4, 5
),
daily AS (
  SELECT firm_key, ingredient_rxcui, attribution, variant, receive_date, reports
  FROM `{project}.sb_intermediate.int_faers_daily_by_firm`
  WHERE attribution IN ('firm_unique', 'name_unique', 'ingredient')
  UNION ALL
  SELECT firm_key, ingredient_rxcui, attribution, variant, receive_date, reports FROM name_dedup
)"""

WEEKLY_SQL = """
WITH units AS (SELECT unit_id, firm_key, ingredient_rxcui, t0 FROM `{units_table}`),
{daily_cte}
SELECT u.unit_id, d.attribution, d.variant,
       CAST(FLOOR(DATE_DIFF(d.receive_date, u.t0, DAY) / 7) AS INT64) AS week,
       SUM(d.reports) AS reports
FROM units AS u
JOIN daily AS d
  ON d.firm_key = u.firm_key AND d.ingredient_rxcui = u.ingredient_rxcui
WHERE d.attribution != 'ingredient'
  AND d.receive_date BETWEEN DATE_ADD(u.t0, INTERVAL {first_day} DAY)
                         AND DATE_ADD(u.t0, INTERVAL {last_day} DAY)
GROUP BY 1, 2, 3, 4
"""

# Ingredient totals per unit week: the sum over every firm of each attribution rule (S2 other
# firms = total minus the unit's own firm) and the ingredient-level count of all reports for the
# ingredient, whatever the manufacturer (SA3 part a).
INGREDIENT_WEEKLY_SQL = """
WITH units AS (SELECT DISTINCT ingredient_rxcui, t0 FROM `{units_table}`),
{daily_cte}
SELECT u.ingredient_rxcui, u.t0, d.attribution, d.variant,
       CAST(FLOOR(DATE_DIFF(d.receive_date, u.t0, DAY) / 7) AS INT64) AS week,
       SUM(d.reports) AS reports
FROM units AS u
JOIN daily AS d ON d.ingredient_rxcui = u.ingredient_rxcui
WHERE d.variant IN ('all', 'quality', 'serious', 'quality_serious', 'consumer',
                    'quality_consumer')
  AND d.receive_date BETWEEN DATE_ADD(u.t0, INTERVAL {first_day} DAY)
                         AND DATE_ADD(u.t0, INTERVAL {last_day} DAY)
GROUP BY 1, 2, 3, 4, 5
"""

# MGPS (SA1 S2 part, SA8): all (firm, ingredient) cells with N >= 1 quality reports in each
# distinct calendar block, with E from the ingredient's firm-level totals in the same block
# (the same within-ingredient expectation as S2). Firm-level attribution, all reports.
MGPS_CELLS_SQL = """
WITH blocks AS (SELECT DISTINCT t0, block_start, block_end FROM `{blocks_table}`),
cells AS (
  SELECT b.t0, b.block_start, d.firm_key, d.ingredient_rxcui,
         SUM(IF(d.variant = 'quality', d.reports, 0)) AS n_quality,
         SUM(IF(d.variant = 'all', d.reports, 0)) AS n_all
  FROM blocks AS b
  JOIN `{project}.sb_intermediate.int_faers_daily_by_firm` AS d
    ON d.receive_date BETWEEN DATE_ADD(b.t0, INTERVAL 7 * b.block_start DAY)
                          AND DATE_ADD(b.t0, INTERVAL 7 * b.block_end + 6 DAY)
  WHERE d.attribution = 'firm_unique' AND d.variant IN ('all', 'quality')
  GROUP BY 1, 2, 3, 4
),
with_totals AS (
  SELECT *,
         SUM(n_quality) OVER (PARTITION BY t0, block_start, ingredient_rxcui) AS i_quality,
         SUM(n_all) OVER (PARTITION BY t0, block_start, ingredient_rxcui) AS i_all
  FROM cells
)
SELECT t0, block_start, firm_key, ingredient_rxcui, n_quality AS n,
       SAFE_DIVIDE(n_all * i_quality, i_all) AS e
FROM with_totals
WHERE n_quality >= 1 AND i_all > 0
"""


def daily_cte(project: str) -> str:
    return DAILY_CTE.format(project=_checked(project))


def weekly_sql(project: str, units_table: str) -> str:
    return WEEKLY_SQL.format(
        units_table=_checked(units_table),
        daily_cte=daily_cte(project),
        first_day=7 * FIRST_WEEK,
        last_day=7 * LAST_WEEK + 6,
    )


def ingredient_weekly_sql(project: str, units_table: str) -> str:
    return INGREDIENT_WEEKLY_SQL.format(
        units_table=_checked(units_table),
        daily_cte=daily_cte(project),
        first_day=7 * FIRST_WEEK,
        last_day=7 * LAST_WEEK + 6,
    )


def mgps_cells_sql(project: str, blocks_table: str) -> str:
    return MGPS_CELLS_SQL.format(project=_checked(project), blocks_table=_checked(blocks_table))
