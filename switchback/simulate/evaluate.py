"""Evaluation of the Monte Carlo replicates (plan section 7).

Refuses to run unless the runner wrote ``COMPLETE``. Writes ``evaluation.json`` (with provenance)
and one power-curve chart per method in ``results/simulation/v1/`` or ``results/simulation/v2/``
(plan version, D-032). Plan v2 adds the family-wise failure rule (v2 section 2).
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from switchback.models import wilson
from switchback.provenance import REPO_ROOT, current_provenance, write_results
from switchback.simulate import config as c
from switchback.simulate.runner import COMPLETE, REPLICATE_DIR

RESULTS = REPO_ROOT / "results" / "simulation" / c.RESULTS_SUBDIR
METHODS = ("b_self_controlled", "c_cox", "d_sequential", "e_empirical_bayes", "composite")
MONITORED_YEARS = (c.WEEKS - c.MONITOR_START) / 52.0
CAVEAT = (
    "Synthetic data only: Synthea members and fictional manufacturers. Signals are for review, "
    "not evidence of a quality defect. Nothing here concerns a real manufacturer."
)


def load_replicates(directory: Path = REPLICATE_DIR) -> dict[str, list[dict[str, Any]]]:
    rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for path in sorted(directory.glob("*.jsonl")):
        for line in path.read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                rows[row["scenario"]].append(row)
    return rows


def _alarm_cells(alarms: dict[str, list[int]], lo: int, hi: int) -> set[int]:
    return {int(cell) for cell, weeks in alarms.items() if any(lo <= w <= hi for w in weeks)}


def _alarm_weeks(alarms: dict[str, list[int]], exclude: int | None) -> int:
    """Alarm weeks in the monitored period on every cell except ``exclude`` (D-028)."""
    return sum(
        sum(1 for w in weeks if c.MONITOR_START <= w <= c.WEEKS - 1)
        for cell, weeks in alarms.items()
        if exclude is None or int(cell) != exclude
    )


def null_summary(scenarios: dict[str, Any]) -> dict[str, Any]:
    """Per method, pooled over the 9 no-defect scenarios (D-028)."""
    out: dict[str, Any] = {}
    nulls = [entry for entry in scenarios.values() if entry["effect_size"] == 1.0]
    for method in METHODS:
        metrics = [e["methods"][method] for e in nulls if e["methods"].get(method)]
        if not metrics:
            continue
        n = sum(m["replicates"] for m in metrics)
        hits = sum(m["family_wise_false_alarm"]["replicates_with_any_alarm"] for m in metrics)
        out[method] = {
            "replicates": n,
            "replicates_with_any_alarm": hits,
            "family_wise_rate": hits / n,
            "wilson95": wilson(hits, n),
            "false_alarms_per_cell_year_mean_of_scenarios": float(
                np.mean([m["false_alarms_per_cell_year"] for m in metrics])
            ),
        }
        if c.FAMILY_WISE_FAIL is not None:
            out[method]["fails_family_wise_rule"] = hits / n > c.FAMILY_WISE_FAIL
    return out


def median_ci(values: list[float], seed: int = c.MASTER_SEED) -> list[float] | None:
    """Bootstrap 95% CI of the median (2,000 resamples)."""
    if not values:
        return None
    rng = np.random.default_rng(seed)
    data = np.array(values, dtype=float)
    medians = np.median(rng.choice(data, size=(c.BOOTSTRAP_RESAMPLES, data.size)), axis=1)
    return [float(np.percentile(medians, 2.5)), float(np.percentile(medians, 97.5))]


def method_metrics(rows: list[dict[str, Any]], method: str) -> dict[str, Any] | None:
    """Plan 7 metrics 1-4 for one method in one scenario."""
    rows = [r for r in rows if method in r["alarms"]]
    if not rows:
        return None
    lo, hi = c.DETECTION_WINDOW
    detected = 0
    times: list[float] = []
    false_cells = 0
    false_alarm_weeks = 0
    cell_years = 0.0
    any_alarm = 0
    wrong_cell = 0
    wrong_any = 0
    k = len(c.MANUFACTURERS)
    for row in rows:
        alarms = row["alarms"][method]
        n_cells = len(row["molecules"]) * k
        truth = row["truth"]
        monitored = _alarm_cells(alarms, c.MONITOR_START, c.WEEKS - 1)
        any_alarm += bool(monitored)
        if truth["defect"]:
            cell = int(truth["cell"])
            weeks = [w for w in alarms.get(str(cell), []) if lo <= w <= hi]
            if weeks:
                detected += 1
                times.append(float(min(weeks) - c.DEFECT_START))
            false_cells += len(monitored - {cell})
            false_alarm_weeks += _alarm_weeks(alarms, exclude=cell)
            cell_years += (n_cells - 1) * MONITORED_YEARS
            same_molecule = {cell // k * k + j for j in range(k)} - {cell}
            wrong = _alarm_cells(alarms, lo, hi) & same_molecule
            wrong_cell += len(wrong)
            wrong_any += bool(wrong)
        else:
            false_cells += len(monitored)
            false_alarm_weeks += _alarm_weeks(alarms, exclude=None)
            cell_years += n_cells * MONITORED_YEARS
    n = len(rows)
    out: dict[str, Any] = {
        "replicates": n,
        "false_alarms_per_cell_year": false_cells / cell_years if cell_years else None,
        "false_alarm_weeks_per_cell_year": false_alarm_weeks / cell_years if cell_years else None,
    }
    if rows[0]["truth"]["defect"]:
        out["detection"] = {"detected": detected, "n": n, "rate": detected / n,
                            "wilson95": wilson(detected, n)}  # fmt: skip
        out["time_to_detection_weeks"] = {
            "n": len(times),
            "median": float(np.median(times)) if times else None,
            "iqr": [float(np.percentile(times, 25)), float(np.percentile(times, 75))]
            if times
            else None,
            "median_ci95": median_ci(times),
        }
        out["wrong_cell_alarms"] = {
            "per_replicate": wrong_cell / n,
            "replicates_with_any": wrong_any,
        }
    else:
        out["family_wise_false_alarm"] = {
            "replicates_with_any_alarm": any_alarm,
            "n": n,
            "rate": any_alarm / n,
            "wilson95": wilson(any_alarm, n),
        }
    return out


def negative_control_metrics(rows: list[dict[str, Any]]) -> dict[str, float | None]:
    """Plan 7 metric 6: cells alarming on a negative-control outcome per monitored cell-year."""
    totals: dict[str, int] = defaultdict(int)
    cell_years = 0.0
    for row in rows:
        cell_years += len(row["molecules"]) * len(c.MANUFACTURERS) * MONITORED_YEARS
        for key, alarms in row["alarms"]["negative_controls"].items():
            totals[key] += len(_alarm_cells(alarms, c.MONITOR_START, c.WEEKS - 1))
    return {key: value / cell_years for key, value in sorted(totals.items())}


def classification_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Plan 7 metric 7, pooled."""
    sums: dict[str, int] = defaultdict(int)
    for row in rows:
        for key, value in row["classification"].items():
            sums[key] += value
    patient, pharmacy = sums["true_patient"], sums["true_pharmacy"]
    return {
        **sums,
        "sensitivity_patient": sums["true_patient_classified_patient"] / patient
        if patient
        else None,
        "specificity_patient": 1 - sums["true_pharmacy_classified_patient"] / pharmacy
        if pharmacy
        else None,
        "pharmacy_recall": sums["true_pharmacy_classified_pharmacy"] / pharmacy
        if pharmacy
        else None,
    }


