"""Backtest pipeline on synthetic inputs only (no warehouse, no real outcome data)."""

from __future__ import annotations

import datetime as dt
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from switchback.backtest import analysis, design, metrics, plan, run, timelines, units, warehouse
from switchback.backtest.analysis import Inputs
from switchback.backtest.design import PRIMARY, Windows
from switchback.backtest.outcomes import SignalResult, Unit
from switchback.backtest.units import BacktestUnit

T0 = dt.date(2020, 6, 1)


def unit(
    unit_id: str = "E1",
    role: str = "event",
    firm: str = "F1",
    t0: dt.date = T0,
    matched: str | None = None,
    s5: bool = True,
) -> BacktestUnit:
    return BacktestUnit(
        unit_id, role, matched or unit_id, "F1", t0, firm, firm, "I1", "Ing", "TABLET_IR", s5
    )


def empty_inputs() -> Inputs:
    return Inputs({}, {}, set(), {}, set(), {})


def flat(level: int, start: int = -104, end: int = -1) -> dict[int, int]:
    return {w: level for w in range(start, end + 1)}


# --- Design and registry ----------------------------------------------------------------------


def test_every_registered_analysis_has_a_spec_or_a_reason() -> None:
    mapped = {a.analysis_id: a.computed_by for a in plan.ANALYSES}
    for analysis_id, target in mapped.items():
        assert target, analysis_id
        for spec_id in target.split(","):
            spec_id = spec_id.strip()
            assert (
                spec_id in design.SPECS_BY_ID
                or spec_id in design.NOT_COMPUTABLE
                or spec_id.startswith("primary:")
            ), (analysis_id, spec_id)


def test_spec_ids_unique_and_primary_not_exploratory() -> None:
    ids = [s.analysis_id for s in design.ALL_SPECS]
    assert len(ids) == len(set(ids))
    assert not design.PRIMARY.exploratory
    assert all(s.exploratory for s in design.SENSITIVITY)


def test_windows_blocks_and_quarters() -> None:
    assert design.PRIMARY_WINDOWS.blocks() == [(-52, -40), (-39, -27), (-26, -14), (-13, -1)]
    assert design.W26.blocks() == [(-26, -14), (-13, -1)]
    assert len(design.W104.blocks()) == 8
    assert design.PRIMARY_WINDOWS.baseline_quarters() == (-8, -5)
    assert design.PRIMARY_WINDOWS.detection_quarters() == (-4, -1)
    assert design.W104.baseline_quarters() == (-12, -9)
    assert design.W104.detection_quarters() == (-8, -1)
    assert design.W26.detection_quarters() == (-2, -1)


# --- Units ------------------------------------------------------------------------------------


def _event(key: str, firm: str = "F1", t0: str = "2020-06-01") -> dict[str, Any]:
    return {
        "event_key": key,
        "firm_id": firm,
        "firm_name": "Firm",
        "recall_set": "recovered",
        "t0": t0,
        "first_report_date": "2020-07-15",
        "ingredient_rxcui": "I1",
        "ingredient_name": "Ing",
        "dose_form_family": "TABLET_IR",
        "s5_assessable": True,
        "primary_reason_category": "dissolution",
        "reason_categories": ["dissolution"],
    }


def _sdud(firm: str | None, q: int, used: bool = True) -> dict[str, Any]:
    return {
        "firm_key": firm or "L123",
        "firm_id": firm,
        "ingredient_rxcui": "I1",
        "family": "TABLET_IR",
        "quarter_index": q,
        "used": used,
        "units_reimbursed": 10.0,
        "market_units": 100.0,
        "share": 0.1,
    }


def test_controls_exclude_own_firm_unresolved_and_recent_actions() -> None:
    q0 = units.quarter_index(T0)
    sdud = [
        _sdud("F1", q0 - 1),
        _sdud("F2", q0 - 2),
        _sdud("F3", q0 - 3),
        _sdud(None, q0 - 1),
        _sdud("F4", q0 - 6),
        _sdud("F5", q0 - 1, used=False),
    ]
    exclusions = [{"firm_id": "F3", "action_type": "warning_letter", "action_date": "2020-01-01"}]
    built = units.build_units([_event("E1")], sdud, exclusions)
    controls = [u.firm_id for u in built if u.role == "control"]
    assert controls == [
        "F2"
    ]  # F1 own, F3 letter in window, None unresolved, F4 too early, F5 unused
    assert all(u.t0 == T0 for u in built)


