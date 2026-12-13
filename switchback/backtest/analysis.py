"""Per-unit signals S1-S5, S3b and the composites, and the metrics of one analysis.

Signals follow protocol Section 6 with the clarifications in D-019 and D-023:

- FAERS series (S1-S3, S3b): weekly counts relative to the index date from the attribution rule
  of the analysis (firm-level unique, per-name, or per-name with dedup counting) and its report
  scope (all, serious, consumer). Assessable when the unit's own series is not too long for the
  API (firm level only, D-011/D-015) and has at least 5 reports in B and W together.
- S2 blocks: 13-week blocks over W; a = the unit's quality-term reports, b = its other reports,
  c and d = the same for every other firm of the ingredient under the same attribution rule.
- S4: SDUD share per quarter relative to the index quarter. A quarter is missing (S4 not
  assessable) when the ingredient-family market has no reported units; when the market has
  units and the product has none, its share is 0.
- S5: actions against the unit's resolved firm dated in W. Not assessable for events that
  step 8 leaves unresolved (``s5_assessable`` false).

Signal dates are the end of the firing week, block, quarter or the action date. ``available``
adds the source's publication lag (Section 7.4, D-014).
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache
from typing import Any

from switchback.backtest import metrics
from switchback.backtest.design import COMPONENTS, REPORTED_SIGNALS, Spec, Windows
from switchback.backtest.outcomes import SignalResult, Unit, composite
from switchback.backtest.units import BacktestUnit, as_date, quarter_index
from switchback.signals import cusum, disproportionality, maxsprt, mgps
from switchback.signals.disproportionality import Table2x2
from switchback.signals.market_share import fired_quarters

MIN_FAERS_REPORTS = 5
SCOPE_VARIANTS: dict[str, tuple[str, str]] = {
    "all": ("all", "quality"),
    "serious": ("serious", "quality_serious"),
    "consumer": ("consumer", "quality_consumer"),
}
PRIMARY_ATTRIBUTION = "firm_unique"

WeekCounts = dict[int, int]


def attribution_name(spec: Spec) -> str:
    """Name of the daily-count rule in the warehouse inputs."""
    if spec.attribution == "firm_unique":
        if spec.counting != "api_equivalent":
            raise ValueError("dedup counting applies to per-name series only (D-012)")
        return "firm_unique"
    return "name_unique_dedup" if spec.counting == "latest_version_dedup" else "name_unique"


def week_end(t0: dt.date, week: int) -> dt.date:
    """Last day of relative week ``week`` (week -1 ends the day before t0)."""
    return t0 + dt.timedelta(days=7 * week + 6)


def quarter_end_of_index(index: int) -> dt.date:
    year, quarter = divmod(index, 4)
    return metrics.quarter_end(dt.date(year, 3 * quarter + 1, 1))


@dataclass
class Inputs:
    """Everything the signal computations read, already indexed."""

    weekly: dict[tuple[str, str, str], WeekCounts]  # (unit, attribution, variant)
    ingredient_weekly: dict[tuple[str, str, str, str], WeekCounts]  # (rxcui, t0, attr, variant)
    too_long: set[tuple[str, str, str]]  # (firm, rxcui, variant), firm-level series
    shares: dict[tuple[str, str, str], dict[int, float]]  # (firm, rxcui, family) -> q -> share
    markets: set[tuple[str, str, int]]  # (rxcui, family, quarter_index) with reported units
    actions: dict[str, list[dict[str, Any]]]  # firm -> S5 actions
    s1: dict[tuple[object, ...], dict[str, list[int]]] = field(default_factory=dict)
    s1_assessable: dict[tuple[object, ...], set[str]] = field(default_factory=dict)
    mgps_eb05: dict[tuple[str, int], tuple[float, int]] = field(default_factory=dict)
    drug_quality_letters: set[str] = field(default_factory=set)  # SA13 (D-024)


def index_inputs(
    weekly_rows: list[dict[str, Any]],
    ingredient_rows: list[dict[str, Any]],
    too_long_rows: list[dict[str, Any]],
    sdud_rows: list[dict[str, Any]],
    action_rows: list[dict[str, Any]],
) -> Inputs:
    """Index the raw query rows for fast lookups."""
    weekly: dict[tuple[str, str, str], WeekCounts] = defaultdict(dict)
    for row in weekly_rows:
        weekly[(row["unit_id"], row["attribution"], row["variant"])][int(row["week"])] = int(
            row["reports"]
        )
    ingredient: dict[tuple[str, str, str, str], WeekCounts] = defaultdict(dict)
    for row in ingredient_rows:
        key = (row["ingredient_rxcui"], str(row["t0"]), row["attribution"], row["variant"])
        ingredient[key][int(row["week"])] = int(row["reports"])
    shares: dict[tuple[str, str, str], dict[int, float]] = defaultdict(dict)
    markets: set[tuple[str, str, int]] = set()
    for row in sdud_rows:
        if row["market_units"] and float(row["market_units"]) > 0:
            markets.add((row["ingredient_rxcui"], row["family"], int(row["quarter_index"])))
        if row["firm_id"] and row["share"] is not None:
            product = (str(row["firm_id"]), str(row["ingredient_rxcui"]), str(row["family"]))
            q = int(row["quarter_index"])
            shares[product][q] = shares[product].get(q, 0.0) + float(row["share"])
    actions: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in action_rows:
        actions[row["firm_id"]].append(
            {
                **row,
                "action_date": as_date(row["action_date"]),
                "available_date": as_date(row["available_date"] or row["action_date"]),
            }
        )
    too_long = {(r["firm_id"], r["ingredient_rxcui"], r["variant"]) for r in too_long_rows}
    return Inputs(dict(weekly), dict(ingredient), too_long, dict(shares), markets, dict(actions))


# --- FAERS ------------------------------------------------------------------------------------


def counts(series: WeekCounts, start: int, end: int) -> list[int]:
    return [series.get(w, 0) for w in range(start, end + 1)]


def faers_assessable(
    unit: BacktestUnit, spec: Spec, data: Inputs, need_quality: bool = False
) -> bool:
    """Own series answerable (firm level) and >= 5 reports in B and W."""
    total_variant, quality_variant = SCOPE_VARIANTS[spec.report_scope]
    if spec.attribution == "firm_unique":
        firm = unit.firm_id or ""
        if (firm, unit.ingredient_rxcui, total_variant) in data.too_long:
            return False
        if need_quality and (firm, unit.ingredient_rxcui, quality_variant) in data.too_long:
            return False
    series = data.weekly.get((unit.unit_id, attribution_name(spec), total_variant), {})
    window = spec.windows
    in_b = sum(counts(series, *window.baseline))
    in_w = sum(counts(series, *window.detection))
    return in_b + in_w >= MIN_FAERS_REPORTS


def total_series(unit: BacktestUnit, spec: Spec, data: Inputs) -> WeekCounts:
    return data.weekly.get(
        (unit.unit_id, attribution_name(spec), SCOPE_VARIANTS[spec.report_scope][0]), {}
    )


def faers_available(day: dt.date) -> dt.date:
    return metrics.available_date(day, "faers")


def s1_result(unit: BacktestUnit, spec: Spec, data: Inputs) -> SignalResult:
    key = s1_detect_key(spec)
    if key not in data.s1:
        raise KeyError(f"S1 results missing for {key}")
    if unit.unit_id not in data.s1_assessable.get(key, set()):
        return SignalResult(None)
    weeks = sorted(data.s1[key].get(unit.unit_id, []))
    if not weeks:
        return SignalResult(False, n_alarms=0)
    first = week_end(unit.t0, weeks[0])
    return SignalResult(True, first, len(weeks), faers_available(first))


def s1_detect_key(spec: Spec) -> tuple[object, ...]:
    return (*spec.s1_model_key, spec.windows.detection, spec.s1_threshold)


def block_tables(unit: BacktestUnit, spec: Spec, data: Inputs) -> list[tuple[int, int, Table2x2]]:
    """(block start, block end, 2x2 table) for each S2 block."""
    attribution = attribution_name(spec)
    total_variant, quality_variant = SCOPE_VARIANTS[spec.report_scope]
    own_all = data.weekly.get((unit.unit_id, attribution, total_variant), {})
    own_quality = data.weekly.get((unit.unit_id, attribution, quality_variant), {})
    t0 = unit.t0.isoformat()
    ing_all = data.ingredient_weekly.get(
        (unit.ingredient_rxcui, t0, attribution, total_variant), {}
    )
    ing_quality = data.ingredient_weekly.get(
        (unit.ingredient_rxcui, t0, attribution, quality_variant), {}
    )
    tables = []
    for start, end in spec.windows.blocks():
        a = sum(counts(own_quality, start, end))
        b = max(sum(counts(own_all, start, end)) - a, 0)
        c = max(sum(counts(ing_quality, start, end)) - a, 0)
        d = max(sum(counts(ing_all, start, end)) - sum(counts(ing_quality, start, end)) - b, 0)
        tables.append((start, end, Table2x2(a, b, c, d)))
    return tables


def s2_result(unit: BacktestUnit, spec: Spec, data: Inputs) -> SignalResult:
    if not faers_assessable(unit, spec, data, need_quality=True):
        return SignalResult(None)
    fired_blocks: list[int] = []
    for start, end, table in block_tables(unit, spec, data):
        if spec.s2_method == "ic":
            fires = disproportionality.s2_fires(table)
        elif spec.s2_method == "prr":
            fires = disproportionality.prr_signal(table)
        elif spec.s2_method == "mgps":
            eb05, n = data.mgps_eb05.get((unit.unit_id, start), (0.0, 0))
            fires = mgps.fires(eb05, n, spec.s2_mgps_threshold)
        else:
            raise ValueError(f"unknown S2 method {spec.s2_method}")
        if fires:
            fired_blocks.append(end)
    if not fired_blocks:
        return SignalResult(False, n_alarms=0)
    first = week_end(unit.t0, fired_blocks[0])
    return SignalResult(True, first, len(fired_blocks), faers_available(first))


@cache
def decision_limit(lambda0: float, arl: float) -> float:
    return cusum.decision_limit(lambda0, target_arl=arl)


@cache
def maxsprt_cv(horizon: float) -> float:
    return maxsprt.critical_value(horizon)


def s3_result(unit: BacktestUnit, spec: Spec, data: Inputs) -> SignalResult:
    if not faers_assessable(unit, spec, data):
        return SignalResult(None)
    series = total_series(unit, spec, data)
    lambda0 = cusum.baseline_rate(counts(series, *spec.windows.baseline))
    h = decision_limit(round(lambda0, 10), spec.s3_arl)
    detection = counts(series, *spec.windows.detection)
    alarms = cusum.alarms(detection, cusum.reference_value(lambda0), h)
    if not alarms:
        return SignalResult(False, n_alarms=0)
    first = week_end(unit.t0, spec.windows.detection[0] + alarms[0])
    return SignalResult(True, first, len(alarms), faers_available(first))


def s3b_result(unit: BacktestUnit, spec: Spec, data: Inputs) -> SignalResult:
    if not faers_assessable(unit, spec, data):
        return SignalResult(None)
    series = total_series(unit, spec, data)
    lambda0 = cusum.baseline_rate(counts(series, *spec.windows.baseline))
    detection = counts(series, *spec.windows.detection)
    expected = [lambda0 * (i + 1) for i in range(len(detection))]
    observed: list[int] = []
    running = 0
    for value in detection:
        running += value
        observed.append(running)
    cv = maxsprt_cv(round(lambda0 * len(detection), 10))
    position = maxsprt.first_signal(expected, observed, cv)
    if position is None:
        return SignalResult(False, n_alarms=0)
    first = week_end(unit.t0, spec.windows.detection[0] + position)
    return SignalResult(True, first, 1, faers_available(first))


# --- SDUD and regulatory -----------------------------------------------------------------------


def relative_shares(unit: BacktestUnit, windows: Windows, data: Inputs) -> dict[int, float]:
    """Share by quarter relative to the index quarter; quarters without a market are absent."""
    q0 = quarter_index(unit.t0)
    product = data.shares.get((unit.firm_id or "", unit.ingredient_rxcui, unit.family), {})
    out: dict[int, float] = {}
    for q in range(windows.baseline_quarters()[0], 0):
        if (unit.ingredient_rxcui, unit.family, q0 + q) in data.markets:
            out[q] = product.get(q0 + q, 0.0)
    return out


def s4_result(unit: BacktestUnit, spec: Spec, data: Inputs) -> SignalResult:
    shares = relative_shares(unit, spec.windows, data)
    fired = fired_quarters(
        shares, spec.s4_sd, spec.windows.baseline_quarters(), spec.windows.detection_quarters()
    )
    if fired is None:
        return SignalResult(None)
    if not fired:
        return SignalResult(False, n_alarms=0)
    first = quarter_end_of_index(quarter_index(unit.t0) + fired[0])
    return SignalResult(True, first, len(fired), metrics.available_date(first, "sdud"))


def s5_result(
    unit: BacktestUnit, spec: Spec, data: Inputs, include_inspections: bool = True
) -> SignalResult:
    if not unit.s5_assessable or not unit.firm_id:
        return SignalResult(None)
    start = unit.t0 + dt.timedelta(weeks=spec.windows.detection[0])
    end = unit.t0 - dt.timedelta(days=1)
    found = [
        a
        for a in data.actions.get(unit.firm_id, [])
        if start <= a["action_date"] <= end
        and (include_inspections or a["action_type"] != "inspection_oai")
        and in_s5_scope(a, spec, data)
    ]
    if not found:
        return SignalResult(False, n_alarms=0)
    first = min(a["action_date"] for a in found)
    available = min(a["available_date"] for a in found)
    return SignalResult(True, first, len(found), available)


def in_s5_scope(action: dict[str, Any], spec: Spec, data: Inputs) -> bool:
    """SA13 (D-024): only drug-quality warning letters and OAI inspections count."""
    if spec.s5_scope == "all":
        return True
    if spec.s5_scope == "drug_quality_letters_oai":
        if action["action_type"] == "inspection_oai":
            return True
        return action["action_type"] == "warning_letter" and (
            action.get("source_url") in data.drug_quality_letters
        )
    raise ValueError(f"unknown S5 scope {spec.s5_scope}")


def unit_signals(unit: BacktestUnit, spec: Spec, data: Inputs) -> dict[str, SignalResult]:
    """Every reported signal for one unit under one analysis."""
    results = {
        "S1": s1_result(unit, spec, data),
        "S2": s2_result(unit, spec, data),
        "S3": s3_result(unit, spec, data),
        "S4": s4_result(unit, spec, data),
        "S5": s5_result(unit, spec, data),
        "S3b": s3b_result(unit, spec, data),
        "S5_no_inspections": s5_result(unit, spec, data, include_inspections=False),
    }
    results["Any"] = composite(results, COMPONENTS)
    without = {**results, "S5": results["S5_no_inspections"]}
    results["Any_no_inspections"] = composite(without, COMPONENTS)
    return results


# --- Metrics ----------------------------------------------------------------------------------


def to_metric_units(
    units: list[BacktestUnit],
    signals: dict[str, dict[str, SignalResult]],
    keep_sets: set[str] | None,
) -> list[Unit]:
    out = []
    for unit in units:
        if keep_sets is not None and unit.matched_set not in keep_sets:
            continue
        out.append(
            Unit(
                unit.unit_id,
                unit.role,
                unit.matched_set,
                unit.cluster,
                unit.t0,
                signals[unit.unit_id],
            )
        )
    return out


def signal_metrics(
    units: list[Unit], signal: str, weeks: int, n_resamples: int, inferential: bool
) -> dict[str, Any]:
    """H_E, H_C, Delta (cluster bootstrap CI), permutation p, lead times, false alarms."""
    events, controls = metrics.split_roles(units)
    he, hc = metrics.hit_rate(events, signal), metrics.hit_rate(controls, signal)
    delta = (
        (he["value"] - hc["value"]) if he["value"] is not None and hc["value"] is not None else None
    )
    out: dict[str, Any] = {
        "events": he,
        "controls": hc,
        "delta": delta,
        "insufficient_data": {
            "events": sum(1 for u in events if _fired(u, signal) is None),
            "controls": sum(1 for u in controls if _fired(u, signal) is None),
        },
        "lead_time_data_date": metrics.lead_time_summary(events, signal, n_resamples),
        "lead_time_availability_adjusted": metrics.lead_time_summary(
            events, signal, n_resamples, use_available=True
        ),
        "false_alarms_per_control_product_year": metrics.false_alarms_per_product_year(
            controls, signal, weeks
        ),
        "alarms_per_control": metrics.alarms_per_control(controls, signal, weeks),
    }
    if inferential and controls:
        out["delta_ci95"] = metrics.cluster_bootstrap_delta(units, signal, n_resamples)
        out["permutation_p"] = metrics.permutation_p(units, signal, n_resamples)
    return out


def _fired(unit: Unit, signal: str) -> bool | None:
    return unit.results.get(signal, SignalResult(None)).fired


def evaluate(
    spec: Spec,
    units: list[Unit],
    n_resamples: int = metrics.N_RESAMPLES,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """All metrics of one analysis (Section 7 and 8)."""
    weeks = spec.windows.detection_weeks
    has_controls = any(u.role == "control" for u in units)
    per_signal: dict[str, Any] = {}
    for signal in REPORTED_SIGNALS:
        if progress:
            progress(f"{spec.analysis_id}: {signal}")
        per_signal[signal] = signal_metrics(
            units, signal, weeks, n_resamples, inferential=has_controls
        )
    events, controls = metrics.split_roles(units)
    composite_ = per_signal["Any"]
    n_events = int(composite_["events"]["n"])
    result: dict[str, Any] = {
        "analysis_id": spec.analysis_id,
        "required_by": spec.required_by,
        "description": spec.description,
        "exploratory": spec.exploratory,
        "matched_sets": len({u.matched_set for u in units}),
        "events": len(events),
        "controls": len(controls),
        "assessable_events_composite": n_events,
        "assessable_controls_composite": int(composite_["controls"]["n"]),
        "signals": per_signal,
    }
    if has_controls:
        holm_input = {
            s: per_signal[s]["permutation_p"]
            for s in COMPONENTS
            if per_signal[s].get("permutation_p") is not None
        }
        result["holm_adjusted_p"] = metrics.holm(holm_input) if holm_input else {}
        result["decision"] = metrics.decision(
            composite_.get("delta_ci95"), composite_.get("permutation_p"), n_events
        )
        result["decision_without_inspections"] = metrics.decision(
            per_signal["Any_no_inspections"].get("delta_ci95"),
            per_signal["Any_no_inspections"].get("permutation_p"),
            int(per_signal["Any_no_inspections"]["events"]["n"]),
        )
        control_rate = composite_["controls"]["value"]
        result["minimum_detectable_delta"] = (
            metrics.minimum_detectable_delta(
                n_events, int(composite_["controls"]["n"]), float(control_rate)
            )
            if control_rate is not None
            else None
        )
        result["informative_signals"] = sorted(
            s for s, p in result["holm_adjusted_p"].items() if p < 0.05
        )
    return result


def conclusions(result: dict[str, Any]) -> dict[str, Any]:
    """The conclusions compared across analyses: decision, direction and informative signals."""
    composite_ = result["signals"]["Any"]
    delta = composite_["delta"]
    return {
        "decision": result.get("decision"),
        "decision_without_inspections": result.get("decision_without_inspections"),
        "delta_sign": None
        if delta is None
        else ("positive" if delta > 0 else "negative" if delta < 0 else "zero"),
        "informative_signals": result.get("informative_signals"),
    }


def conclusion_changes(primary: dict[str, Any], other: dict[str, Any]) -> dict[str, Any]:
    """Which conclusions differ from the primary analysis."""
    a, b = conclusions(primary), conclusions(other)
    changed = {k: {"primary": a[k], "this_analysis": b[k]} for k in a if a[k] != b[k]}
    return {"any_change": bool(changed), "changed": changed}


def unit_level_changes(
    units: list[BacktestUnit],
    first: dict[str, dict[str, SignalResult]],
    second: dict[str, dict[str, SignalResult]],
    keep: set[str] | None,
    signals: tuple[str, ...] = ("S1", "S2", "S3", "Any"),
) -> dict[str, Any]:
    """Per-unit differences between two analyses on the same units (SA11, SA12, D-012/D-015):
    fired or not, and first signal date."""
    changed_fired: dict[str, int] = defaultdict(int)
    changed_date: dict[str, int] = defaultdict(int)
    examples: list[dict[str, Any]] = []
    compared = 0
    for unit in units:
        if keep is not None and unit.unit_id not in keep:
            continue
        compared += 1
        for signal in signals:
            x, y = first[unit.unit_id][signal], second[unit.unit_id][signal]
            if x.fired != y.fired:
                changed_fired[signal] += 1
                if len(examples) < 50:
                    examples.append(
                        {"unit_id": unit.unit_id, "signal": signal, "fired": [x.fired, y.fired]}
                    )
            elif x.fired and x.first_date != y.first_date:
                changed_date[signal] += 1
    return {
        "units_compared": compared,
        "fired_changed": dict(changed_fired),
        "first_date_changed": dict(changed_date),
        "examples": examples,
    }
