"""MGPS on synthetic data with a known prior (R cross-check: ``tests/r/``)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from switchback.signals import mgps

TRUE = mgps.Theta(alpha1=0.2, beta1=0.1, alpha2=2.0, beta2=4.0, p=0.3)


def _simulate(cells: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    e = rng.gamma(2.0, 1.0, cells)
    first = rng.random(cells) < TRUE.p
    lam = np.where(first, rng.gamma(TRUE.alpha1, 1 / TRUE.beta1, cells),
                   rng.gamma(TRUE.alpha2, 1 / TRUE.beta2, cells))  # fmt: skip
    return rng.poisson(lam * e), e


def test_marginal_is_a_probability_distribution() -> None:
    n = np.arange(0, 400, dtype=float)
    for e in (0.3, 2.0, 15.0):
        a = np.exp(mgps.log_nbinom(n, np.full_like(n, e), 2.0, 4.0)).sum()
        assert a == pytest.approx(1.0, abs=1e-9)
    # truncated likelihood: probabilities over N >= 1 sum to one
    nll = [mgps.neg_log_likelihood(TRUE, [k], [2.0], n_star=1) for k in range(1, 400)]
    assert sum(math.exp(-v) for v in nll) == pytest.approx(1.0, abs=1e-6)


def test_fit_recovers_the_prior_and_beats_the_truth() -> None:
    n, e = _simulate(5000, seed=1)
    theta = mgps.fit(n, e)
    assert mgps.neg_log_likelihood(theta, n, e) <= mgps.neg_log_likelihood(TRUE, n, e) + 1e-6
    assert theta.p == pytest.approx(TRUE.p, abs=0.08)
    assert theta.alpha1 / theta.beta1 == pytest.approx(TRUE.alpha1 / TRUE.beta1, rel=0.3)
    assert theta.alpha2 / theta.beta2 == pytest.approx(TRUE.alpha2 / TRUE.beta2, rel=0.15)


def test_posterior_summaries_match_sampling() -> None:
    n, e = 6.0, 1.5
    q = mgps.qn(TRUE, n, e)
    rng = np.random.default_rng(3)
    size = 400_000
    first = rng.random(size) < q
    lam = np.where(first, rng.gamma(TRUE.alpha1 + n, 1 / (TRUE.beta1 + e), size),
                   rng.gamma(TRUE.alpha2 + n, 1 / (TRUE.beta2 + e), size))  # fmt: skip
    assert mgps.ebgm(TRUE, n, e) == pytest.approx(math.exp(np.log(lam).mean()), rel=0.01)
    assert mgps.eb_quantile(TRUE, n, e) == pytest.approx(np.percentile(lam, 5), rel=0.01)
    assert mgps.posterior_cdf(mgps.eb_quantile(TRUE, n, e), TRUE, n, e) == pytest.approx(0.05)


def test_qn_bayes_rule() -> None:
    # With equal components the weight stays at the prior weight.
    same = mgps.Theta(1.0, 1.0, 1.0, 1.0, 0.3)
    assert mgps.qn(same, 4, 2.0) == pytest.approx(0.3)


def test_rules() -> None:
    assert mgps.fires(2.0, 3)
    assert not mgps.fires(2.5, 2)
    assert not mgps.fires(1.9, 10)
    assert mgps.fires(1.6, 3, threshold=mgps.SA1_THRESHOLDS[0])
    assert not mgps.fires(2.9, 3, threshold=mgps.SA1_THRESHOLDS[1])