def failure_regions(scenarios: dict[str, Any]) -> list[dict[str, Any]]:
    """Scenarios where a method misses the plan 7 targets."""
    out = []
    for label, entry in scenarios.items():
        for method, m in entry["methods"].items():
            if m is None:
                continue
            reasons = []
            det = m.get("detection")
            if det is not None and det["rate"] < 0.5:
                reasons.append("detection < 50%")
            fa = m.get("false_alarms_per_cell_year")
            if fa is not None and fa > 1:
                reasons.append("false alarms > 1 per cell-year")
            ttd = (m.get("time_to_detection_weeks") or {}).get("median")
            if ttd is not None and ttd > 26:
                reasons.append("median time to detection > 26 weeks")
            fw = m.get("family_wise_false_alarm")
            limit = c.FAMILY_WISE_FAIL
            if limit is not None and fw is not None and fw["rate"] > limit:
                reasons.append("family-wise false alarms > 20% of no-defect replicates")
            if reasons:
                out.append({"scenario": label, "method": method, "reasons": reasons})
    return out


def acceptance(scenarios: dict[str, Any]) -> dict[str, Any]:
    """Ground-truth recovery: composite >= 80% in RR >= 2, N >= 20,000, low churn."""
    checked = {}
    for s in c.scenarios():
        if s.effect_size >= 2 and s.population >= 20_000 and s.churn == "low":
            det = scenarios[s.label]["methods"]["composite"]["detection"]
            checked[s.label] = det["rate"]
    return {"target": 0.8, "composite_detection": checked,
            "met": all(v >= 0.8 for v in checked.values())}  # fmt: skip


