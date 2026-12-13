"""S3b: continuous Poisson MaxSPRT with exact critical values (protocol Section 6, ADR 0002).

With expected count mu and observed count c, LLR = (mu - c) + c * ln(c / mu) when c > mu, else 0.
Between events the LLR falls (mu grows, c is fixed), so a signal can only start at an event.
With c = k events, LLR >= CV holds for mu <= a_k, the smaller root of (mu - k) + k ln(k/mu) = CV.
So under H0 (a unit-rate Poisson process on the mu scale) no signal by surveillance length T
means N(min(a_k, T)) < k for every k >= M (the first k with a_k > T is checked at T). That
probability is computed exactly by propagating the Poisson count distribution across the
increasing times a_k. The critical value solves alpha(CV) = 0.05 by bisection.

Checked in tests by Monte Carlo (type I error at the solved CV). The published-table oracle
(Kulldorff & Silva 2017, Table 1) is pending: the full text could not be retrieved on 2026-12-11.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.optimize import brentq
from scipy.stats import poisson


def llr(expected: float, observed: float) -> float:
    """Poisson MaxSPRT log-likelihood ratio."""
    if observed <= expected or expected <= 0:
        return 0.0
    return (expected - observed) + observed * math.log(observed / expected)


def boundary(k: int, cv: float) -> float:
    """a_k: the largest expected count at which k events give LLR >= cv (0 if none)."""
    if k <= 0:
        return 0.0

    def gap(mu: float) -> float:
        return llr(mu, k) - cv

    if gap(1e-12) < 0:
        return 0.0
    return float(brentq(gap, 1e-12, float(k) - 1e-12))


def type_one_error(cv: float, horizon: float, min_events: int = 1) -> float:
    """P(signal by expected count ``horizon`` | H0) for critical value ``cv``."""
    times: list[tuple[float, int]] = []
    k = min_events
    while True:
        a = boundary(k, cv)
        if a > horizon:
            # Surveillance ends at the horizon: k events by then still signal (a_k > horizon).
            # Larger k need even more events, so N(horizon) < k covers them all.
            times.append((horizon, k))
            break
        if a > 0:
            times.append((a, k))
        k += 1
        if k > 10_000:
            break
    # dist[n] = P(N(t) = n and no signal so far), for n below the current limit. Each step
    # convolves dist with the Poisson pmf of the step (one numpy array; terms whose pmf
    # underflows to 0.0 are dropped, which changes nothing numerically). D-024: the earlier
    # pure-Python double loop gave the same numbers but grew roughly with the cube of horizon.
    dist = np.array([1.0])
    t_prev = 0.0
    for t, limit in times:
        pmf = poisson.pmf(np.arange(limit), t - t_prev)
        nonzero = np.flatnonzero(pmf)
        pmf = pmf[: nonzero[-1] + 1] if nonzero.size else pmf[:1]
        dist = np.convolve(dist, pmf)[:limit]
        if dist.size < limit:
            dist = np.pad(dist, (0, limit - dist.size))
        t_prev = t
    return float(1.0 - dist.sum())


def critical_value(horizon: float, alpha: float = 0.05, min_events: int = 1) -> float:
    """CV such that the type I error over expected count ``horizon`` equals ``alpha``."""
    return float(
        brentq(lambda cv: type_one_error(cv, horizon, min_events) - alpha, 1e-6, 20.0, xtol=1e-9)
    )


def first_signal(expected_cumulative: list[float], observed_cumulative: list[int],
                 cv: float, min_events: int = 1) -> int | None:  # fmt: skip
    """First position (0-based week) where the cumulative LLR reaches ``cv`` with >= M events."""
    for position, (mu, c) in enumerate(zip(expected_cumulative, observed_cumulative, strict=True)):
        if c >= min_events and llr(mu, c) >= cv:
            return position
    return None