def test_controls_are_seeded_and_capped_at_three() -> None:
    q0 = units.quarter_index(T0)
    sdud = [_sdud(f"F{i}", q0 - 1) for i in range(2, 12)]
    first = units.build_units([_event("E1")], sdud, [])
    second = units.build_units([_event("E1")], sdud, [])
    assert [u.unit_id for u in first] == [u.unit_id for u in second]
    assert sum(u.role == "control" for u in first) == 3


def test_report_date_index_moves_t0() -> None:
    built = units.build_units([_event("E1")], [], [], which_index="report_date")
    assert built[0].t0 == dt.date(2020, 7, 15)


def test_sham_date_is_clean_deterministic_and_early_enough() -> None:
    letters = [dt.date(2016, 3, 1)]
    day = units.sham_date(0, T0, letters)
    assert day is not None and day == units.sham_date(0, T0, letters)
    assert day <= T0 - dt.timedelta(weeks=104)
    assert day >= units.FAERS_START + dt.timedelta(weeks=104)
    window = (day - dt.timedelta(weeks=52), day + dt.timedelta(weeks=12))
    assert not any(window[0] <= d <= window[1] for d in letters)
    assert units.sham_date(0, dt.date(2006, 1, 1), []) is None


def test_subset_filter() -> None:
    flags = {
        "A": {
            "too_long_ingredient": True,
            "too_long_series": False,
            "publicity": False,
            "patient_perceptible": True,
        },
        "B": {
            "too_long_ingredient": False,
            "too_long_series": False,
            "publicity": True,
            "patient_perceptible": False,
        },
    }
    assert units.subset_filter("all", flags) is None
    assert units.subset_filter("without_too_long_ingredients", flags) == {"B"}
    assert units.subset_filter("without_publicity", flags) == {"A"}
    assert units.subset_filter("patient_perceptible", flags) == {"A"}
    assert units.subset_filter("other_reasons", flags) == {"B"}


# --- Signals ----------------------------------------------------------------------------------


def test_faers_assessability_needs_five_reports_and_answerable_series() -> None:
    data = empty_inputs()
    u = unit()
    data.weekly[("E1", "firm_unique", "all")] = {-60: 2, -10: 2}
    assert not analysis.faers_assessable(u, PRIMARY, data)
    data.weekly[("E1", "firm_unique", "all")][-5] = 1
    assert analysis.faers_assessable(u, PRIMARY, data)
    data.too_long.add(("F1", "I1", "all"))
    assert not analysis.faers_assessable(u, PRIMARY, data)
    per_name = design.SPECS_BY_ID["sa12_per_name"]
    data.weekly[("E1", "name_unique", "all")] = {-60: 5}
    assert analysis.faers_assessable(u, per_name, data)  # too-long applies to firm level only


def test_s3_fires_on_a_planted_rise_and_not_on_a_flat_series() -> None:
    data = empty_inputs()
    data.weekly[("E1", "firm_unique", "all")] = flat(2)
    assert analysis.s3_result(unit(), PRIMARY, data).fired is False
    rising = flat(2)
    for w in range(-20, -10):
        rising[w] = 12
    data.weekly[("E1", "firm_unique", "all")] = rising
    result = analysis.s3_result(unit(), PRIMARY, data)
    assert result.fired and result.first_date is not None
    assert result.first_date < T0 and result.available is not None
    assert result.available > result.first_date


def test_s3b_maxsprt_fires_on_planted_rise() -> None:
    data = empty_inputs()
    rising = flat(1)
    for w in range(-30, -1):
        rising[w] = 6
    data.weekly[("E1", "firm_unique", "all")] = rising
    assert analysis.s3b_result(unit(), PRIMARY, data).fired


