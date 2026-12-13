"""POST-HOC corrected S4 for D-026 (owner R-048.B1). Not a pre-specified analysis.

The registered S4 (protocol Section 6, D-019, D-023) looks a product's SDUD share up by
(``firm_id``, ingredient, family). For 380 of 684 events that key has no SDUD record in quarters
-8..-1, so the share is a flat 0: S4 cannot fire, yet the event counts as assessable (D-026).
Controls are drawn from firms with SDUD use, so almost every control has a series.

This script keeps the registered result as primary and adds two clearly labelled post-hoc
variants, computed on the same units, windows, threshold (3 SD and 2 points), seeds and event set:

* ``posthoc_s4_no_series_not_assessable``: the minimal fix. A unit (event or control) whose own
  product has no SDUD record in quarters -8..-1 is *not assessable* for S4 instead of "0, no
  signal". Everything else is as registered.
* ``posthoc_s4_labeler_lookup`` (the corrected S4): an event's product is identified, as protocol
  step 8 says, by the labeler codes of its recalled NDCs (``int_recall_units.labeler_codes`` of
  the event's recall numbers, same ingredient and family). Its share is the SDUD units of those
  labeler codes over the ingredient-family market. Controls keep their registered firm-level
  product (that is how they were drawn). In both groups a product with no SDUD record in
  quarters -8..-1 is not assessable.

Both variants recompute S4 and the composite (S1..S5) per unit from the committed per-unit
results (``results/backtest/units_primary.json``), then the primary metrics with the same
bootstrap and permutation seeds. Holm adjustment uses the new S4 p-value with the registered
p-values of S1, S2, S3 and S5 (unchanged signals, same seeds).

Inputs: committed unit results, the cached SDUD share query of the run, and two read-only
BigQuery queries cached under ``data/staged/backtest/queries`` (event labeler codes and SDUD
units per labeler code). Writes ``results/backtest/posthoc_s4_d026.json``.
Run: ``uv run python infra/audit/backtest_s4_posthoc.py``
"""

from __future__ import annotations

import datetime as dt
import gzip
import json
from collections import defaultdict
from typing import Any

from switchback.backtest import analysis, metrics
from switchback.backtest.design import COMPONENTS, PRIMARY
from switchback.backtest.outcomes import SignalResult, Unit, composite
from switchback.backtest.run import SEEDS, snapshot_info
from switchback.backtest.units import quarter_index
from switchback.backtest.warehouse import STAGE_DIR, cached_query
from switchback.provenance import REPO_ROOT, current_provenance, write_results
from switchback.signals.market_share import fired_quarters

UNITS = REPO_ROOT / "results" / "backtest" / "units_primary.json"
PRIMARY_RESULTS = REPO_ROOT / "results" / "backtest" / "primary.json"
SDUD_CACHE = STAGE_DIR / "queries" / "sdud.jsonl.gz"
OUTPUT = REPO_ROOT / "results" / "backtest" / "posthoc_s4_d026.json"
SERIES_QUARTERS = range(-8, 0)
N_RESAMPLES = 10_000

EVENT_LABELERS_SQL = """
SELECT e.event_key, e.ingredient_rxcui, e.dose_form_family AS family,
       ARRAY_AGG(DISTINCT lc ORDER BY lc) AS labeler_codes
FROM `{project}.sb_marts.fct_recall_events` AS e,
     UNNEST(e.recall_numbers) AS rn
JOIN `{project}.sb_intermediate.int_recall_units` AS u
  ON u.recall_number = rn
 AND u.ingredient_rxcui = e.ingredient_rxcui
 AND u.dose_form_family = e.dose_form_family,
     UNNEST(u.labeler_codes) AS lc
GROUP BY 1, 2, 3
ORDER BY 1
"""

