"""MGPS (DuMouchel 1999): empirical Bayes disproportionality for SA8 and the S2 part of SA1.

Each cell (firm, ingredient, 13-week block) has an observed count N and an expected count E
(the same E as the information component, ``disproportionality.Table2x2.expected``). The ratio
lambda = mu / E has a prior that is a mixture of two gamma distributions,

    pi * Gamma(alpha1, beta1) + (1 - pi) * Gamma(alpha2, beta2)   (shape, rate),

so N given E has a mixture of two negative binomials as its marginal. The five hyperparameters
theta = (alpha1, beta1, alpha2, beta2, pi) are fitted by maximum likelihood over all cells of a
block (protocol SA8), with shapes and rates bounded to [1e-5, 1e4] (L-BFGS-B on the log scale,
several fixed starting points, best likelihood kept). The posterior of lambda is again a
two-gamma mixture with weight Qn on the first component; EBGM = exp(E[log lambda]) and EB05
is the posterior 5th percentile.

Rules: SA8 fires when EB05 >= 2 and N >= 3; SA1 replaces the S2 rule with EB05 >= 1.5 and >= 3
(N >= 3 kept, as in S2 and SA8). Checked against the R package openEBGM on shared synthetic
inputs (``tests/r/``, ``results/r_crosscheck.json``).

``n_star`` follows openEBGM: with ``n_star=None`` every cell is used (zeros included, plain
likelihood, openEBGM ``negLLzero``); with ``n_star=k`` only cells with N >= k are used and each
component is truncated at k (openEBGM ``negLL``, default ``N_star = 1``). The primary setting
for SA8 is ``n_star=None``, since the protocol fits "over all (firm, ingredient) cells".
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq, minimize
from scipy.special import digamma, expit, gammaln, logit
from scipy.stats import gamma

SA8_THRESHOLD = 2.0
SA1_THRESHOLDS = (1.5, 3.0)
MIN_N = 3
PARAM_BOUNDS = (1e-5, 1e4)  # shape and rate kept in a range where gammaln stays precise
DEFAULT_STARTS: tuple[tuple[float, float, float, float, float], ...] = (
    (0.2, 0.1, 2.0, 4.0, 1 / 3),
    (0.1, 0.1, 1.0, 1.0, 0.5),
    (0.5, 0.5, 2.0, 2.0, 0.2),
    (1.0, 1.0, 3.0, 3.0, 0.1),
)


@dataclass(frozen=True)
class Theta:
    """Hyperparameters of the two-gamma prior (shape, rate, shape, rate, weight)."""

    alpha1: float
    beta1: float
    alpha2: float
    beta2: float
    p: float


def log_nbinom(n: np.ndarray, e: np.ndarray, alpha: float, beta: float) -> np.ndarray:
    """log P(N = n | E) for lambda ~ Gamma(alpha, rate beta): negative binomial."""
    value: np.ndarray = (
        gammaln(alpha + n)
        - gammaln(alpha)
        - gammaln(n + 1)
        + n * np.log(e / (e + beta))
        + alpha * np.log(beta / (e + beta))
    )
    return value


def _log_marginal_parts(theta: Theta, n: np.ndarray, e: np.ndarray) -> tuple[np.ndarray, ...]:
    first = math.log(theta.p) + log_nbinom(n, e, theta.alpha1, theta.beta1)
    second = math.log1p(-theta.p) + log_nbinom(n, e, theta.alpha2, theta.beta2)
    return first, second


def _log_below(n_star: int, e: np.ndarray, alpha: float, beta: float) -> np.ndarray:
    """log P(N < n_star | E) for one gamma component."""
    counts = [log_nbinom(np.full_like(e, k), e, alpha, beta) for k in range(n_star)]
    below: np.ndarray = np.logaddexp.reduce(np.vstack(counts), axis=0)
    return below


def neg_log_likelihood(
    theta: Theta, n: Sequence[float], e: Sequence[float], n_star: int | None = None
) -> float:
    """Negative log marginal likelihood of the cells.

    With ``n_star``, each gamma component's negative binomial is truncated at ``n_star``
    separately (DuMouchel & Pregibon 2001; openEBGM ``negLL``). Without it, every cell is used
    with the plain mixture (openEBGM ``negLLzero``).
    """
    n_arr, e_arr = np.asarray(n, dtype=float), np.asarray(e, dtype=float)
    if n_star is not None:
        keep = n_arr >= n_star
        n_arr, e_arr = n_arr[keep], e_arr[keep]
    first, second = _log_marginal_parts(theta, n_arr, e_arr)
    if n_star is not None and n_star > 0:
        first = first - np.log1p(-np.exp(_log_below(n_star, e_arr, theta.alpha1, theta.beta1)))
        second = second - np.log1p(-np.exp(_log_below(n_star, e_arr, theta.alpha2, theta.beta2)))
    return float(-np.logaddexp(first, second).sum())


def _unpack(x: np.ndarray) -> Theta:
    a1, b1, a2, b2 = np.exp(x[:4])
    return Theta(float(a1), float(b1), float(a2), float(b2), float(expit(x[4])))


def fit(
    n: Sequence[float],
    e: Sequence[float],
    n_star: int | None = None,
    starts: Sequence[tuple[float, float, float, float, float]] = DEFAULT_STARTS,
) -> Theta:
    """Maximum-likelihood hyperparameters, best of several starting points (deterministic)."""
    best: tuple[float, Theta] | None = None
    for start in starts:
        x0 = np.array([*np.log(start[:4]), logit(start[4])])
        low, high = math.log(PARAM_BOUNDS[0]), math.log(PARAM_BOUNDS[1])
        result = minimize(
            lambda x: neg_log_likelihood(_unpack(x), n, e, n_star),
            x0,
            method="L-BFGS-B",
            bounds=[(low, high)] * 4 + [(-12.0, 12.0)],
            options={"maxiter": 5_000, "ftol": 1e-13, "gtol": 1e-9},
        )
        theta = _unpack(result.x)
        value = neg_log_likelihood(theta, n, e, n_star)
        if math.isfinite(value) and (best is None or value < best[0]):
            best = (value, theta)
    if best is None:
        raise ValueError("MGPS fit failed from every starting point")
    return best[1]


def qn(theta: Theta, n: float, e: float) -> float:
    """Posterior weight of the first gamma component."""
    first, second = _log_marginal_parts(theta, np.array([n]), np.array([e]))
    return float(np.exp(first - np.logaddexp(first, second))[0])


def ebgm(theta: Theta, n: float, e: float) -> float:
    """Empirical Bayes geometric mean, exp(E[log lambda | N, E])."""
    q = qn(theta, n, e)
    mean_log = q * (digamma(theta.alpha1 + n) - math.log(theta.beta1 + e)) + (1 - q) * (
        digamma(theta.alpha2 + n) - math.log(theta.beta2 + e)
    )
    return float(math.exp(mean_log))


def posterior_cdf(x: float, theta: Theta, n: float, e: float) -> float:
    """P(lambda <= x | N, E) under the two-gamma posterior."""
    q = qn(theta, n, e)
    first = gamma.cdf(x, a=theta.alpha1 + n, scale=1 / (theta.beta1 + e))
    second = gamma.cdf(x, a=theta.alpha2 + n, scale=1 / (theta.beta2 + e))
    return float(q * first + (1 - q) * second)


def eb_quantile(theta: Theta, n: float, e: float, prob: float = 0.05) -> float:
    """Posterior quantile of lambda (EB05 for prob = 0.05)."""
    high = 1.0
    while posterior_cdf(high, theta, n, e) < prob:
        high *= 2.0
    return float(brentq(lambda x: posterior_cdf(x, theta, n, e) - prob, 0.0, high, xtol=1e-12))


def fires(eb05: float, n: int, threshold: float = SA8_THRESHOLD) -> bool:
    """MGPS rule: EB05 >= threshold and N >= 3."""
    return n >= MIN_N and eb05 >= threshold
