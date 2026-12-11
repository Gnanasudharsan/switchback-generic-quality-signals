"""Phase 5 signal definitions, checked on synthetic fixtures with known answers only."""

from __future__ import annotations

import datetime as dt
import math

import numpy as np
import pytest

from switchback.signals import arima, cusum, disproportionality, market_share, maxsprt, windows
from switchback.signals.regulatory import Action, first_action

T0 = dt.date(2020, 6, 15)


# --- windows -------------------------------------------------------------------------------


def test_week_index_boundaries() -> None:
    assert windows.week_of(T0, T0) == 0
    assert windows.week_of(T0 + dt.timedelta(days=6), T0) == 0
    assert windows.week_of(T0 - dt.timedelta(days=1), T0) == -1
    assert windows.week_of(T0 - dt.timedelta(days=7), T0) == -1
    assert windows.week_of(T0 - dt.timedelta(days=8), T0) == -2
    assert windows.week_end(-1, T0) == T0 - dt.timedelta(days=1)
    assert windows.week_start(-52, T0) == T0 - dt.timedelta(weeks=52)


def test_weekly_counts_and_windows() -> None:
    daily = [(T0 - dt.timedelta(days=1), 2), (T0 - dt.timedelta(days=7), 3),
             (T0 - dt.timedelta(days=8), 5), (T0, 100)]  # fmt: skip
    assert windows.weekly_counts(daily, T0, -2, -1) == [5, 5]
    assert windows.in_window(T0 - dt.timedelta(weeks=52), T0, windows.DETECTION)
    assert not windows.in_window(T0 - dt.timedelta(weeks=52, days=1), T0, windows.DETECTION)
    assert windows.in_window(T0 - dt.timedelta(weeks=52, days=1), T0, windows.BASELINE)
    assert not windows.in_window(T0, T0, windows.DETECTION)


# --- S2: information component and PRR -----------------------------------------------------


def test_ic_known_values() -> None:
    assert disproportionality.ic(4.0, 4.0) == 0.0
    assert disproportionality.ic(3.0, 1.0) == pytest.approx(math.log2(3.5 / 1.5))
    table = disproportionality.Table2x2(a=10, b=10, c=10, d=70)
    assert table.expected == pytest.approx(20 * 20 / 100)


def test_ic025_matches_gamma_sampling() -> None:
    """The exact limit equals the 2.5% quantile of Gamma(O + 1/2, rate E + 1/2), on log2."""
    observed, expected = 10.0, 2.0
    draws = np.random.default_rng(1).gamma(observed + 0.5, 1 / (expected + 0.5), 400_000)
    sampled = math.log2(float(np.percentile(draws, 2.5)))
    assert disproportionality.ic025(observed, expected) == pytest.approx(sampled, abs=0.01)


@pytest.mark.parametrize(("observed", "expected"), [(3, 0.5), (5, 1.0), (10, 2.0), (50, 20.0)])
def test_ic025_close_to_closed_form_approximation(observed: float, expected: float) -> None:
    exact = disproportionality.ic025(observed, expected)
    assert exact < disproportionality.ic(observed, expected)
    assert exact == pytest.approx(disproportionality.ic025_approx(observed, expected), abs=0.35)


def test_s2_rule() -> None:
    t = disproportionality.Table2x2
    assert disproportionality.s2_fires(t(a=10, b=10, c=10, d=1000))
    assert not disproportionality.s2_fires(t(a=2, b=0, c=0, d=1000))  # O < 3
    assert not disproportionality.s2_fires(t(a=3, b=97, c=30, d=970))  # no disproportion


def test_prr_rule() -> None:
    t = disproportionality.Table2x2
    assert disproportionality.prr_signal(t(a=10, b=90, c=10, d=990))  # PRR 10
    assert not disproportionality.prr_signal(t(a=3, b=97, c=30, d=970))  # PRR 1
    assert not disproportionality.prr_signal(t(a=2, b=0, c=1, d=1000))  # a < 3


# --- S3: Poisson CUSUM ---------------------------------------------------------------------


def test_cusum_reference_value_and_baseline() -> None:
    assert cusum.reference_value(1.0) == pytest.approx(1 / math.log(2))
    assert cusum.reference_value(0.5) == pytest.approx(0.5 / math.log(2))
    assert cusum.baseline_rate([]) == cusum.LAMBDA_FLOOR
    assert cusum.baseline_rate([0, 0, 0]) == cusum.LAMBDA_FLOOR
    assert cusum.baseline_rate([1, 2, 3]) == 2.0


def test_cusum_alarms_restart() -> None:
    # k = 1, h = 3: S = 0, 0, 4 (alarm, reset), 0, 0, 4 (alarm), 4 (alarm)
    assert cusum.alarms([0, 0, 5, 0, 0, 5, 5], k=1.0, h=3.0) == [2, 5, 6]
    assert cusum.alarms([1, 1, 1, 1], k=1.0, h=0.5) == []


