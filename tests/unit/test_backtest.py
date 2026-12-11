"""Phase 5 metrics, composite, controls and the analysis registry, on synthetic fixtures only."""

from __future__ import annotations

import datetime as dt
import math

import pytest
from scipy.stats import norm

from switchback.backtest import controls, metrics, plan
from switchback.backtest.outcomes import (
    SignalResult,
    Unit,
    composite,
    faers_assessable,
    insufficient_counts,
)

T0 = dt.date(2020, 6, 15)
D1 = T0 - dt.timedelta(weeks=20)
D2 = T0 - dt.timedelta(weeks=8)


def _units(n_sets: int, event_fires: bool, control_fires: bool, n_controls: int = 3) -> list[Unit]:
    units = []
    for i in range(n_sets):
        firm = f"firm{i % 7}"
        units.append(
            Unit(
                f"e{i}",
                "event",
                f"e{i}",
                firm,
                T0,
                {"S": SignalResult(event_fires, D1 if event_fires else None)},
            )
        )
        for j in range(n_controls):
            units.append(
                Unit(
                    f"e{i}c{j}",
                    "control",
                    f"e{i}",
                    firm,
                    T0,
                    {"S": SignalResult(control_fires, D2 if control_fires else None)},
                )
            )
    return units


# --- outcomes ------------------------------------------------------------------------------


def test_composite_and_assessability() -> None:
    results = {"S1": SignalResult(None), "S2": SignalResult(False),
               "S3": SignalResult(True, D2), "S5": SignalResult(True, D1)}  # fmt: skip
    assert composite(results) == SignalResult(True, D1)
    assert composite(results, ("S1", "S2", "S3")) == SignalResult(True, D2)
    assert composite(results, ("S1", "S2")) == SignalResult(False, None)
    assert composite({"S1": SignalResult(None)}) == SignalResult(None)
    assert faers_assessable(5) and not faers_assessable(4)


def test_insufficient_counts() -> None:
    units = _units(2, True, False)
    units[0].results["S"] = SignalResult(None)
    assert insufficient_counts(units, ("S", "S9")) == {"S": 1, "S9": len(units)}


# --- metrics -------------------------------------------------------------------------------


def test_hit_rate_wilson() -> None:
    events, ctrls = metrics.split_roles(_units(10, True, False))
    rate = metrics.hit_rate(events, "S")
    assert (rate["hits"], rate["n"], rate["value"]) == (10, 10, 1.0)
    assert rate["ci95"][0] == pytest.approx(0.7225, abs=1e-3)  # Wilson lower bound for 10/10
    assert metrics.hit_rate(ctrls, "S")["value"] == 0.0
    assert metrics.hit_rate([], "S")["value"] is None


def test_bootstrap_perfect_separation_and_determinism() -> None:
    units = _units(25, True, False)
    assert metrics.cluster_bootstrap_delta(units, "S", n=200) == [1.0, 1.0]
    mixed = _units(10, True, False) + _units(10, False, False)
    mixed = [Unit(u.unit_id + str(k), u.role, u.matched_set + str(k), u.cluster, u.t0, u.results)
             for k, u in enumerate(mixed)]  # fmt: skip
    first = metrics.cluster_bootstrap_delta(mixed, "S", n=300)
    assert first == metrics.cluster_bootstrap_delta(mixed, "S", n=300)
    assert first is not None and first[0] <= 0.5 <= first[1]


def test_permutation_p() -> None:
    separated = _units(30, True, False)
    assert metrics.permutation_p(separated, "S", n=999) == pytest.approx(1 / 1000)
    null = _units(30, True, True)
    assert metrics.permutation_p(null, "S", n=999) == 1.0


def test_holm() -> None:
    adjusted = metrics.holm({"a": 0.01, "b": 0.04, "c": 0.03})
    assert adjusted == pytest.approx({"a": 0.03, "c": 0.06, "b": 0.06})
    assert metrics.holm({"x": 0.6, "y": 0.9}) == {"x": 1.0, "y": 1.0}


def test_lead_time_and_availability() -> None:
    assert metrics.lead_weeks(T0, D1) == 20
    assert metrics.quarter_end(dt.date(2024, 2, 10)) == dt.date(2024, 3, 31)
    assert metrics.quarter_end(dt.date(2024, 12, 1)) == dt.date(2024, 12, 31)
    assert metrics.available_date(dt.date(2024, 2, 10), "faers") == dt.date(2024, 6, 30)
    assert metrics.available_date(dt.date(2024, 2, 10), "sdud") == dt.date(2024, 9, 29)
    assert metrics.available_date(D1, "regulatory") == D1
    assert metrics.available_date(D1, "regulatory", posted=D2) == D2
    with pytest.raises(ValueError, match="unknown source"):
        metrics.available_date(D1, "twitter")
    events, _ = metrics.split_roles(_units(9, True, False))
    summary = metrics.lead_time_summary(events, "S", n=100)
    assert summary["n"] == 9 and summary["median_weeks"] == 20 and summary["ci95"] == [20, 20]