def test_s2_ic_uses_other_firms_of_the_ingredient() -> None:
    data = empty_inputs()
    own_all = flat(3)
    own_quality = {w: 0 for w in range(-104, 0)}
    for w in range(-13, 0):
        own_quality[w] = 2
    data.weekly[("E1", "firm_unique", "all")] = own_all
    data.weekly[("E1", "firm_unique", "quality")] = own_quality
    t0 = T0.isoformat()
    data.ingredient_weekly[("I1", t0, "firm_unique", "all")] = {w: 50 for w in range(-104, 0)}
    data.ingredient_weekly[("I1", t0, "firm_unique", "quality")] = {
        w: own_quality.get(w, 0) + 1 for w in range(-104, 0)
    }
    tables = analysis.block_tables(unit(), PRIMARY, data)
    last = tables[-1][2]
    assert (last.a, last.b) == (26, 13)
    assert last.c == 13 and last.d == 50 * 13 - 39 - 13
    result = analysis.s2_result(unit(), PRIMARY, data)
    assert result.fired and result.first_date == analysis.week_end(T0, -1)


def test_s2_prr_and_mgps_variants() -> None:
    data = empty_inputs()
    data.weekly[("E1", "firm_unique", "all")] = flat(3)
    data.weekly[("E1", "firm_unique", "quality")] = {w: 2 for w in range(-13, 0)}
    t0 = T0.isoformat()
    data.ingredient_weekly[("I1", t0, "firm_unique", "all")] = {w: 50 for w in range(-104, 0)}
    data.ingredient_weekly[("I1", t0, "firm_unique", "quality")] = {w: 3 for w in range(-13, 0)}
    assert analysis.s2_result(unit(), design.SPECS_BY_ID["sa8_prr"], data).fired
    mgps_spec = design.SPECS_BY_ID["sa8_mgps"]
    assert analysis.s2_result(unit(), mgps_spec, data).fired is False  # no EB05 computed
    data.mgps_eb05[("E1", -13)] = (2.5, 26)
    assert analysis.s2_result(unit(), mgps_spec, data).fired
    assert not analysis.s2_result(unit(), design.SPECS_BY_ID["sa1_s2_mgps_eb05_3"], data).fired


def _market(data: Inputs, shares: dict[int, float | None]) -> None:
    q0 = units.quarter_index(T0)
    for q, share in shares.items():
        data.markets.add(("I1", "TABLET_IR", q0 + q))
        if share is not None:
            data.shares.setdefault(("F1", "I1", "TABLET_IR"), {})[q0 + q] = share


def test_s4_share_fall_missing_market_and_zero_share() -> None:
    data = empty_inputs()
    _market(data, {-8: 0.30, -7: 0.31, -6: 0.30, -5: 0.31, -4: 0.30, -3: 0.31, -2: 0.20, -1: 0.2})
    result = analysis.s4_result(unit(), PRIMARY, data)
    assert result.fired and result.n_alarms == 1
    assert result.first_date == analysis.quarter_end_of_index(units.quarter_index(T0) - 2)
    data2 = empty_inputs()
    _market(data2, {q: 0.3 for q in range(-8, 0) if q != -6})
    assert analysis.s4_result(unit(), PRIMARY, data2).fired is None  # market missing in -6
    data3 = empty_inputs()
    _market(data3, {-8: 0.3, -7: 0.3, -6: 0.31, -5: 0.3, -4: 0.3, -3: 0.3, -2: None, -1: 0.3})
    shares = analysis.relative_shares(unit(), PRIMARY.windows, data3)
    assert shares[-2] == 0.0  # market present, product absent: share 0
    assert analysis.s4_result(unit(), PRIMARY, data3).fired


