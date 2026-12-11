"""Pre-registered metrics and inference (protocol Sections 7 and 8).

* Hit rates H_E (events) and H_C (controls) over assessable units, with Wilson 95% intervals.
* Excess hit rate Delta = H_E - H_C, with a cluster bootstrap 95% CI: clusters are the events'
  firms, each resampled cluster brings its events and their matched controls (10,000 resamples,
  seed 20261208).
* Permutation p-value for Delta: within each matched set (an event and its controls) the event
  label is reassigned at random among the set's assessable members (10,000 permutations, same
  seed); two-sided, (1 + count) / (1 + n).
* Holm correction for the five per-signal tests.
* Lead time (weeks, t0 - first signal date) among events that hit: median with a cluster
  bootstrap CI; data-date and availability-adjusted (FAERS: end of the receipt quarter + 13
  weeks; SDUD: end of quarter + 26 weeks; regulatory: posting date when known, else same day).
* False alarms per control product-year; minimum detectable Delta (80% power, alpha 0.05).
* Decision rules and the small-sample rule (< 20 assessable events: descriptive only).
"""

from __future__ import annotations

import datetime as dt
import math
from collections import defaultdict
from statistics import median
from typing import Any

import numpy as np
from scipy.optimize import brentq
from scipy.stats import norm

from switchback.backtest.outcomes import SignalResult, Unit
from switchback.models import wilson

SEED = 20261208
N_RESAMPLES = 10_000
MIN_EVENTS_FOR_INFERENCE = 20
WEEKS_PER_YEAR = 365.25 / 7


def _fired(unit: Unit, signal: str) -> bool | None:
    return unit.results.get(signal, SignalResult(None)).fired


def hit_rate(units: list[Unit], signal: str) -> dict[str, Any]:
    """Share of assessable units where the signal fired, with a Wilson 95% CI."""
    values = [_fired(u, signal) for u in units]
    assessed = [v for v in values if v is not None]
    hits = sum(1 for v in assessed if v)
    return {"hits": hits, "n": len(assessed), "value": hits / len(assessed) if assessed else None,
            "ci95": wilson(hits, len(assessed))}  # fmt: skip


def _delta(events: list[Unit], controls: list[Unit], signal: str) -> float | None:
    he, hc = hit_rate(events, signal)["value"], hit_rate(controls, signal)["value"]
    if he is None or hc is None:
        return None
    return float(he) - float(hc)


def split_roles(units: list[Unit]) -> tuple[list[Unit], list[Unit]]:
    """(events, controls)."""
    return [u for u in units if u.role == "event"], [u for u in units if u.role == "control"]


def cluster_bootstrap_delta(units: list[Unit], signal: str, n: int = N_RESAMPLES,
                            seed: int = SEED) -> list[float] | None:  # fmt: skip
    """Percentile 95% CI of Delta, resampling event firms (clusters) with replacement."""
    by_cluster: dict[str, list[Unit]] = defaultdict(list)
    for unit in units:
        by_cluster[unit.cluster].append(unit)
    clusters = sorted(by_cluster)
    if not clusters:
        return None
    rng = np.random.default_rng(seed)
    draws: list[float] = []
    for _ in range(n):
        picked = rng.integers(0, len(clusters), size=len(clusters))
        sample = [u for i in picked for u in by_cluster[clusters[i]]]
        events, controls = split_roles(sample)
        value = _delta(events, controls, signal)
        if value is not None:
            draws.append(value)
    if not draws:
        return None
    return [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]


def permutation_p(units: list[Unit], signal: str, n: int = N_RESAMPLES,
                  seed: int = SEED) -> float | None:  # fmt: skip
    """Two-sided matched-set permutation p-value for Delta."""
    sets: dict[str, list[tuple[bool, bool]]] = defaultdict(list)  # (is_event, fired)
    for unit in units:
        fired = _fired(unit, signal)
        if fired is not None:
            sets[unit.matched_set].append((unit.role == "event", bool(fired)))
    usable = [m for m in sets.values() if sum(e for e, _ in m) == 1 and len(m) >= 2]
    if not usable:
        return None

    def delta_of(event_index: list[int]) -> float:
        event_hits = control_hits = n_controls = 0
        for members, chosen in zip(usable, event_index, strict=True):
            for position, (_, fired) in enumerate(members):
                if position == chosen:
                    event_hits += fired
                else:
                    control_hits += fired
                    n_controls += 1
        return event_hits / len(usable) - control_hits / n_controls

    observed_index = [next(i for i, (e, _) in enumerate(m) if e) for m in usable]
    observed = delta_of(observed_index)
    rng = np.random.default_rng(seed)
    extreme = 0
    for _ in range(n):
        index = [int(rng.integers(0, len(m))) for m in usable]
        if abs(delta_of(index)) >= abs(observed) - 1e-12:
            extreme += 1
    return (1 + extreme) / (1 + n)


def holm(p_values: dict[str, float]) -> dict[str, float]:
    """Holm step-down adjusted p-values."""
    ordered = sorted(p_values.items(), key=lambda kv: kv[1])
    m = len(ordered)
    adjusted: dict[str, float] = {}
    running = 0.0
    for rank, (name, p) in enumerate(ordered):
        running = max(running, min(1.0, (m - rank) * p))
        adjusted[name] = running
    return adjusted