def power_curves(scenarios: dict[str, Any], out_dir: Path = RESULTS) -> list[str]:
    """Plan 7 metric 5: detection against RR per population, one panel per churn level."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    files = []
    defect_sizes = [x for x in c.EFFECT_SIZES if x != 1.0]
    for method in METHODS:
        fig, axes = plt.subplots(1, len(c.CHURN_LEVELS), figsize=(12, 3.6), sharey=True)
        for ax, churn in zip(axes, c.CHURN_LEVELS, strict=True):
            for population in c.POPULATIONS:
                ys, lows, highs = [], [], []
                for rr in defect_sizes:
                    label = c.Scenario(0, rr, population, churn).label
                    m = scenarios[label]["methods"].get(method)
                    det = (m or {}).get("detection")
                    ys.append(det["rate"] if det else np.nan)
                    ci = det["wilson95"] if det else [np.nan, np.nan]
                    lows.append(ci[0])
                    highs.append(ci[1])
                ax.plot(defect_sizes, ys, marker="o", label=f"{population:,} members")
                ax.fill_between(defect_sizes, lows, highs, alpha=0.15)
            ax.set_title(f"{churn} supply churn")
            ax.set_xlabel("Planted effect size (RR)")
            ax.set_ylim(0, 1)
            ax.grid(alpha=0.3)
        axes[0].set_ylabel("Detection rate (Wilson 95% CI)")
        axes[-1].legend(fontsize=8)
        fig.suptitle(f"Power curves, method {method} (synthetic data, fictional manufacturers)")
        fig.tight_layout()
        path = out_dir / f"power_curves_{method}.svg"
        out_dir.mkdir(parents=True, exist_ok=True)
        fig.savefig(path)
        plt.close(fig)
        files.append(str(path.relative_to(REPO_ROOT)))
    return files


def evaluate() -> dict[str, Any]:
    if not COMPLETE.exists():
        raise RuntimeError("simulation incomplete: no COMPLETE marker; refusing to evaluate")
    c.check_plan_frozen()
    # Captured before any output is written: the power-curve files would otherwise make the tree
    # look dirty (D-029).
    provenance = current_provenance(seeds={"master": c.MASTER_SEED, "bootstrap": c.MASTER_SEED})
    complete = json.loads(COMPLETE.read_text())
    rows = load_replicates()
    scenarios: dict[str, Any] = {}
    for s in c.scenarios():
        scenario_rows = rows[s.label]
        if len(scenario_rows) != complete["replicates_per_scenario"][s.label]:
            raise RuntimeError(f"{s.label}: replicate count differs from the completion marker")
        scenarios[s.label] = {
            "effect_size": s.effect_size,
            "population": s.population,
            "churn": s.churn,
            "methods": {m: method_metrics(scenario_rows, m) for m in METHODS},
            "negative_controls": negative_control_metrics(scenario_rows),
        }
    by_churn = {
        churn: classification_metrics(
            [r for s in c.scenarios() if s.churn == churn for r in rows[s.label]]
        )
        for churn in c.CHURN_LEVELS
    }
    any_row = next(iter(rows.values()))[0]
    payload = {
        "caveat": CAVEAT,
        "plan_sha256": c.plan_hash(),
        "plan_version": c.PLAN_VERSION,
        "molecules": any_row["molecules"],
        "manufacturers": list(c.MANUFACTURERS),
        "replicates_per_scenario": complete["replicates_per_scenario"],
        "scenarios": scenarios,
        "switch_classification_by_churn": by_churn,
        "no_defect_summary": null_summary(scenarios),
        "failure_regions": failure_regions(scenarios),
        "acceptance": acceptance(scenarios),
        "power_curves": power_curves(scenarios),
    }
    write_results(RESULTS / "evaluation.json", payload, provenance)
    return payload