def test_s5_window_inspections_and_assessability() -> None:
    data = empty_inputs()
    data.actions["F1"] = [
        {
            "action_type": "inspection_oai",
            "action_date": T0 - dt.timedelta(weeks=10),
            "available_date": T0 - dt.timedelta(weeks=10),
        },
        {
            "action_type": "warning_letter",
            "action_date": T0 - dt.timedelta(weeks=60),
            "available_date": T0 - dt.timedelta(weeks=58),
        },
        {"action_type": "warning_letter", "action_date": T0, "available_date": T0},
    ]
    assert analysis.s5_result(unit(), PRIMARY, data).fired
    assert analysis.s5_result(unit(), PRIMARY, data, include_inspections=False).fired is False
    assert analysis.s5_result(unit(s5=False), PRIMARY, data).fired is None


def test_s1_reads_detections_and_assessability() -> None:
    data = empty_inputs()
    key = analysis.s1_detect_key(PRIMARY)
    data.s1[key] = {"E1": [-5, -20]}
    data.s1_assessable[key] = {"E1", "C1"}
    result = analysis.s1_result(unit(), PRIMARY, data)
    assert result.fired and result.first_date == analysis.week_end(T0, -20)
    assert result.n_alarms == 2
    assert analysis.s1_result(unit("C1", "control"), PRIMARY, data).fired is False
    assert analysis.s1_result(unit("X"), PRIMARY, data).fired is None


def test_composites_take_earliest_date_and_drop_inspections() -> None:
    data = empty_inputs()
    key = analysis.s1_detect_key(PRIMARY)
    data.s1[key], data.s1_assessable[key] = {}, set()
    data.actions["F1"] = [
        {
            "action_type": "inspection_oai",
            "action_date": T0 - dt.timedelta(weeks=3),
            "available_date": T0 - dt.timedelta(weeks=3),
        }
    ]
    signals = analysis.unit_signals(unit(), PRIMARY, data)
    assert signals["Any"].fired and signals["Any"].first_date == T0 - dt.timedelta(weeks=3)
    assert signals["Any_no_inspections"].fired is False


def test_dedup_counting_only_for_per_name_series() -> None:
    bad = replace(PRIMARY, counting="latest_version_dedup")
    with pytest.raises(ValueError):
        analysis.attribution_name(bad)
    assert (
        analysis.attribution_name(design.SPECS_BY_ID["sa11_dedup_counting"]) == "name_unique_dedup"
    )


# --- End to end on a synthetic matched design -------------------------------------------------


def synthetic_study(
    effect: bool, n_events: int = 60, seed: int = 1
) -> tuple[list[BacktestUnit], Inputs]:
    """Events and 3 controls each; with ``effect`` the events' S5 fires far more often."""
    rng = np.random.default_rng(seed)
    data = empty_inputs()
    key = analysis.s1_detect_key(PRIMARY)
    data.s1[key], data.s1_assessable[key] = {}, set()
    built: list[BacktestUnit] = []
    for i in range(n_events):
        event = BacktestUnit(
            f"E{i}",
            "event",
            f"E{i}",
            f"G{i % 20}",  # 20 bootstrap clusters
            T0,
            f"F{i}",  # one firm per event, so firm-level actions are not shared
            f"F{i}",
            "I1",
            "Ing",
            "TABLET_IR",
            True,
        )
        built.append(event)
        for j in range(3):
            firm = f"C{i}_{j}"
            built.append(
                BacktestUnit(
                    f"E{i}|control|{firm}",
                    "control",
                    f"E{i}",
                    event.cluster,
                    T0,
                    firm,
                    firm,
                    "I1",
                    "Ing",
                    "TABLET_IR",
                    True,
                )
            )
    for u in built:
        p = (0.6 if u.role == "event" else 0.1) if effect else 0.2
        if rng.random() < p:
            data.actions.setdefault(u.firm_id or "", []).append(
                {
                    "action_type": "warning_letter",
                    "action_date": T0 - dt.timedelta(weeks=8),
                    "available_date": T0 - dt.timedelta(weeks=7),
                }
            )
    return built, data


