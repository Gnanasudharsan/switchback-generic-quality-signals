"""Monte Carlo runner for the Phase 6 grid (plan sections 6 and 8).

- Refuses to start unless ``docs/simulation-plan.md`` matches its frozen SHA-256.
- Replicate *r* of scenario *s* uses ``numpy.random.default_rng([20261213, s, r])``.
- One JSON line per replicate in ``data/staged/simulation/replicates/<scenario>.jsonl``: the ground
  truth, the alarms of every method (and on the negative controls), switch-classification counts
  and timings. Finished replicates are skipped on restart, so a crash costs only the replicate in
  progress.
- Progress goes to ``data/staged/simulation/progress.json``; ``COMPLETE`` is written when every
  replicate of every scenario exists. The evaluation refuses to run without it.

The timing check (plan 6) runs the first 5 replicates of the largest scenario and writes only
their timings; no metric is computed from them.
"""

from __future__ import annotations

import datetime as dt
import json
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np

from switchback.provenance import REPO_ROOT
from switchback.simulate import config as c
from switchback.simulate.dispensing import draw_defect, simulate
from switchback.simulate.population import (
    Episode,
    draw_cohort,
    members_per_molecule,
    read_episodes,
    select_molecules,
)
from switchback.simulate.signals import run_methods

# Plan v1 keeps its original location; plan v2 writes under its own subdirectory (D-032).
SIM_DIR = REPO_ROOT / "data" / "staged" / "simulation" / ("v2" if c.PLAN_VERSION == 2 else "")
REPLICATE_DIR = SIM_DIR / "replicates"
PROGRESS = SIM_DIR / "progress.json"
COMPLETE = SIM_DIR / "COMPLETE"
MEDICATIONS = REPO_ROOT / "data" / "synthea" / "output" / "csv" / "medications.csv"

Log = Callable[[str], None]


@cache
def base_population(path: Path = MEDICATIONS) -> tuple[list[Episode], dt.date, tuple[str, ...]]:
    """Synthea episodes, the export end date and the molecules chosen by the plan 2 rule."""
    episodes, export_end = read_episodes(path)
    chosen = select_molecules(members_per_molecule(episodes))
    molecules = tuple(m for m in chosen.values() if m is not None)
    return episodes, export_end, molecules


def run_replicate(scenario: c.Scenario, replicate: int) -> dict[str, Any]:
    """Simulate one replicate and run every method on it."""
    episodes, export_end, molecules = base_population()
    rng = np.random.default_rng([c.MASTER_SEED, scenario.index, replicate])
    started = time.perf_counter()
    cohort = draw_cohort(episodes, molecules, export_end, scenario.population, rng)
    defect = draw_defect(scenario.effect_size, len(molecules), rng)
    rep = simulate(cohort, scenario.churn, defect, rng)
    simulated = time.perf_counter()
    methods = run_methods(rep, with_cox=replicate < c.COX_REPLICATES)
    finished = time.perf_counter()
    return {
        "scenario": scenario.label,
        "scenario_index": scenario.index,
        "replicate": replicate,
        "truth": defect.as_json(molecules),
        "molecules": list(molecules),
        "members": cohort.size,
        "fills": int(rep.fill_member.size),
        "pharmacies": rep.n_pharmacies,
        "supply_events": rep.supply_events,
        "alarms": {k: v for k, v in methods.items() if k not in ("classification", "cox_seconds")},
        "classification": methods["classification"],
        "seconds": {
            "simulate": round(simulated - started, 3),
            "methods": round(finished - simulated, 3),
            "cox": methods.get("cox_seconds"),
        },
    }


def _path(scenario: c.Scenario) -> Path:
    return REPLICATE_DIR / f"{scenario.label}.jsonl"


def done_replicates(scenario: c.Scenario) -> set[int]:
    path = _path(scenario)
    if not path.exists():
        return set()
    out = set()
    for line in path.read_text().splitlines():
        if line.strip():
            out.add(int(json.loads(line)["replicate"]))
    return out


def _write_progress(done: int, total: int, started: str, note: str) -> None:
    PROGRESS.write_text(
        json.dumps(
            {
                "started_utc": started,
                "updated_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
                "replicates_done": done,
                "replicates_total": total,
                "note": note,
                "plan_sha256": c.plan_hash(),
            },
            indent=2,
        )
    )


def _job(args: tuple[c.Scenario, int]) -> dict[str, Any]:
    return run_replicate(*args)


def run_grid(
    workers: int = 4, log: Log = print, replicates_override: dict[int, int] | None = None
) -> None:
    """Run every missing replicate of every scenario; resumable."""
    c.check_plan_frozen()
    REPLICATE_DIR.mkdir(parents=True, exist_ok=True)
    grid = c.scenarios()
    wanted = {s.index: (replicates_override or {}).get(s.index, s.replicates) for s in grid}
    jobs = [(s, r) for s in grid for r in range(wanted[s.index]) if r not in done_replicates(s)]
    total = sum(wanted.values())
    done = total - len(jobs)
    started = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
    _write_progress(done, total, started, "running")
    log(f"simulation: {len(jobs)} replicates to run, {done} already done, {workers} workers")
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_job, job): job for job in jobs}
        for future in as_completed(futures):
            scenario, _ = futures[future]
            row = future.result()
            with _path(scenario).open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row) + "\n")
            done += 1
            if done % 10 == 0 or done == total:
                _write_progress(done, total, started, "running")
    missing = [s.label for s in grid if len(done_replicates(s)) < wanted[s.index]]
    if missing:
        _write_progress(done, total, started, f"incomplete: {missing[:5]}")
        raise RuntimeError(f"incomplete scenarios: {missing[:5]}")
    COMPLETE.write_text(
        json.dumps(
            {
                "finished_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
                "replicates": total,
                "replicates_per_scenario": {s.label: wanted[s.index] for s in grid},
                "plan_sha256": c.plan_hash(),
                "plan_version": c.PLAN_VERSION,
            },
            indent=2,
        )
    )
    _write_progress(done, total, started, "complete")


def timing_check(log: Log = print) -> dict[str, Any]:
    """Plan 6 timing rule: time the first 5 replicates of the largest scenario (timings only)."""
    c.check_plan_frozen()
    largest = next(
        s
        for s in c.scenarios()
        if s.population == max(c.POPULATIONS) and s.churn == "high" and s.effect_size == 1.0
    )
    seconds = []
    for replicate in range(5):
        row = run_replicate(largest, replicate)
        seconds.append(row["seconds"])
        log(f"timing replicate {replicate}: {row['seconds']}")
    return {"scenario": largest.label, "seconds": seconds}
