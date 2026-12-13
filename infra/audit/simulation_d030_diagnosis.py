"""Root cause of D-030: why the v1 simulator's patient-switch rate rises after the baseline.

Owner R-048.C1 asked whether the drift is a simulator bug or intended behavior. This script
re-simulates no-defect replicates of plan v1 with their original seeds (so they are identical to
the grid) and measures, per 4-week block, in the pooled 8 cells:

* the observed patient-driven switch rate per 1,000 member-weeks (method (a) labels);
* the same for the dental negative control (no product affects it; stationary by design);
* the share of filling members who have any switch history, and the share with a pending
  DAW 2 request (state the simulator carries between cycles);
* the number of switches in the first fill cycle (weeks 0-3).

It then recomputes the v1 calibration (observed/expected in the monitoring period, the quantity
D-030 reported) with the baseline moved to weeks 26-51, a period after the start-up transient.
If the monitoring-period O/E falls to about 1, the drift is a start-up transient of the
simulator rather than a trend.

Writes ``results/simulation/v1/d030_diagnosis.json``. Synthetic data and fictional manufacturers
only. Run: ``uv run python infra/audit/simulation_d030_diagnosis.py``
"""

from __future__ import annotations

from typing import Any

import numpy as np

from switchback.provenance import REPO_ROOT, current_provenance, write_results
from switchback.simulate import config as c
from switchback.simulate import runner, signals
from switchback.simulate.dispensing import draw_defect, simulate
from switchback.simulate.population import draw_cohort

OUT = REPO_ROOT / "results" / "simulation" / "v1" / "d030_diagnosis.json"
REPLICATES = 10
BLOCK = 4


def block_rates(counts: np.ndarray, exposure: np.ndarray) -> list[float | None]:
    """Events per 1,000 member-weeks in consecutive 4-week blocks, pooled over cells."""
    out: list[float | None] = []
    for start in range(0, c.WEEKS, BLOCK):
        e = float(exposure[:, start : start + BLOCK].sum())
        o = float(counts[:, start : start + BLOCK].sum())
        out.append(round(1000 * o / e, 4) if e > 0 else None)
    return out


def oe(observed: np.ndarray, exposure: np.ndarray, base: tuple[int, int]) -> float:
    """Monitoring-period (weeks 52-103) O/E with expected from the pooled baseline rate."""
    lo, hi = base
    rate = observed[:, lo : hi + 1].sum() / exposure[:, lo : hi + 1].sum()
    obs = observed[:, 52:].sum()
    exp = exposure[:, 52:].sum() * rate
    return round(float(obs / exp), 4)


def main() -> None:
    episodes, export_end, molecules = runner.base_population()
    per_scenario: dict[str, Any] = {}
    for scenario in c.scenarios():
        if scenario.defect:
            continue
        sums: dict[str, np.ndarray] = {}
        first_cycle_switches = 0
        history_share = np.zeros(c.WEEKS // BLOCK)
        fills_per_block = np.zeros(c.WEEKS // BLOCK)
        for replicate in range(REPLICATES):
            rng = np.random.default_rng([c.MASTER_SEED, scenario.index, replicate])
            cohort = draw_cohort(episodes, molecules, export_end, scenario.population, rng)
            defect = draw_defect(scenario.effect_size, len(molecules), rng)
            rep = simulate(cohort, scenario.churn, defect, rng)
            sw = signals.classify_switches(rep)
            outcomes = signals.observed_outcomes(rep, sw)
            exposure = signals.exposure_weeks(rep)
            for name in ("switch", "dental"):
                counts = signals.weekly_counts(outcomes, name, rep.n_cells)
                sums[name] = sums.get(name, 0) + counts
            sums["exposure"] = sums.get("exposure", 0) + exposure
            first_cycle_switches += int((rep.fill_switched & (rep.fill_week < c.CYCLE_WEEKS)).sum())
            # share of fills by members who already had any switch before this fill
            order = np.lexsort((rep.fill_week, rep.fill_member))
            member = rep.fill_member[order]
            switched = rep.fill_switched[order].astype(int)
            new_member = np.r_[True, member[1:] != member[:-1]]
            running = np.cumsum(switched)
            start_index = np.maximum.accumulate(np.where(new_member, np.arange(member.size), 0))
            before = running - switched - (running[start_index] - switched[start_index])
            had_history = before > 0
            blocks = rep.fill_week[order] // BLOCK
            np.add.at(history_share, blocks, had_history.astype(float))
            np.add.at(fills_per_block, blocks, 1.0)
        exposure = sums["exposure"]
        per_scenario[scenario.label] = {
            "patient_switch_per_1000_member_weeks_by_4wk_block": block_rates(
                sums["switch"], exposure
            ),
            "dental_per_1000_member_weeks_by_4wk_block": block_rates(sums["dental"], exposure),
            "share_of_fills_by_members_with_switch_history_by_4wk_block": [
                round(float(h / f), 4) if f else None
                for h, f in zip(history_share, fills_per_block, strict=True)
            ],
            "switches_in_first_fill_cycle_weeks_0_3": first_cycle_switches,
            "switch_oe_weeks_52_103": {
                "baseline_weeks_0_25_as_v1": oe(sums["switch"], exposure, c.BASELINE_WEEKS),
                "baseline_weeks_26_51_after_transient": oe(sums["switch"], exposure, (26, 51)),
            },
            "dental_oe_weeks_52_103": {
                "baseline_weeks_0_25_as_v1": oe(sums["dental"], exposure, c.BASELINE_WEEKS),
                "baseline_weeks_26_51_after_transient": oe(sums["dental"], exposure, (26, 51)),
            },
        }
    payload = {
        "deviation": "D-030",
        "status": "post-hoc diagnosis of a finding after results (owner R-048.C1); changes no "
        "method, metric or simulator",
        "caveat": "Synthetic data and fictional manufacturers only.",
        "replicates_per_no_defect_scenario": REPLICATES,
        "scenarios": per_scenario,
    }
    write_results(OUT, payload, current_provenance(seeds={"master": c.MASTER_SEED}))
    print(f"wrote {OUT.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