@pytest.mark.parametrize(
    ("effect", "expected"), [(True, "early signal present"), (False, "no detectable early signal")]
)
def test_evaluate_reaches_the_planted_decision(effect: bool, expected: str) -> None:
    built, data = synthetic_study(effect)
    table = {u.unit_id: analysis.unit_signals(u, PRIMARY, data) for u in built}
    result = analysis.evaluate(PRIMARY, analysis.to_metric_units(built, table, None), 2000)
    assert result["decision"] == expected
    assert result["signals"]["S5"]["lead_time_data_date"]["median_weeks"] == pytest.approx(
        8.0, abs=1
    )
    assert result["signals"]["S5"]["lead_time_availability_adjusted"][
        "median_weeks"
    ] == pytest.approx(7.0, abs=1)
    assert result["signals"]["S1"]["insufficient_data"]["events"] == 60
    changes = analysis.conclusion_changes(result, result)
    assert changes == {"any_change": False, "changed": {}}


def test_subset_keeps_whole_matched_sets() -> None:
    built, data = synthetic_study(True, n_events=10)
    table = {u.unit_id: analysis.unit_signals(u, PRIMARY, data) for u in built}
    kept = analysis.to_metric_units(built, table, {"E1", "E2"})
    assert {u.matched_set for u in kept} == {"E1", "E2"} and len(kept) == 8


# --- Vectorized inference against the reference loops -----------------------------------------


def _loop_bootstrap(units_: list[Unit], signal: str, n: int, seed: int) -> list[float]:
    by_cluster: dict[str, list[Unit]] = defaultdict(list)
    for u in units_:
        by_cluster[u.cluster].append(u)
    clusters = sorted(by_cluster)
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(n):
        picked = rng.integers(0, len(clusters), size=len(clusters))
        sample = [u for i in picked for u in by_cluster[clusters[i]]]
        ev, co = metrics.split_roles(sample)
        he, hc = metrics.hit_rate(ev, signal)["value"], metrics.hit_rate(co, signal)["value"]
        if he is not None and hc is not None:
            draws.append(he - hc)
    return [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]


def test_vectorized_bootstrap_matches_loop_reference() -> None:
    built, data = synthetic_study(True)
    table = {u.unit_id: analysis.unit_signals(u, PRIMARY, data) for u in built}
    metric_units = analysis.to_metric_units(built, table, None)
    fast = metrics.cluster_bootstrap_delta(metric_units, "S5", 3000)
    slow = _loop_bootstrap(metric_units, "S5", 3000, metrics.SEED)
    assert fast is not None
    assert fast == pytest.approx(slow, abs=0.03)


def test_permutation_p_exact_on_a_tiny_design() -> None:
    # Three sets of (event, control); every event fires and no control does, so Delta = 1.
    # Under relabeling, |Delta| = 1 only when all three labels fall on the firing members or
    # all on the others: 2 of 8 equally likely labelings, exact p = 0.25.
    units_ = []
    for name in "ABC":
        units_.append(Unit(f"E{name}", "event", name, name, T0, {"S": SignalResult(True)}))
        units_.append(Unit(f"C{name}", "control", name, name, T0, {"S": SignalResult(False)}))
    p = metrics.permutation_p(units_, "S", 20000)
    assert p == pytest.approx(0.25, abs=0.015)


# --- Helpers ----------------------------------------------------------------------------------


def test_surge_rule() -> None:
    windows = design.PRIMARY_WINDOWS
    quiet = {w: 10 for w in range(-104, 0)}
    assert not run.surge(quiet, windows)
    spiky = dict(quiet)
    for w in range(-30, -26):
        spiky[w] = 31
    assert run.surge(spiky, windows)
    edge = dict(quiet)
    for w in range(-30, -26):
        edge[w] = 30
    assert not run.surge(edge, windows)  # exactly 3x is not "exceeds"


def test_cached_query_reuses_identical_sql_only(tmp_path: Path) -> None:
    calls: list[str] = []

    def fake(sql: str) -> list[dict[str, Any]]:
        calls.append(sql)
        return [{"x": 1, "d": dt.date(2020, 1, 1)}]

    first = warehouse.cached_query("q", "SELECT 1", fake, tmp_path)
    again = warehouse.cached_query("q", "SELECT 1", fake, tmp_path)
    changed = warehouse.cached_query("q", "SELECT 2", fake, tmp_path)
    assert calls == ["SELECT 1", "SELECT 2"]
    assert first == [{"x": 1, "d": dt.date(2020, 1, 1)}] or first[0]["x"] == 1
    assert again == [{"x": 1, "d": "2020-01-01"}] and changed[0]["x"] == 1