LABELER_UNITS_SQL = """
WITH event_labelers AS (
  SELECT DISTINCT lc AS labeler_code, e.ingredient_rxcui, e.dose_form_family AS family
  FROM `{project}.sb_marts.fct_recall_events` AS e,
       UNNEST(e.recall_numbers) AS rn
  JOIN `{project}.sb_intermediate.int_recall_units` AS u
    ON u.recall_number = rn
   AND u.ingredient_rxcui = e.ingredient_rxcui
   AND u.dose_form_family = e.dose_form_family,
       UNNEST(u.labeler_codes) AS lc
)
SELECT s.labeler_code, s.ingredient_rxcui, n.family,
       (s.year * 4 + s.quarter - 1) AS quarter_index,
       SUM(s.units_reimbursed) AS units_reimbursed,
       LOGICAL_OR(s.units_reimbursed > 0 OR s.n_suppressed_rows > 0) AS used
FROM `{project}.sb_staging.stg_sdud_quarterly` AS s
JOIN `{project}.sb_intermediate.int_ndc11_products` AS n USING (ndc11)
JOIN event_labelers AS l
  ON l.labeler_code = s.labeler_code
 AND l.ingredient_rxcui = s.ingredient_rxcui
 AND l.family = n.family
WHERE n.family IS NOT NULL AND n.is_single_ingredient AND n.ingredient_rxcui = s.ingredient_rxcui
GROUP BY 1, 2, 3, 4
"""

Key = tuple[str, str, str]