def lead_weeks(t0: dt.date, signal_date: dt.date) -> float:
    """Lead time in weeks (positive when the signal came before t0)."""
    return (t0 - signal_date).days / 7


def quarter_end(day: dt.date) -> dt.date:
    """Last day of the calendar quarter containing ``day``."""
    month = ((day.month - 1) // 3 + 1) * 3
    next_month = dt.date(day.year + (month == 12), month % 12 + 1, 1)
    return next_month - dt.timedelta(days=1)


def available_date(signal_date: dt.date, source: str, posted: dt.date | None = None) -> dt.date:
    """When the signal's data were public (Section 7.4 lags, verified in D-014)."""
    if source == "faers":
        return quarter_end(signal_date) + dt.timedelta(weeks=13)
    if source == "sdud":
        return quarter_end(signal_date) + dt.timedelta(weeks=26)
    if source == "regulatory":
        return posted or signal_date
    raise ValueError(f"unknown source {source}")


def lead_time_summary(events: list[Unit], signal: str, n: int = N_RESAMPLES,
                      seed: int = SEED) -> dict[str, Any]:  # fmt: skip
    """Median lead time among events that hit, with a cluster bootstrap 95% CI."""
    hits = [(u.cluster, lead_weeks(u.t0, r.first_date)) for u in events
            if (r := u.results.get(signal)) is not None and r.fired and r.first_date]  # fmt: skip
    if not hits:
        return {"n": 0, "median_weeks": None, "ci95": None}
    by_cluster: dict[str, list[float]] = defaultdict(list)
    for cluster, weeks in hits:
        by_cluster[cluster].append(weeks)
    clusters = sorted(by_cluster)
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(n):
        picked = rng.integers(0, len(clusters), size=len(clusters))
        draws.append(median(w for i in picked for w in by_cluster[clusters[i]]))
    ci95 = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
    return {"n": len(hits), "median_weeks": median(w for _, w in hits), "ci95": ci95}


def false_alarms_per_product_year(controls: list[Unit], signal: str) -> float | None:
    """Controls that alarm in W (52 weeks each) per control product-year observed."""
    rate = hit_rate(controls, signal)
    if not rate["n"]:
        return None
    years = int(rate["n"]) * 52 / WEEKS_PER_YEAR
    return float(int(rate["hits"]) / years)


def alarms_per_control(controls: list[Unit], signal: str) -> dict[str, Any]:
    """Secondary false-alarm metric (D-019): every alarm in W, repeats included, per control
    and per control product-year. Controls without an alarm count are left out and counted."""
    counted = [r.n_alarms for u in controls
               if (r := u.results.get(signal)) is not None and r.fired is not None
               and r.n_alarms is not None]  # fmt: skip
    missing = sum(
        1 for u in controls if u.results.get(signal, SignalResult(None)).fired is not None
    ) - len(counted)
    if not counted:
        return {"controls": 0, "alarms": 0, "per_control": None, "per_product_year": None,
                "assessable_without_count": missing}  # fmt: skip
    alarms = sum(counted)
    years = len(counted) * 52 / WEEKS_PER_YEAR
    return {"controls": len(counted), "alarms": alarms, "per_control": alarms / len(counted),
            "per_product_year": alarms / years, "assessable_without_count": missing}  # fmt: skip


def minimum_detectable_delta(n_events: int, n_controls: int, control_rate: float,
                             alpha: float = 0.05, power: float = 0.80) -> float | None:  # fmt: skip
    """Smallest Delta detectable with the given power (two-proportion normal approximation)."""
    if n_events == 0 or n_controls == 0:
        return None
    z_alpha, z_power = norm.ppf(1 - alpha / 2), norm.ppf(power)

    def shortfall(delta: float) -> float:
        p1 = min(control_rate + delta, 1.0)
        pooled = (n_events * p1 + n_controls * control_rate) / (n_events + n_controls)
        null_sd = math.sqrt(pooled * (1 - pooled) * (1 / n_events + 1 / n_controls))
        alt_sd = math.sqrt(
            p1 * (1 - p1) / n_events + control_rate * (1 - control_rate) / n_controls
        )
        return float(delta - (z_alpha * null_sd + z_power * alt_sd))

    upper = 1.0 - control_rate
    if upper <= 0 or shortfall(upper) < 0:
        return None
    return float(brentq(shortfall, 1e-9, upper))


def decision(delta_ci: list[float] | None, p_value: float | None, n_events: int) -> str:
    """Section 8 decision rule for the composite."""
    if n_events < MIN_EVENTS_FOR_INFERENCE:
        return "descriptive only (fewer than 20 assessable events)"
    if delta_ci is None or p_value is None:
        return "not computable"
    if delta_ci[0] > 0 and p_value < 0.05:
        return "early signal present"
    if delta_ci[1] < 0:
        return "negative: signals fire less before recalls than for controls"
    return "no detectable early signal"