def test_sql_builders_reject_unsafe_names() -> None:
    with pytest.raises(ValueError):
        warehouse.weekly_sql("proj", "x`; DROP")
    sql = warehouse.weekly_sql("proj", "proj.sb_backtest.units_x")
    assert "FLOOR(DATE_DIFF(d.receive_date, u.t0, DAY) / 7)" in sql
    assert "INTERVAL -1092 DAY" in sql and "INTERVAL 90 DAY" in sql


def test_timeline_svg_is_well_formed() -> None:
    signals = {"S1": SignalResult(True, T0 - dt.timedelta(weeks=5)), "S2": SignalResult(None)}
    svg = timelines.render(
        {"firm_name": "A & B <Labs>", "ingredient_name": "Ing", "family": "TABLET_IR"},
        T0,
        {-10: 3, -4: 7},
        {-2: 0.3, -1: 0.2},
        signals,
        [{"action_date": T0 - dt.timedelta(weeks=20)}],
    )
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert "for review" in svg and "&amp; B &lt;Labs&gt;" in svg


def test_windows_type_is_frozen() -> None:
    with pytest.raises(AttributeError):
        Windows((-1, -1), (-1, -1)).baseline = (0, 0)  # type: ignore[misc]


def test_as_date_accepts_timestamps_and_cached_text() -> None:
    stamp = dt.datetime(2020, 5, 25, tzinfo=dt.UTC)
    assert units.as_date(stamp) == dt.date(2020, 5, 25)
    assert units.as_date(stamp.isoformat()) == dt.date(2020, 5, 25)
    assert units.as_date("2020-05-25") == dt.date(2020, 5, 25)
    assert units.as_date(dt.date(2020, 5, 25)) == dt.date(2020, 5, 25)


def test_assemble_and_write_all_on_a_synthetic_run(tmp_path: Path) -> None:
    """Every analysis, the sham comparison, the result files and the timelines, end to end."""
    built, data = synthetic_study(True, n_events=12)
    for u in built:
        u.event = {"event_key": u.unit_id, "firm_name": "Synthetic", "reason_categories": []}
    sham = [replace(u, unit_id=f"{u.unit_id}|sham") for u in built if u.role == "event"]
    builds = {b: built for b in {s.unit_build for s in design.ALL_SPECS} if not b[2]}
    builds[("recovered", "t0", True)] = sham
    signals: dict[str, Any] = {}
    results: dict[str, Any] = {}
    for spec in design.ALL_SPECS:
        key = analysis.s1_detect_key(spec)
        data.s1.setdefault(key, {})
        data.s1_assessable.setdefault(key, set())
        table = {u.unit_id: analysis.unit_signals(u, spec, data) for u in builds[spec.unit_build]}
        signals[spec.analysis_id] = table
        metric_units = analysis.to_metric_units(builds[spec.unit_build], table, None)
        results[spec.analysis_id] = analysis.evaluate(spec, metric_units, 200)
    flags = {
        f"E{i}": {
            "too_long_ingredient": False,
            "too_long_series": False,
            "publicity": False,
            "patient_perceptible": True,
            "s5_resolved": i != 0,
        }
        for i in range(12)
    }
    static = {
        "bulk_pairs": [{"firm_id": "F1", "ingredient_rxcui": "I1"}],
        "drug_quality_letters": [{"letter_url": "https://fda.example/cgmp"}],
    }
    payload = run.assemble(builds, signals, results, flags, static, set(), 0, {}, {})
    assert (
        payload["required"]["insufficient_data"]["events_without_any_firm_level_faers_series"] == 12
    )
    assert len(payload["sensitivity"]) == len(design.SENSITIVITY)
    d025 = payload["required"]
    assert d025["sa13_s5_drug_quality_letters_oai"]["drug_quality_letters"] == 1
    assert d025["sa14_resolved_event_firms"]["events_with_resolved_firm"] == 11
    sham_row = next(r for r in payload["sensitivity"] if r["analysis_id"] == "sa9_sham_dates")
    assert sham_row["comparison"]["Any"]["events_assessable_at_both"] == 12
    inputs = {b: data for b in builds}
    run.write_all(payload, builds, signals, inputs, static, tmp_path)
    for name in ("primary.json", "sensitivity.json", "units_primary.json", "COMPLETE"):
        assert (tmp_path / name).exists(), name
    assert len(list((tmp_path / "timelines").glob("*.svg"))) == 12