def load_sdud() -> tuple[dict[Key, dict[int, float]], dict[tuple[str, str, int], float]]:
    """Registered firm-level shares and market units per (ingredient, family, quarter)."""
    shares: dict[Key, dict[int, float]] = defaultdict(dict)
    markets: dict[tuple[str, str, int], float] = {}
    with gzip.open(SDUD_CACHE, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            q = int(row["quarter_index"])
            if row["market_units"]:
                markets[(str(row["ingredient_rxcui"]), str(row["family"]), q)] = float(
                    row["market_units"]
                )
            if row["firm_id"] and row["share"] is not None:
                key = (str(row["firm_id"]), str(row["ingredient_rxcui"]), str(row["family"]))
                shares[key][q] = shares[key].get(q, 0.0) + float(row["share"])
    return shares, markets


def relative(
    product: dict[int, float], rxcui: str, family: str, t0: dt.date, markets: dict[Any, float]
) -> dict[int, float]:
    """Share by quarter relative to t0's quarter; quarters without a market are absent."""
    q0 = quarter_index(t0)
    return {
        q: product.get(q0 + q, 0.0)
        for q in range(PRIMARY.windows.baseline_quarters()[0], 0)
        if markets.get((rxcui, family, q0 + q), 0.0) > 0
    }


def s4_from_shares(shares: dict[int, float], t0: dt.date) -> SignalResult:
    fired = fired_quarters(
        shares,
        PRIMARY.s4_sd,
        PRIMARY.windows.baseline_quarters(),
        PRIMARY.windows.detection_quarters(),
    )
    if fired is None:
        return SignalResult(None)
    if not fired:
        return SignalResult(False, n_alarms=0)
    first = analysis.quarter_end_of_index(quarter_index(t0) + fired[0])
    return SignalResult(True, first, len(fired), metrics.available_date(first, "sdud"))


def has_series(product: dict[int, float] | set[int], t0: dt.date) -> bool:
    q0 = quarter_index(t0)
    return any(q0 + q in product for q in SERIES_QUARTERS)


def as_result(raw: dict[str, Any]) -> SignalResult:
    def day(value: str | None) -> dt.date | None:
        return dt.date.fromisoformat(value) if value else None

    return SignalResult(
        raw["fired"], day(raw["first_date"]), raw["n_alarms"], day(raw["available"])
    )


def summarize(units: list[Unit], registered_p: dict[str, float]) -> dict[str, Any]:
    """Primary metrics for S4 and the composites, Holm with the new S4 p, decision."""
    out: dict[str, Any] = {}
    for signal in ("S4", "Any", "Any_no_inspections"):
        out[signal] = analysis.signal_metrics(
            units, signal, PRIMARY.windows.detection_weeks, N_RESAMPLES, inferential=True
        )
    holm_input = {**registered_p, "S4": out["S4"]["permutation_p"]}
    holm = metrics.holm({k: v for k, v in holm_input.items() if v is not None})
    composite_ = out["Any"]
    n_events = int(composite_["events"]["n"])
    control_rate = composite_["controls"]["value"]
    return {
        "signals": out,
        "holm_adjusted_p": holm,
        "informative_signals": sorted(s for s, p in holm.items() if p < 0.05),
        "decision": metrics.decision(
            composite_.get("delta_ci95"), composite_.get("permutation_p"), n_events
        ),
        "decision_without_inspections": metrics.decision(
            out["Any_no_inspections"].get("delta_ci95"),
            out["Any_no_inspections"].get("permutation_p"),
            int(out["Any_no_inspections"]["events"]["n"]),
        ),
        "minimum_detectable_delta": metrics.minimum_detectable_delta(
            n_events, int(composite_["controls"]["n"]), float(control_rate)
        )
        if control_rate is not None
        else None,
    }


def main() -> None:
    from switchback.config import load_settings
    from switchback.ingest import bq

    client = bq.client_for(load_settings())
    project = str(client.project)

    def run_query(sql: str) -> list[dict[str, Any]]:
        return [dict(row.items()) for row in client.query(sql).result()]

    labelers = {
        r["event_key"]: list(r["labeler_codes"])
        for r in cached_query(
            "posthoc_event_labelers", EVENT_LABELERS_SQL.format(project=project), run_query
        )
    }
    labeler_units: dict[Key, dict[int, float]] = defaultdict(dict)
    labeler_used: dict[Key, set[int]] = defaultdict(set)
    for r in cached_query(
        "posthoc_labeler_units", LABELER_UNITS_SQL.format(project=project), run_query
    ):
        key = (str(r["labeler_code"]), str(r["ingredient_rxcui"]), str(r["family"]))
        q = int(r["quarter_index"])
        labeler_units[key][q] = labeler_units[key].get(q, 0.0) + float(r["units_reimbursed"] or 0)
        if r["used"]:
            labeler_used[key].add(q)

    shares, markets = load_sdud()
    raw_units = json.loads(UNITS.read_text())["units"]
    event_firm = {u["unit_id"]: u["firm_id"] for u in raw_units if u["role"] == "event"}
    primary = json.loads(PRIMARY_RESULTS.read_text())["primary"]
    registered_p = {
        s: primary["signals"][s]["permutation_p"]
        for s in COMPONENTS
        if s != "S4" and primary["signals"][s].get("permutation_p") is not None
    }

    variants: dict[str, list[Unit]] = {"minimal": [], "labeler": []}
    coverage: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    changed: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for raw in raw_units:
        t0 = dt.date.fromisoformat(raw["t0"])
        rxcui, family, role = raw["ingredient_rxcui"], raw["family"], raw["role"]
        base = {name: as_result(value) for name, value in raw["signals"].items()}
        firm_product = shares.get((raw["firm_id"] or "", rxcui, family), {})
        firm_has = has_series(firm_product, t0)

        minimal_s4 = base["S4"] if firm_has else SignalResult(None)

        if role == "event":
            codes = labelers.get(raw["unit_id"], [])
            q0 = quarter_index(t0)
            product: dict[int, float] = defaultdict(float)
            used: set[int] = set()
            for code in codes:
                for q, units_ in labeler_units.get((code, rxcui, family), {}).items():
                    product[q] += units_
                used |= labeler_used.get((code, rxcui, family), set())
            for q in list(product):
                market = markets.get((rxcui, family, q), 0.0)
                product[q] = product[q] / market if market > 0 else 0.0
            labeler_has = any(q0 + q in used for q in SERIES_QUARTERS)
            labeler_s4 = (
                s4_from_shares(relative(product, rxcui, family, t0, markets), t0)
                if labeler_has
                else SignalResult(None)
            )
            coverage["event"]["with_labeler_codes" if codes else "no_labeler_codes"] += 1
            coverage["event"]["labeler_series" if labeler_has else "no_labeler_series"] += 1
        else:
            labeler_s4 = minimal_s4
        coverage[role]["firm_series" if firm_has else "no_firm_series"] += 1

        cluster = raw["firm_id"] if role == "event" else event_firm[raw["matched_set"]]
        for name, s4 in (("minimal", minimal_s4), ("labeler", labeler_s4)):
            results = {**base, "S4": s4}
            results["Any"] = composite(results, COMPONENTS)
            without = {**results, "S5": results["S5_no_inspections"]}
            results["Any_no_inspections"] = composite(without, COMPONENTS)
            for signal in ("S4", "Any"):
                if results[signal].fired != base[signal].fired:
                    label = f"{role}:{signal}:{base[signal].fired}->{results[signal].fired}"
                    changed[name][label] += 1
            unit = Unit(raw["unit_id"], role, raw["matched_set"], cluster, t0, results)
            variants[name].append(unit)

    registered = {
        "S4": {k: primary["signals"]["S4"][k] for k in ("events", "controls", "delta")}
        | {k: primary["signals"]["S4"].get(k) for k in ("delta_ci95", "permutation_p")},
        "Any": {k: primary["signals"]["Any"][k] for k in ("events", "controls", "delta")}
        | {k: primary["signals"]["Any"].get(k) for k in ("delta_ci95", "permutation_p")},
        "holm_adjusted_p": primary["holm_adjusted_p"],
        "decision": primary["decision"],
        "decision_without_inspections": primary["decision_without_inspections"],
        "informative_signals": primary["informative_signals"],
    }
    results_by_variant = {
        "posthoc_s4_no_series_not_assessable": summarize(variants["minimal"], registered_p),
        "posthoc_s4_labeler_lookup": summarize(variants["labeler"], registered_p),
    }
    for result in results_by_variant.values():
        result["conclusion_changes_vs_registered"] = {
            key: {"registered": registered[key], "posthoc": result[key]}
            for key in ("decision", "decision_without_inspections", "informative_signals")
            if registered[key] != result[key]
        }
    snapshot, versions = snapshot_info()
    payload = {
        "deviation": "D-026",
        "status": "POST-HOC analysis written after the analysis-v1.1 results were read (owner "
        "R-048.B1). Not pre-specified. The registered S4 and composite results in primary.json "
        "remain the primary result.",
        "caveat": "Signals are for review, not evidence of a quality defect. No behavioral score "
        "is attached to any real manufacturer.",
        "unchanged": "units, matched sets, windows, S4 threshold (3 SD and 2 points), seeds, "
        "event set, S1-S3 and S5 results",
        "variants": {
            "posthoc_s4_no_series_not_assessable": "S4 not assessable when the unit's own "
            "firm-level product has no SDUD record in quarters -8..-1 (events and controls)",
            "posthoc_s4_labeler_lookup": "events: product = SDUD units of the recalled NDCs' "
            "labeler codes (protocol step 8), not assessable when those codes have no SDUD "
            "record in quarters -8..-1; controls: registered firm-level product, same rule",
        },
        "coverage": {role: dict(v) for role, v in coverage.items()},
        "units_whose_result_changed": {name: dict(v) for name, v in changed.items()},
        "registered_primary": registered,
        "results": results_by_variant,
    }
    write_results(
        OUTPUT,
        payload,
        current_provenance(data_snapshot_date=snapshot, source_versions=versions, seeds=SEEDS),
    )
    print(f"wrote {OUTPUT.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
