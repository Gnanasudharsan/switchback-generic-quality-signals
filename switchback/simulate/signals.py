"""Behavioral signal methods on simulated dispensing data (plan section 5).

Every method sees only what a pharmacy-benefit analyst would see: fills (member, week, pharmacy,
manufacturer, DAW code) and claims events (discontinuation, add-on therapy, ER visits, and the two
negative-control outcomes). The true cause of each switch and the planted defect are never used
here, except by ``classification_accuracy``, which scores method (a) against the truth.

Methods return **alarm weeks per cell** (cell = molecule x manufacturer). They run from week 26;
weeks 0-25 are the baseline.

- (a) ``classify_switches``: pharmacy-driven vs patient-driven switches.
- (b) ``self_controlled``: before/after counts around pharmacy-driven switches, ratio of ratios,
  exact conditional binomial test, Benjamini-Hochberg across cells and outcomes per look.
- (c) ``cox_alarms``: Cox model of time to a patient-driven switch or discontinuation.
- (d) ``sequential``: Poisson CUSUM and MaxSPRT on weekly patient-driven switches.
- (e) ``empirical_bayes``: Gamma-Poisson shrinkage of observed/expected across cells.
- (f) Benjamini-Hochberg inside (b) and (c); negative-control outcomes run through (b), (d), (e).
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy.stats import binom, gamma

from switchback.signals import cusum, maxsprt
from switchback.simulate import config as c
from switchback.simulate import tables
from switchback.simulate.dispensing import (
    EVENT_CODE,
    TRUE_PATIENT,
    TRUE_PHARMACY,
    Replicate,
)

CLASS_NONE, CLASS_PHARMACY, CLASS_PATIENT = 0, 1, 2
Alarms = dict[int, list[int]]  # cell -> alarm weeks
LOOKS = tuple(range(c.MONITOR_START, c.WEEKS, c.LOOK_EVERY))


# --- (a) switch classification -------------------------------------------------------------------


@dataclass
class Switches:
    """Switch fills with their classification (method (a))."""

    member: np.ndarray
    week: np.ndarray
    molecule: np.ndarray
    to_mfr: np.ndarray
    from_mfr: np.ndarray
    label: np.ndarray  # CLASS_*
    true_cause: np.ndarray


def classify_switches(rep: Replicate) -> Switches:
    """Pharmacy-driven: >= 3 members, or >= 30% of the pharmacy's members on the molecule filling
    that week, switch to the same manufacturer in the same week. Otherwise patient-driven: a
    return to the manufacturer before the member's previous switch within 12 weeks of it, or a
    DAW 2 fill. Otherwise unclassified."""
    s = np.flatnonzero(rep.fill_switched)
    n_mol = len(rep.molecules)
    k = len(c.MANUFACTURERS)
    # members of the pharmacy on the molecule filling that week (the denominator for 30%)
    week_key = (rep.fill_pharmacy * c.WEEKS + rep.fill_week) * n_mol + rep.fill_molecule
    group_key = week_key * k + rep.fill_manufacturer
    fills_by_week = np.bincount(week_key)
    switch_counts = np.bincount(group_key[s], minlength=int(group_key.max()) + 1)
    n_same = switch_counts[group_key[s]]
    share = n_same / fills_by_week[week_key[s]]
    pharmacy_driven = (n_same >= c.PHARMACY_SWITCH_MIN_MEMBERS) | (
        share >= c.PHARMACY_SWITCH_MIN_SHARE
    )

    member, week = rep.fill_member[s], rep.fill_week[s]
    to_mfr, from_mfr = rep.fill_manufacturer[s], rep.fill_from[s]
    order = np.lexsort((week, member))
    returns = np.zeros(s.size, dtype=bool)
    same_member = member[order][1:] == member[order][:-1]
    prev_from = from_mfr[order][:-1]
    gap = week[order][1:] - week[order][:-1]
    is_return = same_member & (to_mfr[order][1:] == prev_from) & (gap <= c.SWITCHBACK_WITHIN_WEEKS)
    returns[order[1:]] = is_return
    daw2 = rep.fill_daw[s] == 2
    label = np.where(
        pharmacy_driven, CLASS_PHARMACY, np.where(returns | daw2, CLASS_PATIENT, CLASS_NONE)
    )
    return Switches(
        member, week, rep.fill_molecule[s], to_mfr, from_mfr, label, rep.fill_true_cause[s]
    )


def classification_accuracy(sw: Switches) -> dict[str, int]:
    """Counts for sensitivity and specificity of (a) against the true causes."""
    true_patient = sw.true_cause == TRUE_PATIENT
    true_pharmacy = sw.true_cause == TRUE_PHARMACY
    return {
        "true_patient": int(true_patient.sum()),
        "true_patient_classified_patient": int((true_patient & (sw.label == CLASS_PATIENT)).sum()),
        "true_pharmacy": int(true_pharmacy.sum()),
        "true_pharmacy_classified_pharmacy": int(
            (true_pharmacy & (sw.label == CLASS_PHARMACY)).sum()
        ),
        "true_pharmacy_classified_patient": int(
            (true_pharmacy & (sw.label == CLASS_PATIENT)).sum()
        ),
        "unclassified": int((sw.label == CLASS_NONE).sum()),
    }


# --- Observed outcome events ---------------------------------------------------------------------


@dataclass
class Outcomes:
    """Observed outcome events: member, week, cell (manufacturer the member was on)."""

    member: dict[str, np.ndarray]
    week: dict[str, np.ndarray]
    cell: dict[str, np.ndarray]


def observed_outcomes(rep: Replicate, sw: Switches) -> Outcomes:
    """Claims events plus classified patient-driven switches (attributed to the manufacturer
    the member switched away from)."""
    member: dict[str, np.ndarray] = {}
    week: dict[str, np.ndarray] = {}
    cell: dict[str, np.ndarray] = {}
    patient = sw.label == CLASS_PATIENT
    member["switch"] = sw.member[patient]
    week["switch"] = sw.week[patient]
    cell["switch"] = sw.molecule[patient] * len(c.MANUFACTURERS) + sw.from_mfr[patient]
    for name in (*c.OUTCOMES[1:], *c.NEGATIVE_CONTROLS):
        rows = rep.event_type == EVENT_CODE[name]
        member[name] = rep.event_member[rows]
        week[name] = rep.event_week[rows]
        cell[name] = rep.event_molecule[rows] * len(c.MANUFACTURERS) + rep.event_manufacturer[rows]
    return Outcomes(member, week, cell)


def exposure_weeks(rep: Replicate) -> np.ndarray:
    """Member-weeks on each cell per week: each 28-day fill covers its week and the next 3."""
    out = np.zeros((rep.n_cells, c.WEEKS))
    cells = rep.fill_molecule * len(c.MANUFACTURERS) + rep.fill_manufacturer
    for lag in range(c.CYCLE_WEEKS):
        weeks = rep.fill_week + lag
        keep = weeks < c.WEEKS
        np.add.at(out, (cells[keep], weeks[keep]), 1.0)
    return out


def weekly_counts(outcomes: Outcomes, name: str, n_cells: int) -> np.ndarray:
    out = np.zeros((n_cells, c.WEEKS))
    np.add.at(out, (outcomes.cell[name], outcomes.week[name]), 1.0)
    return out


def expected_counts(observed: np.ndarray, exposure: np.ndarray) -> np.ndarray:
    """Expected weekly counts: each cell's member-weeks times the baseline rate (weeks 0-25) of
    the other manufacturers of its molecule."""
    k = len(c.MANUFACTURERS)
    lo, hi = c.BASELINE_WEEKS
    obs_b = observed[:, lo : hi + 1].sum(axis=1)
    exp_b = exposure[:, lo : hi + 1].sum(axis=1)
    rates = np.zeros(observed.shape[0])
    for cell in range(observed.shape[0]):
        molecule = cell // k
        others = [molecule * k + j for j in range(k) if molecule * k + j != cell]
        denominator = exp_b[others].sum()
        rates[cell] = obs_b[others].sum() / denominator if denominator > 0 else 0.0
    return exposure * rates[:, None]


# --- (f) Benjamini-Hochberg ----------------------------------------------------------------------


def benjamini_hochberg(p_values: np.ndarray) -> np.ndarray:
    """BH-adjusted p-values (step-up), same order as the input."""
    p = np.asarray(p_values, dtype=float)
    n = p.size
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    adjusted = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.minimum(adjusted, 1.0)
    return out


# --- (b) self-controlled comparison --------------------------------------------------------------


def _window_counts(
    event_member: np.ndarray,
    event_week: np.ndarray,
    member: np.ndarray,
    lo: np.ndarray,
    hi: np.ndarray,
) -> np.ndarray:
    """Events of each member with lo <= week <= hi (vectorized with a sorted key)."""
    key = np.sort(event_member.astype(np.int64) * 1024 + event_week)
    left = np.searchsorted(key, member.astype(np.int64) * 1024 + lo, side="left")
    right = np.searchsorted(key, member.astype(np.int64) * 1024 + hi, side="right")
    counts: np.ndarray = right - left
    return counts


def self_controlled(
    rep: Replicate, sw: Switches, outcomes: Outcomes, names: tuple[str, ...]
) -> Alarms:
    """Method (b) on the given outcomes; BH across cells x outcomes at each look."""
    k = len(c.MANUFACTURERS)
    w = c.SELF_CONTROL_WEEKS
    pharm = sw.label == CLASS_PHARMACY
    member, week = sw.member[pharm], sw.week[pharm]
    onto = sw.molecule[pharm] * k + sw.to_mfr[pharm]
    after = {
        n: _window_counts(outcomes.member[n], outcomes.week[n], member, week + 1, week + w)
        for n in names
    }
    before = {
        n: _window_counts(outcomes.member[n], outcomes.week[n], member, week - w, week - 1)
        for n in names
    }
    alarms: Alarms = {}
    for look in LOOKS:
        usable = (week + w <= look) & (week - w >= 0)
        p_values: list[float] = []
        cells: list[int] = []
        for name in names:
            a = np.bincount(onto[usable], weights=after[name][usable], minlength=rep.n_cells)
            b = np.bincount(onto[usable], weights=before[name][usable], minlength=rep.n_cells)
            for cell in range(rep.n_cells):
                molecule = cell // k
                others = [molecule * k + j for j in range(k) if molecule * k + j != cell]
                a_o, b_o = a[others].sum(), b[others].sum()
                n_cell = int(a[cell] + b[cell])
                if a_o + b_o == 0 or n_cell == 0:
                    p_values.append(1.0)
                else:
                    pi0 = a_o / (a_o + b_o)
                    p_values.append(float(binom.sf(int(a[cell]) - 1, n_cell, pi0)))
                cells.append(cell)
        adjusted = benjamini_hochberg(np.array(p_values))
        for cell, p in zip(cells, adjusted, strict=True):
            if p < c.FDR_Q:
                alarms.setdefault(cell, [])
                if look not in alarms[cell]:
                    alarms[cell].append(look)
    return alarms


# --- (d) sequential monitoring -------------------------------------------------------------------


def sequential(observed: np.ndarray, expected: np.ndarray) -> Alarms:
    """Method (d): CUSUM alarms (restarting) and the first MaxSPRT signal, weeks 26-103.

    lambda0 is the cell's mean expected weekly count in weeks 0-25; h and the MaxSPRT critical
    value come from the precomputed tables (``simulate/tables.py``, D-027)."""
    start = c.MONITOR_START
    lo, hi = c.BASELINE_WEEKS
    alarms: Alarms = {}
    for cell in range(observed.shape[0]):
        found: set[int] = set()
        lambda0 = max(float(np.mean(expected[cell, lo : hi + 1])), cusum.LAMBDA_FLOOR)
        h = tables.cusum_limit(lambda0)
        counts = [int(x) for x in observed[cell, start:]]
        for position in cusum.alarms(counts, cusum.reference_value(lambda0), h):
            found.add(start + position)
        mu = np.cumsum(expected[cell, start:])
        if mu[-1] > 0:
            cv = tables.maxsprt_critical_value(float(mu[-1]))
            observed_cum = [int(x) for x in np.cumsum(observed[cell, start:])]
            signal = maxsprt.first_signal([float(x) for x in mu], observed_cum, cv)
            if signal is not None:
                found.add(start + signal)
        if found:
            alarms[cell] = sorted(found)
    return alarms


# --- (e) empirical Bayes -------------------------------------------------------------------------


def empirical_bayes(observed: np.ndarray, expected: np.ndarray) -> Alarms:
    """Method (e): Gamma-Poisson shrinkage of cumulative O/E across cells at each look."""
    alarms: Alarms = {}
    start = c.MONITOR_START
    for look in LOOKS:
        o = observed[:, start : look + 1].sum(axis=1)
        e = expected[:, start : look + 1].sum(axis=1)
        ok = e > 0
        if ok.sum() < 2:
            continue
        mean = o[ok].sum() / e[ok].sum()
        ratios = o[ok] / e[ok]
        excess = ratios.var() - float(np.mean(mean / e[ok]))
        # Floor (D-027): the prior is never more certain than the pooled rate itself, whose
        # sampling variance is mean / sum(e). Without it, "no detectable heterogeneity" gives a
        # point-mass prior and every cell alarms whenever the pooled rate is above 1 by chance.
        variance = max(excess, max(mean, 1e-9) / float(e[ok].sum()))
        shape, rate = mean**2 / variance, mean / variance
        for cell in np.flatnonzero(ok):
            lower = gamma.ppf(c.EB_QUANTILE, shape + o[cell], scale=1.0 / (rate + e[cell]))
            if lower > 1.0:
                alarms.setdefault(int(cell), []).append(look)
    return alarms


# --- (c) Cox model -------------------------------------------------------------------------------


def spells(rep: Replicate, sw: Switches, outcomes: Outcomes) -> dict[str, np.ndarray]:
    """Manufacturer spells: start week, end week, event flag, cell and how the spell began."""
    k = len(c.MANUFACTURERS)
    order = np.lexsort((rep.fill_week, rep.fill_member))
    member = rep.fill_member[order]
    week = rep.fill_week[order]
    mfr = rep.fill_manufacturer[order]
    mol = rep.fill_molecule[order]
    new_spell = np.ones(member.size, dtype=bool)
    new_spell[1:] = (member[1:] != member[:-1]) | (mfr[1:] != mfr[:-1])
    starts = np.flatnonzero(new_spell)
    ends = np.append(starts[1:], member.size) - 1
    # how each spell began: first fill of the member, or the class of the switch that opened it
    label_of = {
        (int(m), int(w)): int(lab) for m, w, lab in zip(sw.member, sw.week, sw.label, strict=True)
    }
    began = np.array(
        [
            0
            if s == 0 or member[s] != member[s - 1]
            else 1 + label_of.get((int(member[s]), int(week[s])), CLASS_NONE)
            for s in starts
        ]
    )
    # the spell ends with an event if the next fill is a patient-driven switch, or the member
    # has a discontinuation event within 4 weeks after the spell's last fill
    next_patient = np.zeros(starts.size, dtype=bool)
    has_next = (ends + 1 < member.size) & (
        member[np.minimum(ends + 1, member.size - 1)] == member[ends]
    )
    for i in np.flatnonzero(has_next):
        j = ends[i] + 1
        next_patient[i] = label_of.get((int(member[j]), int(week[j]))) == CLASS_PATIENT
    disc_key = set(
        zip(
            outcomes.member["discontinue"].tolist(),
            outcomes.week["discontinue"].tolist(),
            strict=True,
        )
    )
    discontinued = np.array(
        [(int(member[e]), int(week[e]) + c.CYCLE_WEEKS) in disc_key for e in ends]
    )
    end_week = np.where(
        next_patient, week[np.minimum(ends + 1, member.size - 1)], week[ends] + c.CYCLE_WEEKS
    )
    return {
        "start": week[starts],
        "end": end_week,
        "event": next_patient | discontinued,
        "cell": mol[starts] * k + mfr[starts],
        "began": began,
    }


def cox_alarms(rep: Replicate, sw: Switches, outcomes: Outcomes) -> Alarms:
    """Method (c): per molecule and look, Cox model with effect-coded manufacturers (hazard
    ratio of each manufacturer against the average of all), strata = how the spell began; BH
    across cells at each look."""
    import pandas as pd
    from lifelines import CoxPHFitter

    k = len(c.MANUFACTURERS)
    sp = spells(rep, sw, outcomes)
    alarms: Alarms = {}
    for look in c.COX_LOOKS:
        p_values: list[float] = []
        cells: list[int] = []
        for molecule in range(len(rep.molecules)):
            rows = (sp["start"] < look) & (sp["cell"] // k == molecule)
            if rows.sum() < 50:
                continue
            end = np.minimum(sp["end"][rows], look)
            event = sp["event"][rows] & (sp["end"][rows] <= look)
            duration = np.maximum(end - sp["start"][rows], 0.5)
            mfr = sp["cell"][rows] % k
            frame: dict[str, Any] = {"duration": duration, "event": event.astype(int)}
            for j in range(k - 1):
                frame[f"m{j}"] = np.where(mfr == j, 1.0, np.where(mfr == k - 1, -1.0, 0.0))
            frame["began"] = sp["began"][rows]
            df = pd.DataFrame(frame)
            if df["event"].sum() < 5:
                continue
            try:
                model = CoxPHFitter().fit(
                    df, duration_col="duration", event_col="event", strata=["began"]
                )
            except Exception:  # noqa: S112 - a non-converging fit gives no alarm
                continue
            beta = model.params_.to_numpy()
            cov = model.variance_matrix_.to_numpy()
            contrasts = np.vstack([np.eye(k - 1), -np.ones((1, k - 1))])
            for j in range(k):
                estimate = float(contrasts[j] @ beta)
                se = math.sqrt(max(float(contrasts[j] @ cov @ contrasts[j]), 1e-12))
                p_values.append(float(1.0 - _norm_cdf(estimate / se)))
                cells.append(molecule * k + j)
        adjusted = benjamini_hochberg(np.array(p_values))
        for cell, p in zip(cells, adjusted, strict=True):
            if p < c.FDR_Q:
                alarms.setdefault(cell, []).append(look)
    return alarms


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


# --- Composite -----------------------------------------------------------------------------------


def composite(b: Alarms, d: Alarms, e: Alarms) -> Alarms:
    """Flag when (b) alarms, or (d) and (e) both alarm within 8 weeks (at the later week)."""
    out: dict[int, set[int]] = {cell: set(weeks) for cell, weeks in b.items()}
    for cell in set(d) & set(e):
        for wd in d[cell]:
            for we in e[cell]:
                if abs(wd - we) <= c.COMPOSITE_WITHIN_WEEKS:
                    out.setdefault(cell, set()).add(max(wd, we))
    return {cell: sorted(weeks) for cell, weeks in out.items() if weeks}


def run_methods(rep: Replicate, with_cox: bool) -> dict[str, Any]:
    """All methods on one replicate: alarms per method (and on negative controls)."""
    sw = classify_switches(rep)
    outcomes = observed_outcomes(rep, sw)
    exposure = exposure_weeks(rep)
    observed = weekly_counts(outcomes, "switch", rep.n_cells)
    expected = expected_counts(observed, exposure)
    b = self_controlled(rep, sw, outcomes, c.OUTCOMES)
    d = sequential(observed, expected)
    e = empirical_bayes(observed, expected)
    out: dict[str, Any] = {
        "b_self_controlled": b,
        "d_sequential": d,
        "e_empirical_bayes": e,
        "composite": composite(b, d, e),
        "classification": classification_accuracy(sw),
    }
    if with_cox:
        started = time.perf_counter()
        out["c_cox"] = cox_alarms(rep, sw, outcomes)
        out["cox_seconds"] = round(time.perf_counter() - started, 3)
    negative: dict[str, Alarms] = {
        "b_self_controlled": self_controlled(rep, sw, outcomes, c.NEGATIVE_CONTROLS)
    }
    for name in c.NEGATIVE_CONTROLS:
        obs_nc = weekly_counts(outcomes, name, rep.n_cells)
        exp_nc = expected_counts(obs_nc, exposure)
        negative[f"d_sequential_{name}"] = sequential(obs_nc, exp_nc)
        negative[f"e_empirical_bayes_{name}"] = empirical_bayes(obs_nc, exp_nc)
    out["negative_controls"] = negative
    return out