# --- D-024 (S1 reuse, MaxSPRT speed) and D-025 (SA13, SA14) -------------------------------------

SA13 = design.SPECS_BY_ID["sa13_s5_drug_quality_letters_oai"]
SA14 = design.SPECS_BY_ID["sa14_resolved_event_firms"]


def test_d025_specs_are_registered_exploratory_sensitivity_analyses() -> None:
    assert SA13 in design.SENSITIVITY and SA14 in design.SENSITIVITY
    assert SA13.exploratory and SA14.exploratory
    assert PRIMARY.s5_scope == "all" and SA13.s5_scope == "drug_quality_letters_oai"
    assert SA14.subset == "resolved_event_firm"
    mapped = {a.analysis_id for a in plan.ANALYSES}
    assert {"sa13_s5_drug_quality_letters_oai", "sa14_resolved_event_firms"} <= mapped


def test_sa13_counts_only_drug_quality_letters_and_oai() -> None:
    data = empty_inputs()
    week = T0 - dt.timedelta(weeks=20)
    letter = {"action_type": "warning_letter", "action_date": week, "available_date": week}
    data.actions["F1"] = [
        {**letter, "source_url": "https://fda.example/other-letter"},
        {"action_type": "import_alert", "action_date": week, "available_date": week},
    ]
    assert analysis.s5_result(unit(), PRIMARY, data).fired
    assert analysis.s5_result(unit(), SA13, data).fired is False
    data.drug_quality_letters = {"https://fda.example/cgmp-letter"}
    data.actions["F1"].append({**letter, "source_url": "https://fda.example/cgmp-letter"})
    result = analysis.s5_result(unit(), SA13, data)
    assert result.fired and result.n_alarms == 1
    oai = {"action_type": "inspection_oai", "action_date": week, "available_date": week}
    data.actions["F1"] = [oai]
    assert analysis.s5_result(unit(), SA13, data).fired
    assert analysis.s5_result(unit(), SA13, data, include_inspections=False).fired is False
    assert analysis.s5_result(unit(s5=False), SA13, data).fired is None


def test_sa13_letter_without_url_never_matches() -> None:
    data = empty_inputs()
    data.drug_quality_letters = {"https://fda.example/cgmp-letter"}
    week = T0 - dt.timedelta(weeks=5)
    data.actions["F1"] = [
        {"action_type": "warning_letter", "action_date": week, "available_date": week}
    ]
    assert analysis.s5_result(unit(), SA13, data).fired is False
    assert "letter_url IS NOT NULL" in warehouse.DRUG_QUALITY_LETTERS_SQL


def test_sa14_subset_keeps_resolved_event_firms() -> None:
    flags = {"A": {"s5_resolved": True}, "B": {"s5_resolved": False}}
    assert units.subset_filter("resolved_event_firm", flags) == {"A"}


def test_is_cached_matches_identical_sql_only(tmp_path: Path) -> None:
    warehouse.cached_query("q", "SELECT 1", lambda _: [{"x": 1}], tmp_path)
    assert warehouse.is_cached("q", "SELECT 1", tmp_path)
    assert not warehouse.is_cached("q", "SELECT 2", tmp_path)
    assert not warehouse.is_cached("missing", "SELECT 1", tmp_path)


class _NoQueryClient:
    project = "demo-project"


