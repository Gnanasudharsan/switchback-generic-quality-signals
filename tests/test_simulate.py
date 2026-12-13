"""Unit tests for the Phase 6 simulator and behavioral signal methods (synthetic data only)."""

from __future__ import annotations

import datetime as dt

import numpy as np
import pytest

from switchback.simulate import config as c
from switchback.simulate import signals, tables
from switchback.simulate.dispensing import Defect, draw_defect, simulate
from switchback.simulate.names import check_names, normalise, token_set_ratio
from switchback.simulate.population import (
    Cohort,
    Episode,
    draw_cohort,
    members_per_molecule,
    molecule_of,
    select_molecules,
)

MOLECULES = ("metformin", "amlodipine")


@pytest.fixture(autouse=True)
def _fixed_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests do not build the cached tables: fixed, plausible limits instead."""
    monkeypatch.setattr(tables, "cusum_limit", lambda lambda0: 4.0 + 2.0 * np.sqrt(lambda0))
    monkeypatch.setattr(tables, "maxsprt_critical_value", lambda horizon: 3.5)


def _cohort(size: int, seed: int = 1) -> Cohort:
    rng = np.random.default_rng(seed)
    return Cohort(
        molecule=rng.integers(0, len(MOLECULES), size),
        start=np.zeros(size, dtype=int),
        stop=np.full(size, c.WEEKS - 1, dtype=int),
        molecules=MOLECULES,
    )


# --- plan, scenarios and names -------------------------------------------------------------------


def test_grid_has_45_scenarios_and_2700_replicates() -> None:
    grid = c.scenarios()
    assert len(grid) == 45
    assert len({s.label for s in grid}) == 45
    assert sum(s.replicates for s in grid) == 2_700
    assert [s.index for s in grid] == list(range(45))


def test_plan_is_frozen() -> None:
    c.check_plan_frozen()
    assert c.plan_hash() == c.frozen_plan_hash()


def test_token_set_ratio_definition() -> None:
    assert token_set_ratio("Halden Labs", "HALDEN LABS.") == 100.0
    assert token_set_ratio("Labs Halden", "Halden Labs") == 100.0
    # a shared generic word with a short distinct word scores high: why D-027 renamed M4
    assert token_set_ratio("Pellwick Pharmaceuticals", "KC Pharmaceuticals") >= 90.0
    assert token_set_ratio("Halden Labs", "Paladin Labs") < 90.0
    assert normalise("  Mireva, Pharma  Inc. ") == "mireva pharma inc"


def test_check_names_flags_exact_and_fuzzy_matches() -> None:
    result = check_names(("Halden Labs", "Acme Pharma"), real=["ACME PHARMA", "Other Co"])
    by_name = {r["fictional"]: r for r in result["names"]}
    assert by_name["Halden Labs"]["passes"]
    assert not by_name["Acme Pharma"]["passes"]
    assert by_name["Acme Pharma"]["exact_matches"] == ["ACME PHARMA"]
    assert not result["all_pass"]


# --- population ----------------------------------------------------------------------------------


def test_molecule_of_skips_combination_products() -> None:
    names = ["metformin", "amlodipine"]
    assert molecule_of("24 HR Metformin hydrochloride 500 MG", names) == "metformin"
    assert molecule_of("amlodipine 5 MG / hydrochlorothiazide 12.5 MG", names) is None
    assert molecule_of("insulin glargine", names) is None


def test_select_molecules_applies_the_100_member_rule() -> None:
    counts = {"metformin": 455, "amlodipine": 1360, "levothyroxine": 67, "sertraline": 34}
    chosen = select_molecules(counts)
    assert "metformin" in chosen.values()
    assert "amlodipine" in chosen.values()
    assert "levothyroxine" not in chosen.values()
    assert "sertraline" not in chosen.values()


def test_draw_cohort_respects_size_molecules_and_window() -> None:
    end = dt.date(2026, 12, 13)
    episodes = [
        Episode(f"p{i}", MOLECULES[i % 2], end - dt.timedelta(days=700 + i), None)
        for i in range(50)
    ] + [Episode("x", "levothyroxine", end - dt.timedelta(days=900), None)]
    assert members_per_molecule(episodes)["metformin"] == 25
    cohort = draw_cohort(episodes, MOLECULES, end, 300, np.random.default_rng(3))
    assert cohort.size == 300
    assert set(np.unique(cohort.molecule)) <= {0, 1}
    assert (cohort.start >= 0).all()
    assert (cohort.stop <= c.WEEKS - 1).all()
    assert (cohort.start <= cohort.stop).all()


# --- simulator -----------------------------------------------------------------------------------


def test_draw_defect_is_none_for_null_scenarios() -> None:
    rng = np.random.default_rng(0)
    assert draw_defect(1.0, 2, rng).molecule is None
    defect = draw_defect(2.0, 2, rng)
    assert defect.molecule in (0, 1)
    assert defect.manufacturer in range(len(c.MANUFACTURERS))


def test_simulate_is_reproducible_for_a_seed() -> None:
    cohort = _cohort(800)
    no_defect = Defect(None, None, 1.0)
    first = simulate(cohort, "medium", no_defect, np.random.default_rng(7))
    second = simulate(cohort, "medium", no_defect, np.random.default_rng(7))
    assert np.array_equal(first.fill_manufacturer, second.fill_manufacturer)
    assert np.array_equal(first.event_week, second.event_week)
    assert first.fill_member.size > 0
    assert (first.fill_week < c.WEEKS).all()


def test_planted_defect_raises_patient_switches_away_from_the_cell() -> None:
    cohort = _cohort(6_000, seed=2)
    rng_null, rng_defect = np.random.default_rng(11), np.random.default_rng(11)
    null = simulate(cohort, "low", Defect(None, None, 1.0), rng_null)
    defect = simulate(cohort, "low", Defect(0, 0, 3.0), rng_defect)

    def defect_window_switches(rep: object) -> int:
        sw = signals.classify_switches(rep)  # type: ignore[arg-type]
        outcomes = signals.observed_outcomes(rep, sw)  # type: ignore[arg-type]
        weeks = outcomes.week["switch"]
        cells = outcomes.cell["switch"]
        in_window = (weeks >= c.DEFECT_START) & (weeks <= c.DEFECT_END + 4)
        return int(((cells == 0) & in_window).sum())

    assert defect_window_switches(defect) > 1.5 * defect_window_switches(null)


# --- signal methods ------------------------------------------------------------------------------


def test_benjamini_hochberg_matches_hand_computation() -> None:
    adjusted = signals.benjamini_hochberg(np.array([0.01, 0.04, 0.03, 0.005]))
    assert np.allclose(adjusted, [0.02, 0.04, 0.04, 0.02])
    assert signals.benjamini_hochberg(np.array([])).size == 0


def test_sequential_alarms_on_a_jump_and_not_on_a_flat_series() -> None:
    expected = np.full((2, c.WEEKS), 2.0)
    observed = np.full((2, c.WEEKS), 2.0)
    observed[1, 60:80] = 10.0
    alarms = signals.sequential(observed, expected)
    assert 0 not in alarms
    assert 1 in alarms
    assert min(alarms[1]) >= 60


def test_empirical_bayes_flags_only_the_elevated_cell() -> None:
    rng = np.random.default_rng(5)
    expected = np.full((8, c.WEEKS), 3.0)
    observed = rng.poisson(3.0, size=(8, c.WEEKS)).astype(float)
    observed[4, c.MONITOR_START :] = rng.poisson(9.0, size=c.WEEKS - c.MONITOR_START)
    alarms = signals.empirical_bayes(observed, expected)
    looks = len(signals.LOOKS)
    assert len(alarms[4]) >= looks - 2
    assert all(len(alarms.get(cell, [])) <= 3 for cell in range(8) if cell != 4)


def test_empirical_bayes_prior_floor_avoids_all_cell_alarms() -> None:
    # Every cell exactly 10% above expected and no heterogeneity: a point-mass prior at 1.1 would
    # flag all cells at the first look; the D-027 floor keeps the pooled-rate uncertainty.
    expected = np.full((8, c.WEEKS), 1.0)
    observed = np.full((8, c.WEEKS), 1.0)
    observed[:, c.MONITOR_START] = 1.1
    alarms = signals.empirical_bayes(observed, expected)
    assert c.MONITOR_START not in {week for weeks in alarms.values() for week in weeks}


def test_composite_requires_b_or_d_and_e_close_together() -> None:
    b = {1: [50]}
    d = {2: [60], 3: [60]}
    e = {2: [64], 3: [90]}
    combined = signals.composite(b, d, e)
    assert 1 in combined
    assert 2 in combined
    assert 3 not in combined


def test_run_methods_returns_every_method_and_negative_controls() -> None:
    cohort = _cohort(1_500, seed=4)
    rep = simulate(cohort, "medium", Defect(None, None, 1.0), np.random.default_rng(9))
    out = signals.run_methods(rep, with_cox=True)
    for key in ("b_self_controlled", "c_cox", "d_sequential", "e_empirical_bayes", "composite"):
        assert key in out
        assert all(0 <= cell < rep.n_cells for cell in out[key])
    assert set(out["negative_controls"]) >= {"b_self_controlled"}
    classification = out["classification"]
    assert sum(classification.values()) > 0


# --- evaluation -----------------------------------------------------------------------------------


def _row(truth: dict[str, object], alarms: dict[str, list[int]]) -> dict[str, object]:
    return {"molecules": list(MOLECULES), "truth": truth, "alarms": {"composite": alarms}}


def test_method_metrics_detection_time_and_false_alarms() -> None:
    from switchback.simulate.evaluate import method_metrics

    truth = {"defect": True, "cell": 2}
    rows = [
        _row(truth, {"2": [48, 52], "3": [60, 64], "5": [30]}),  # detected at 48; 1 wrong cell
        _row(truth, {"2": [95]}),  # alarm after the detection window: missed
    ]
    m = method_metrics(rows, "composite")
    assert m is not None
    assert m["detection"]["detected"] == 1
    assert m["time_to_detection_weeks"]["median"] == 8.0
    assert m["wrong_cell_alarms"]["replicates_with_any"] == 1
    cell_years = 2 * 7 * (c.WEEKS - c.MONITOR_START) / 52.0
    assert m["false_alarms_per_cell_year"] == pytest.approx(2 / cell_years)
    assert m["false_alarm_weeks_per_cell_year"] == pytest.approx(3 / cell_years)


def test_method_metrics_family_wise_rate_on_no_defect_rows() -> None:
    from switchback.simulate.evaluate import method_metrics

    rows = [_row({"defect": False}, {}), _row({"defect": False}, {"0": [40]})]
    m = method_metrics(rows, "composite")
    assert m is not None
    assert m["family_wise_false_alarm"]["replicates_with_any_alarm"] == 1
    assert m["family_wise_false_alarm"]["rate"] == 0.5


# --- plan v2 warm-up (D-032) ---------------------------------------------------------------------


def test_v1_has_no_warm_up() -> None:
    """The default plan is v1: no warm-up, so the v1 grid is reproduced draw for draw."""
    assert c.PLAN_VERSION == 1
    assert c.BURN_IN_WEEKS == 0


def test_cold_start_has_no_switch_in_first_cycle() -> None:
    """The D-030 bug: without warm-up nobody has a current manufacturer at week 0."""
    rep = simulate(_cohort(2_000), "high", Defect(None, None, 1.0), np.random.default_rng(3))
    assert not rep.fill_switched[rep.fill_week < c.CYCLE_WEEKS].any()


def test_warm_up_gives_history_and_observes_nothing_before_week_0(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(c, "BURN_IN_WEEKS", 52)
    cohort = _cohort(2_000)
    rep = simulate(cohort, "high", Defect(None, None, 1.0), np.random.default_rng(3))
    assert rep.fill_week.min() == 0
    assert rep.event_week.min() >= 0
    # members on therapy at week 0 arrive with a current manufacturer: switches in weeks 0-3
    assert rep.fill_switched[rep.fill_week < c.CYCLE_WEEKS].any()
    # nobody leaves therapy during the warm-up: every member fills in the first cycle
    first_cycle = set(rep.fill_member[rep.fill_week < c.CYCLE_WEEKS].tolist())
    assert first_cycle == set(range(cohort.size))


def test_warm_up_keeps_stock_valid(monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression: the stockout marker must not collide with warm-up week -1."""
    monkeypatch.setattr(c, "BURN_IN_WEEKS", 52)
    rep = simulate(_cohort(2_000), "high", Defect(None, None, 1.0), np.random.default_rng(5))
    assert rep.fill_manufacturer.min() >= 0
    assert rep.event_manufacturer.min() >= 0
