"""S3: Poisson CUSUM on weekly attributed counts (protocol Section 6, ADR 0002).

lambda0 = mean weekly count in baseline B (floor 0.1); the chart is designed to detect
lambda1 = 2 * lambda0, with reference value k = (lambda1 - lambda0) / ln(lambda1 / lambda0).
S_t = max(0, S_{t-1} + x_t - k); an alarm is raised when S_t >= h. The decision limit h is
chosen by seeded simulation as the smallest value on a 0.01 grid whose in-control average run
length (ARL0) is at least the target (104 weeks primary; 52 and 208 in SA1).
"""

from __future__ import annotations

import math

import numpy as np

LAMBDA_FLOOR = 0.1
SEED = 20261208


def reference_value(lambda0: float) -> float:
    """k for detecting a doubling of the rate."""
    lambda1 = 2.0 * lambda0
    return (lambda1 - lambda0) / math.log(lambda1 / lambda0)


def baseline_rate(baseline_counts: list[int]) -> float:
    """Mean weekly count in B, floored at 0.1."""
    mean = sum(baseline_counts) / len(baseline_counts) if baseline_counts else 0.0
    return max(mean, LAMBDA_FLOOR)


def alarms(counts: list[int], k: float, h: float) -> list[int]:
    """Positions (0-based) where the chart signals; the statistic restarts at 0 after an alarm."""
    found: list[int] = []
    s = 0.0
    for position, x in enumerate(counts):
        s = max(0.0, s + x - k)
        if s >= h:
            found.append(position)
            s = 0.0
    return found


def run_lengths(
    lambda0: float, k: float, h: float, n_runs: int, max_len: int, seed: int
) -> np.ndarray:
    """Simulated in-control run lengths (censored at ``max_len``)."""
    rng = np.random.default_rng(seed)
    s = np.zeros(n_runs)
    length = np.full(n_runs, max_len, dtype=float)
    alive = np.ones(n_runs, dtype=bool)
    for t in range(1, max_len + 1):
        x = rng.poisson(lambda0, size=n_runs)
        s = np.maximum(0.0, s + x - k)
        hit = alive & (s >= h)
        length[hit] = t
        alive &= ~hit
        if not alive.any():
            break
    return length


def arl0(lambda0: float, h: float, n_runs: int = 4000, seed: int = SEED) -> float:
    """Simulated in-control ARL for a decision limit h."""
    k = reference_value(lambda0)
    return float(run_lengths(lambda0, k, h, n_runs, max_len=50_000, seed=seed).mean())


def decision_limit(lambda0: float, target_arl: float = 104.0, n_runs: int = 4000) -> float:
    """Smallest h (0.01 grid) with simulated ARL0 >= target, by bisection; seeded."""
    low, high = 0.0, 1.0
    while arl0(lambda0, high, n_runs) < target_arl:
        high *= 2.0
    while high - low > 0.01:
        middle = (low + high) / 2.0
        if arl0(lambda0, middle, n_runs) >= target_arl:
            high = middle
        else:
            low = middle
    return round(math.ceil(high * 100) / 100, 2)
