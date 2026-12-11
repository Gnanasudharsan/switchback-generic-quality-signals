"""Cross-check MGPS and MaxSPRT against R openEBGM and Sequential in Docker (R-027.4).

1. Writes seeded synthetic inputs to ``tests/r/inputs.json`` (no real data).
2. Runs ``tests/r/crosscheck.R`` in ``rocker/r-ver`` (CRAN snapshot fixed by the image), which
   writes ``tests/r/r_output.json`` with the R and package versions.
3. Compares with the Python implementation and writes ``results/r_crosscheck.json``.

``tests/unit/test_r_crosscheck.py`` repeats step 3 from the committed files, so CI checks the
agreement without Docker.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import numpy as np

from switchback.provenance import current_provenance, write_results
from switchback.signals import maxsprt, mgps

ROOT = Path(__file__).resolve().parents[2]
IMAGE = "rocker/r-ver:4.4.2@sha256:df26749182af64d5263bf64149d51a427b476ed28c4e046997143be3f97fdd7c"
SEED = 20261211
HORIZONS = [1.0, 2.0, 5.0, 10.0, 20.0, 50.0]
THETA = mgps.Theta(0.2, 0.1, 2.0, 4.0, 0.3)
THETA_INIT = [[0.2, 0.1, 2.0, 4.0, 1 / 3], [0.1, 0.1, 1.0, 1.0, 0.5], [0.5, 0.5, 2.0, 2.0, 0.2]]


def make_inputs() -> dict[str, Any]:
    """Synthetic cells drawn from a known two-gamma prior, plus posterior query points."""
    rng = np.random.default_rng(SEED)
    cells = 3000
    e = rng.gamma(2.0, 1.0, cells)
    first = rng.random(cells) < THETA.p
    lam = np.where(first, rng.gamma(THETA.alpha1, 1 / THETA.beta1, cells),
                   rng.gamma(THETA.alpha2, 1 / THETA.beta2, cells))  # fmt: skip
    n = rng.poisson(lam * e)
    queries_n = [0, 1, 3, 3, 5, 10, 25, 60]
    queries_e = [0.5, 0.2, 0.4, 3.0, 1.0, 2.0, 4.0, 10.0]
    return {
        "seed": SEED,
        "cells": {"N": [int(x) for x in n], "E": [round(float(x), 10) for x in e]},
        "theta": [THETA.alpha1, THETA.beta1, THETA.alpha2, THETA.beta2, THETA.p],
        "theta_init": THETA_INIT,
        "queries": {"N": queries_n, "E": queries_e},
        "maxsprt_horizons": HORIZONS,
    }


def run_r() -> None:
    """Install the two packages and run the R script in the container."""
    script = (
        "set -o pipefail; "
        'Rscript -e \'install.packages(c("jsonlite","openEBGM","Sequential"), quiet=TRUE)\' '
        "> /tmp/install.log 2>&1 || { tail -20 /tmp/install.log; exit 1; }; "
        "Rscript tests/r/crosscheck.R"
    )
    subprocess.run(  # noqa: S603 - fixed command
        ["docker", "run", "--rm", "-v", f"{ROOT}:/work", "-w", "/work", IMAGE,  # noqa: S607
         "bash", "-c", script],
        check=True,
    )  # fmt: skip


def compare(inputs: dict[str, Any], r: dict[str, Any]) -> dict[str, Any]:
    """Python values next to R values, with absolute differences."""
    n, e = inputs["cells"]["N"], inputs["cells"]["E"]
    theta = mgps.Theta(*inputs["theta"])
    rows: dict[str, Any] = {}
    rows["negLLzero"] = _pair(mgps.neg_log_likelihood(theta, n, e), r["negLLzero"])
    rows["negLL_nstar1"] = _pair(mgps.neg_log_likelihood(theta, n, e, n_star=1), r["negLL_nstar1"])
    q = r["queries"]
    rows["queries"] = []
    for i, (qn_, qe) in enumerate(zip(q["N"], q["E"], strict=True)):
        rows["queries"].append({
            "N": qn_, "E": qe,
            "Qn": _pair(mgps.qn(theta, qn_, qe), q["Qn"][i]),
            "EBGM": _pair(mgps.ebgm(theta, qn_, qe), q["EBGM"][i]),
            "EB05": _pair(mgps.eb_quantile(theta, qn_, qe), q["EB05"][i]),
        })  # fmt: skip
    py_zero = mgps.fit(n, e)
    py_trunc = mgps.fit(n, e, n_star=1)
    rows["fit_zeroes"] = {
        "python_theta": list(vars(py_zero).values()),
        "r_theta": [_number(x) for x in r["fit_zeroes"]["theta"]],
        "r_starts_converged": r["fit_zeroes"]["starts_converged"],
        "negLL": _pair(mgps.neg_log_likelihood(py_zero, n, e), r["fit_zeroes"]["negLL"]),
    }
    rows["fit_nstar1"] = {
        "python_theta": list(vars(py_trunc).values()),
        "r_theta": [_number(x) for x in r["fit_nstar1"]["theta"]],
        "r_starts_converged": r["fit_nstar1"]["starts_converged"],
        "negLL": _pair(mgps.neg_log_likelihood(py_trunc, n, e, n_star=1), r["fit_nstar1"]["negLL"]),
    }
    for key in ("fit_zeroes", "fit_nstar1"):
        pair = rows[key]["negLL"]
        rows[key]["python_at_least_as_good"] = (
            pair["r"] is None or pair["python"] <= pair["r"] + 1e-6
        )
    rows["maxsprt_cv"] = [
        {"T": m["T"], **_pair(maxsprt.critical_value(m["T"]), m["cv"])} for m in r["maxsprt"]
    ]
    return rows


def _number(value: Any) -> float | None:
    """R writes NA and Inf as strings; those become None."""
    return float(value) if isinstance(value, int | float) else None


def _pair(python: float, r_value: Any) -> dict[str, Any]:
    r_number = _number(r_value)
    diff = abs(python - r_number) if r_number is not None else None
    return {"python": python, "r": r_number, "abs_diff": diff}


def main() -> None:
    inputs = make_inputs()
    (ROOT / "tests" / "r" / "inputs.json").write_text(json.dumps(inputs) + "\n")
    run_r()
    r = json.loads((ROOT / "tests" / "r" / "r_output.json").read_text())
    comparison = compare(inputs, r)
    payload = {"image": IMAGE, "r_versions": r["versions"], "comparison": comparison}
    provenance = current_provenance(source_versions={"docker_image": IMAGE, **r["versions"]},
                                    seeds={"inputs": SEED})  # fmt: skip
    write_results(ROOT / "results" / "r_crosscheck.json", payload, provenance)
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