def _seed_s1_cache(tmp_path: Path, data: Inputs) -> tuple[Any, list[dict[str, Any]]]:
    """Write the upload and detection cache that an earlier run would have left."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    from switchback.backtest import bq_steps
    from switchback.signals import arima

    tag = bq_steps.short_hash(PRIMARY.s1_model_key)
    rows = bq_steps.series_rows([unit()], PRIMARY, data, {"E1"})
    path = tmp_path / "uploads" / f"s1_series_{tag}.parquet"
    path.parent.mkdir(parents=True)
    pq.write_table(pa.Table.from_pylist(rows, schema=bq_steps.SERIES_SCHEMA), path)
    model = f"demo-project.{warehouse.SCRATCH_DATASET}.s1_model_{tag}"
    series = f"demo-project.{warehouse.SCRATCH_DATASET}.s1_series_{tag}"
    sql = arima.detect_sql(model, series, PRIMARY.s1_threshold, PRIMARY.windows.detection)
    week = dt.datetime.combine(T0 - dt.timedelta(weeks=3), dt.time())
    detections = [{"series_key": "E1", "week_start": week}]
    key = analysis.s1_detect_key(PRIMARY)
    warehouse.cached_query(
        f"s1_detect_{bq_steps.short_hash(key)}", sql, lambda _: detections, tmp_path
    )
    return key, rows


def test_s1_reuses_cached_detections_without_training(tmp_path: Path) -> None:
    from switchback.backtest import bq_steps

    data = empty_inputs()
    data.weekly[("E1", "firm_unique", "all")] = flat(1)
    key, _ = _seed_s1_cache(tmp_path, data)

    def no_query(sql: str) -> list[dict[str, Any]]:
        raise AssertionError("no query expected when series and detections are cached")

    bq_steps.run_s1(_NoQueryClient(), [unit()], [PRIMARY], data, no_query, print, tmp_path)
    assert data.s1[key] == {"E1": [-3]}
    assert data.s1_assessable[key] == {"E1"}


def test_s1_does_not_reuse_when_the_series_changed(tmp_path: Path) -> None:
    from switchback.backtest import bq_steps

    data = empty_inputs()
    data.weekly[("E1", "firm_unique", "all")] = flat(1)
    _seed_s1_cache(tmp_path, data)
    data.weekly[("E1", "firm_unique", "all")] = flat(2)
    rows = bq_steps.series_rows([unit()], PRIMARY, data, {"E1"})
    tag = bq_steps.short_hash(PRIMARY.s1_model_key)
    assert not bq_steps.same_upload(rows, bq_steps.SERIES_SCHEMA, f"s1_series_{tag}", tmp_path)


def _reference_type_one_error(cv: float, horizon: float, min_events: int = 1) -> float:
    """The analysis-v1 implementation (pure-Python loop), kept as the D-024 reference."""
    import math

    from scipy.stats import poisson

    from switchback.signals import maxsprt

    times: list[tuple[float, int]] = []
    k = min_events
    while True:
        a = maxsprt.boundary(k, cv)
        if a > horizon:
            times.append((horizon, k))
            break
        if a > 0:
            times.append((a, k))
        k += 1
    dist = [1.0]
    t_prev = 0.0
    for t, limit in times:
        new = [0.0] * limit
        for n_prev, p in enumerate(dist):
            if p == 0.0:
                continue
            for j in range(limit - n_prev):
                new[n_prev + j] += p * poisson.pmf(j, t - t_prev)
        dist = new
        t_prev = t
    assert not math.isnan(sum(dist))
    return 1.0 - sum(dist)


@pytest.mark.parametrize("horizon", [1.0, 5.2, 12.7, 30.0])
@pytest.mark.parametrize("cv", [2.0, 3.0, 4.5])
def test_maxsprt_vectorized_matches_the_analysis_v1_loop(horizon: float, cv: float) -> None:
    from switchback.signals import maxsprt

    assert maxsprt.type_one_error(cv, horizon) == pytest.approx(
        _reference_type_one_error(cv, horizon), abs=1e-12
    )
