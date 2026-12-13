"""Post-hoc diagnostics for the Phase 6 Monte Carlo evaluation (not pre-specified; D-030).

Written after `results/simulation/v1/evaluation.json` showed near-100% family-wise false alarms for
methods (d) and (e). Nothing here changes a method, a metric or the simulator; it only helps read
the pre-specified results:

1. Calibration of expected counts: for the first 10 replicates of every no-defect scenario
   (re-simulated with the same seeds, so identical to the grid), the observed/expected ratio of
   patient-driven switches and of the dental negative control, in the baseline (weeks 0-25) and
   monitoring (weeks 26-103) periods, pooled over the 8 cells.
2. Chance "detection" level: in no-defect replicates, the share of replicates in which a cell
   drawn as in plan 4 (probability proportional to starting share) has an alarm in the detection
   window (weeks 40-91). A defect scenario's detection rate should be read against this level.

Writes `results/simulation/<v1|v2>/posthoc_diagnostics.json` for the plan version selected by
``SWITCHBACK_SIM_PLAN`` (plan v2 section 5 runs it on v2). Run on a clean tree.
"""

from __future__ import annotations

import sys
from typing import Any

import numpy as np

from switchback.models import wilson
from switchback.provenance import REPO_ROOT, current_provenance, write_results
from switchback.simulate import config as c
from switchback.simulate import runner, signals
from switchback.simulate.dispensing import draw_defect, simulate
from switchback.simulate.evaluate import METHODS, load_replicates
from switchback.simulate.population import draw_cohort

OUT = REPO_ROOT / "results" / "simulation" / c.RESULTS_SUBDIR / "posthoc_diagnostics.json"
CALIBRATION_REPLICATES = 10


def calibration() -> dict[str, Any]:
    episodes, export_end, molecules = runner.base_population()
    out: dict[str, Any] = {}
    for scenario in c.scenarios():
        if scenario.defect:
            continue
        sums = {(name, period): [0.0, 0.0] for name in ("switch", "dental") for period in "bm"}
        for replicate in range(CALIBRATION_REPLICATES):
            rng = np.random.default_rng([c.MASTER_SEED, scenario.index, replicate])
            cohort = draw_cohort(episodes, molecules, export_end, scenario.population, rng)
            defect = draw_defect(scenario.effect_size, len(molecules), rng)
            rep = simulate(cohort, scenario.churn, defect, rng)
            switches = signals.classify_switches(rep)
            outcomes = signals.observed_outcomes(rep, switches)
            exposure = signals.exposure_weeks(rep)
            for name in ("switch", "dental"):
                observed = signals.weekly_counts(outcomes, name, rep.n_cells)
                expected = signals.expected_counts(observed, exposure)
                for period, cols in (("b", slice(0, 26)), ("m", slice(c.MONITOR_START, None))):
                    sums[(name, period)][0] += float(observed[:, cols].sum())
                    sums[(name, period)][1] += float(expected[:, cols].sum())
        out[scenario.label] = {
            f"{name}_oe_{'baseline' if period == 'b' else 'monitoring'}": round(o / e, 4)
            for (name, period), (o, e) in sums.items()
        }
    return out


def chance_detection() -> dict[str, Any]:
    rows = load_replicates()
    lo, hi = c.DETECTION_WINDOW
    k = len(c.MANUFACTURERS)
    weights = np.array(c.START_SHARES) / sum(c.START_SHARES)
    out: dict[str, Any] = {}
    for scenario in c.scenarios():
        if scenario.defect:
            continue
        entry: dict[str, Any] = {}
        for method in METHODS:
            scenario_rows = [r for r in rows[scenario.label] if method in r["alarms"]]
            if not scenario_rows:
                continue
            expected_hits = 0.0
            for row in scenario_rows:
                n_molecules = len(row["molecules"])
                alarms = row["alarms"][method]
                for cell in range(n_molecules * k):
                    hit = any(lo <= w <= hi for w in alarms.get(str(cell), []))
                    expected_hits += hit * weights[cell % k] / n_molecules
            n = len(scenario_rows)
            entry[method] = {
                "replicates": n,
                "chance_detection_rate": expected_hits / n,
                "wilson95_approx": wilson(round(expected_hits), n),
            }
        out[scenario.label] = entry
    return out


def main() -> int:
    provenance = current_provenance(seeds={"master": c.MASTER_SEED})
    if not provenance.git_tree_clean:
        print("refusing: the working tree must be clean", file=sys.stderr)
        return 1
    payload = {
        "status": "post hoc, not pre-specified (D-030); no method, metric or simulator change",
        "caveat": "Synthetic data and fictional manufacturers only.",
        "calibration_replicates_per_no_defect_scenario": CALIBRATION_REPLICATES,
        "calibration_oe": calibration(),
        "chance_detection_in_no_defect_replicates": chance_detection(),
    }
    write_results(OUT, payload, provenance)
    print(f"wrote {OUT.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