def test_false_alarms_per_product_year() -> None:
    _, ctrls = metrics.split_roles(_units(4, True, False, n_controls=5))  # 20 controls
    for unit in ctrls[:2]:
        unit.results["S"] = SignalResult(True, D2)
    expected = 2 / (20 * 52 / metrics.WEEKS_PER_YEAR)
    assert metrics.false_alarms_per_product_year(ctrls, "S") == pytest.approx(expected)
    assert metrics.false_alarms_per_product_year([], "S") is None


def test_minimum_detectable_delta_has_80_percent_power() -> None:
    n_e, n_c, p0 = 100, 300, 0.10
    delta = metrics.minimum_detectable_delta(n_e, n_c, p0)
    assert delta is not None and 0 < delta < 0.3
    p1 = p0 + delta
    pooled = (n_e * p1 + n_c * p0) / (n_e + n_c)
    null_sd = math.sqrt(pooled * (1 - pooled) * (1 / n_e + 1 / n_c))
    alt_sd = math.sqrt(p1 * (1 - p1) / n_e + p0 * (1 - p0) / n_c)
    power = norm.cdf((delta - norm.ppf(0.975) * null_sd) / alt_sd)
    assert power == pytest.approx(0.80, abs=1e-6)
    larger = metrics.minimum_detectable_delta(4 * n_e, 4 * n_c, p0)
    assert larger is not None and larger < delta
    assert metrics.minimum_detectable_delta(0, 10, p0) is None


def test_decision_rules() -> None:
    assert metrics.decision([0.1, 0.3], 0.01, 19).startswith("descriptive only")
    assert metrics.decision([0.1, 0.3], 0.01, 20) == "early signal present"
    assert metrics.decision([0.1, 0.3], 0.20, 50) == "no detectable early signal"
    assert metrics.decision([-0.3, -0.1], 0.01, 50).startswith("negative")
    assert metrics.decision(None, None, 50) == "not computable"


# --- controls ------------------------------------------------------------------------------


def test_control_eligibility_window() -> None:
    clean = controls.Candidate("A", True, ())
    no_use = controls.Candidate("B", False, ())
    edge_in = controls.Candidate("C", True, (T0 - dt.timedelta(weeks=52),))
    edge_out = controls.Candidate("D", True, (T0 - dt.timedelta(weeks=52, days=1),))
    after = controls.Candidate("E", True, (T0 + dt.timedelta(weeks=12),))
    assert controls.eligible(clean, T0) and not controls.eligible(no_use, T0)
    assert not controls.eligible(edge_in, T0) and controls.eligible(edge_out, T0)
    assert not controls.eligible(after, T0)


def test_control_selection_is_seeded_and_excludes_event_firm() -> None:
    pool = [controls.Candidate(f"F{i:02d}", True, ()) for i in range(10)]
    first = controls.select_controls(4, pool, T0, event_firm="F03")
    assert first == controls.select_controls(4, list(reversed(pool)), T0, event_firm="F03")
    assert len(first) == 3 and "F03" not in first
    assert controls.select_controls(0, pool[:2], T0, event_firm="F00") == ["F01"]
    assert controls.select_controls(0, [], T0, event_firm="F00") == []


# --- analysis registry ---------------------------------------------------------------------


def test_every_required_analysis_is_registered() -> None:
    required = {
        "primary_composite", "per_signal_S1_S5", "S3b_maxsprt", "lead_time", "false_alarms",
        "insufficient_data_counts", "S5_without_inspections", "recall_set_current",
        "SA11_bulk_dedup", "SA12_per_name_attribution", "without_37_too_long_events",
        *(f"SA{i}_" for i in range(1, 11)),
    }  # fmt: skip
    ids = plan.required_ids()
    for item in required:
        if item.endswith("_"):
            assert any(i.startswith(item) for i in ids), item
        else:
            assert item in ids, item
    assert len(ids) == len(plan.ANALYSES)
    sa6 = next(a for a in plan.ANALYSES if a.analysis_id.startswith("SA6_"))
    assert sa6.status == "not_computable"
    assert {a.status for a in plan.ANALYSES} <= {"implemented", "needs_warehouse_run",
                                                  "not_computable"}  # fmt: skip


def test_alarms_per_control_secondary_metric() -> None:
    _, ctrls = metrics.split_roles(_units(2, True, False, n_controls=2))  # 4 controls
    counts = [0, 3, 1, None]
    for unit, count in zip(ctrls, counts, strict=True):
        unit.results["S"] = SignalResult(bool(count), D2 if count else None, n_alarms=count)
    result = metrics.alarms_per_control(ctrls, "S")
    assert (result["controls"], result["alarms"], result["assessable_without_count"]) == (3, 4, 1)
    assert result["per_control"] == pytest.approx(4 / 3)
    assert result["per_product_year"] == pytest.approx(4 / (3 * 52 / metrics.WEEKS_PER_YEAR))
