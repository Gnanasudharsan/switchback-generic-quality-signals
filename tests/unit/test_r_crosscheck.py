"""Python MGPS and MaxSPRT agree with R openEBGM and Sequential (R-027.4).

Reads the committed synthetic inputs and R outputs (``tests/r/``; regenerate with
``uv run python infra/audit/r_crosscheck.py``, which needs Docker), so CI needs no R.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from switchback.signals import maxsprt, mgps

R_DIR = Path(__file__).resolve().parents[1] / "r"
INPUTS = json.loads((R_DIR / "inputs.json").read_text())
R_OUT = json.loads((R_DIR / "r_output.json").read_text())
N, E = INPUTS["cells"]["N"], INPUTS["cells"]["E"]
THETA = mgps.Theta(*INPUTS["theta"])


def test_likelihoods_match_openebgm() -> None:
    assert mgps.neg_log_likelihood(THETA, N, E) == pytest.approx(R_OUT["negLLzero"], abs=1e-8)
    assert mgps.neg_log_likelihood(THETA, N, E, n_star=1) == pytest.approx(
        R_OUT["negLL_nstar1"], abs=1e-8
    )


def test_posterior_summaries_match_openebgm() -> None:
    q = R_OUT["queries"]
    for i, (n, e) in enumerate(zip(q["N"], q["E"], strict=True)):
        assert mgps.qn(THETA, n, e) == pytest.approx(q["Qn"][i], abs=1e-12)
        assert mgps.ebgm(THETA, n, e) == pytest.approx(q["EBGM"][i], abs=1e-7)  # R: 8 digits
        assert mgps.eb_quantile(THETA, n, e) == pytest.approx(q["EB05"][i], abs=1e-6)  # R: 7


def test_fit_reaches_at_least_the_r_likelihood() -> None:
    r_trunc = R_OUT["fit_nstar1"]["negLL"]
    python_trunc = mgps.neg_log_likelihood(mgps.fit(N, E, n_star=1), N, E, n_star=1)
    assert python_trunc <= r_trunc + 1e-6


@pytest.mark.parametrize("row", R_OUT["maxsprt"], ids=lambda r: f"T={r['T']}")
def test_maxsprt_critical_values_match_sequential(row: dict[str, float]) -> None:
    assert maxsprt.critical_value(row["T"]) == pytest.approx(row["cv"], abs=1e-6)