def test_cusum_decision_limit_hits_target_arl() -> None:
    lambda0 = 1.0
    h = cusum.decision_limit(lambda0, target_arl=104.0, n_runs=2000)
    assert cusum.arl0(lambda0, h, n_runs=2000) >= 104.0
    assert cusum.arl0(lambda0, h - 0.01, n_runs=2000) < 104.0 or h == 0.01
    # An independent seed agrees within Monte Carlo error (about 2-3% at 4000 runs).
    other = cusum.arl0(lambda0, h, n_runs=4000, seed=7)
    assert other == pytest.approx(104.0, rel=0.10)


# --- S3b: MaxSPRT --------------------------------------------------------------------------


def test_maxsprt_llr() -> None:
    assert maxsprt.llr(1.0, 0) == 0.0
    assert maxsprt.llr(2.0, 2) == 0.0
    assert maxsprt.llr(2.0, 4) == pytest.approx(-2 + 4 * math.log(2))
    cv = 3.0
    a3 = maxsprt.boundary(3, cv)
    assert maxsprt.llr(a3, 3) == pytest.approx(cv, abs=1e-8)


def _simulated_alpha(cv: float, horizon: float, runs: int, seed: int) -> float:
    """Monte Carlo type I error: unit-rate Poisson process on the expected-count scale."""
    rng = np.random.default_rng(seed)
    signals = 0
    for _ in range(runs):
        t, k = 0.0, 0
        while True:
            t += rng.exponential(1.0)
            if t > horizon:
                break
            k += 1
            if maxsprt.llr(t, k) >= cv:  # the LLR peaks at event times
                signals += 1
                break
    return signals / runs


@pytest.mark.parametrize("horizon", [2.0, 10.0])
def test_maxsprt_critical_value_gives_alpha_005(horizon: float) -> None:
    cv = maxsprt.critical_value(horizon)
    assert maxsprt.type_one_error(cv, horizon) == pytest.approx(0.05, abs=1e-6)
    simulated = _simulated_alpha(cv, horizon, runs=40_000, seed=20261208)
    assert simulated == pytest.approx(0.05, abs=0.004)  # about 3.5 Monte Carlo SE


def test_maxsprt_first_signal() -> None:
    assert maxsprt.first_signal([1.0, 2.0, 3.0], [0, 1, 9], cv=3.0) == 2
    assert maxsprt.first_signal([1.0, 2.0, 3.0], [1, 2, 3], cv=3.0) is None


# --- S4: market share ----------------------------------------------------------------------


def test_market_share_fall() -> None:
    shares = {-8: 0.30, -7: 0.31, -6: 0.30, -5: 0.31, -4: 0.30, -3: 0.25, -2: 0.25, -1: 0.24}
    assert market_share.fired_quarters(shares) == [-3]
    assert market_share.fired_quarters(shares, sd_multiplier=0.5) == [-3]
    missing = {q: v for q, v in shares.items() if q != -8}
    assert market_share.fired_quarters(missing) is None


def test_market_share_needs_two_points() -> None:
    flat = {q: 0.30 for q in range(-8, -3)}
    assert market_share.fired_quarters({**flat, -3: 0.29, -2: 0.29, -1: 0.29}) == []
    assert market_share.fired_quarters({**flat, -3: 0.27, -2: 0.27, -1: 0.27}) == [-3]


# --- S5: regulatory ------------------------------------------------------------------------


def test_regulatory_with_and_without_inspections() -> None:
    inspection = Action("inspection_oai", T0 - dt.timedelta(weeks=10))
    letter = Action("warning_letter", T0 - dt.timedelta(weeks=5))
    late = Action("import_alert", T0)  # week 0 is outside W
    early = Action("warning_letter", T0 - dt.timedelta(weeks=53))  # week -53 is in B
    actions = [inspection, letter, late, early]
    assert first_action(actions, T0) == inspection.action_date
    assert first_action(actions, T0, include_inspections=False) == letter.action_date
    assert first_action([late, early], T0) is None
    assert first_action([Action("untitled_letter", letter.action_date)], T0) is None


# --- S1: ARIMA_PLUS SQL --------------------------------------------------------------------


def test_arima_sql_options() -> None:
    sql = arima.model_sql("p.d.m_s1", "p.d.train")
    assert "MODEL_TYPE = 'ARIMA_PLUS'" in sql
    assert "CLEAN_SPIKES_AND_DIPS = TRUE" in sql
    assert "WHERE week BETWEEN -104 AND -53" in sql
    assert "CLEAN_SPIKES_AND_DIPS = FALSE" in arima.model_sql("p.d.m", "p.d.t", sa10=True)
    detect = arima.detect_sql("p.d.m_s1", "p.d.detect")
    assert "anomaly_probability >= 0.99 AND reports > upper_bound" in detect
    assert "WHERE week BETWEEN -52 AND -1" in detect


def test_arima_rejects_non_identifiers() -> None:
    with pytest.raises(ValueError, match="identifier"):
        arima.model_sql("p.d.m`; DROP TABLE x; --", "p.d.t")
    with pytest.raises(ValueError, match="identifier"):
        arima.detect_sql("p.d.m", "p.d.t WHERE 1=1")
