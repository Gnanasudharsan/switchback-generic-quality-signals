"""Recall events whose firm-level FAERS series are too long for the API (D-015, R-022.1).

For each recall set (primary ``fct_recall_events``, sensitivity
``fct_recall_events_sensitivity``) and each FAERS variant, counts the events whose (firm,
ingredient) firm-level series has ``source = 'none'`` in ``stg_faers_firm_series``. Under D-015
these are not assessable for the FAERS signals that use that variant in the primary analysis,
and Phase 5 reports primary results with and without them. Only event counts and ingredient
names are written; no signal or outcome is computed. Writes
``results/faers_too_long_events.json``.

Run after ``make models``: ``uv run python infra/audit/faers_too_long_events.py``
"""

from __future__ import annotations

from typing import Any

from switchback.config import load_settings
from switchback.ingest import bq
from switchback.provenance import REPO_ROOT, current_provenance, write_results

SETS = {"primary": "fct_recall_events", "sensitivity": "fct_recall_events_sensitivity"}

BY_VARIANT = """
SELECT
  f.variant,
  COUNT(DISTINCT e.event_key) AS events_too_long,
  ARRAY_AGG(DISTINCT f.ingredient_name ORDER BY f.ingredient_name) AS ingredients
FROM sb_marts.{table} AS e
JOIN sb_staging.stg_faers_firm_series AS f
  ON f.firm_id = e.firm_id AND f.ingredient_rxcui = e.ingredient_rxcui
WHERE f.source = 'none'
GROUP BY f.variant
ORDER BY f.variant
"""

# "Ingredients too long" are those with at least one too-long firm-level ``all`` series: the
# 15 ingredients quoted in D-015. An event in one of them is not necessarily affected: only
# events whose own (firm, ingredient) series is too long are.
TOTALS = """
WITH too_long_ingredients AS (
  SELECT DISTINCT ingredient_rxcui
  FROM sb_staging.stg_faers_firm_series
  WHERE variant = 'all' AND source = 'none'
),
name_firms AS (
  SELECT DISTINCT m.firm_id, s.ingredient_rxcui
  FROM sb_staging.stg_faers_series AS s
  JOIN sb_staging.stg_firm_mentions AS m
    ON m.raw_name = s.manufacturer_name AND m.source = 'faers_manufacturer'
  WHERE s.attribution = 'unique'
),
current_products AS (
  SELECT DISTINCT firm_id, ingredient_rxcui FROM sb_marts.dim_product
)
SELECT
  COUNT(DISTINCT e.event_key) AS events,
  COUNT(DISTINCT IF(t.ingredient_rxcui IS NOT NULL, e.event_key, NULL))
    AS events_in_too_long_ingredients,
  COUNT(DISTINCT IF(f.source = 'none', e.event_key, NULL)) AS events_too_long_any_variant,
  COUNT(DISTINCT IF(f.firm_id IS NULL, e.event_key, NULL)) AS events_without_firm_series,
  COUNT(DISTINCT IF(n.firm_id IS NULL, e.event_key, NULL)) AS events_without_name_series,
  COUNT(DISTINCT IF(f.firm_id IS NULL AND p.firm_id IS NOT NULL, e.event_key, NULL))
    AS events_without_firm_series_but_current_product
FROM sb_marts.{table} AS e
LEFT JOIN sb_staging.stg_faers_firm_series AS f
  ON f.firm_id = e.firm_id AND f.ingredient_rxcui = e.ingredient_rxcui
LEFT JOIN too_long_ingredients AS t ON t.ingredient_rxcui = e.ingredient_rxcui
LEFT JOIN name_firms AS n ON n.firm_id = e.firm_id AND n.ingredient_rxcui = e.ingredient_rxcui
LEFT JOIN current_products AS p
  ON p.firm_id = e.firm_id AND p.ingredient_rxcui = e.ingredient_rxcui
"""


def main() -> None:
    client: Any = bq.client_for(load_settings())
    out: dict[str, Any] = {"method": "infra/audit/faers_too_long_events.py (D-015, R-022.1)"}
    try:
        for name, table in SETS.items():
            totals = dict(next(iter(client.query(TOTALS.format(table=table)).result())))
            by_variant = [dict(r) for r in client.query(BY_VARIANT.format(table=table)).result()]
            out[name] = {"table": table, **totals, "by_variant": by_variant}
    finally:
        client.close()
    path = REPO_ROOT / "results" / "faers_too_long_events.json"
    write_results(path, out, current_provenance())
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
