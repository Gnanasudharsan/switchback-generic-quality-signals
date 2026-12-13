"""Run the whole backtest (``make backtest``): inputs, units, signals, metrics, results.

Progress is written to ``data/staged/backtest/progress.json`` after every step, and the results
files are written only when every analysis has finished; ``results/backtest/COMPLETE`` marks a
finished run and records its commit. Query results are cached on disk (``warehouse``), so an
interrupted run resumes without re-reading BigQuery, and S1 model fits are skipped when their
detections are cached.

Results never include a behavioral score for a real manufacturer: units carry only public
regulatory facts (recall records, letters, alerts, inspections) and signals for review.
"""

from __future__ import annotations

import datetime as dt
import json
import subprocess
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from statistics import median
from typing import Any

from switchback.backtest import analysis, bq_steps, design, timelines
from switchback.backtest.analysis import Inputs, index_inputs
from switchback.backtest.design import ALL_SPECS, PRIMARY, SPECS_BY_ID
from switchback.backtest.outcomes import SignalResult
from switchback.backtest.units import (
    PATIENT_PERCEPTIBLE,
    BacktestUnit,
    as_date,
    build_sham_units,
    build_units,
    subset_filter,
)
from switchback.backtest.warehouse import (
    STAGE_DIR,
    Row,
    cached_query,
    ingredient_weekly_sql,
    static_inputs,
    weekly_sql,
)
from switchback.provenance import REPO_ROOT, current_provenance, write_results

RESULTS_DIR = REPO_ROOT / "results" / "backtest"
DSC_MATCHES = REPO_ROOT / "results" / "dsc_ingredient_matches.json"
MODELS_BUILD = REPO_ROOT / "results" / "models_build.json"
MANIFEST = REPO_ROOT / "data" / "MANIFEST.json"
SEEDS = {
    "control_selection": 20261208,
    "bootstrap": 20261208,
    "permutation": 20261208,
    "sham_dates": 20261208,
    "cusum_simulation": 20261208,
}
Log = Callable[[str], None]
SignalTable = dict[str, dict[str, SignalResult]]

FIRM_SERIES_PAIRS_SQL = """
SELECT DISTINCT firm_id, ingredient_rxcui
FROM `{project}.sb_staging.stg_faers_firm_series`
"""


class Progress:
    """Step log on disk, so a reader can follow a long run from files."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.state: dict[str, Any] = {"started_utc": _now(), "steps": []}
        self._write()

    def step(self, message: str) -> None:
        self.state["steps"].append({"at_utc": _now(), "step": message})
        self.state["last_step"] = message
        self._write()

    def finish(self, status: str) -> None:
        self.state["status"] = status
        self.state["finished_utc"] = _now()
        self._write()

    def _write(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.state, indent=2))


def _now() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="seconds")


def git_tags_at_head() -> list[str]:
    out = subprocess.run(
        ["git", "tag", "--points-at", "HEAD"],  # noqa: S607 - git from PATH, fixed arguments
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        check=False,
    )
    return sorted(out.stdout.split())


def snapshot_info() -> tuple[str | None, dict[str, str]]:
    """Snapshot start date and source versions from data/MANIFEST.json."""
    if not MANIFEST.exists():
        return None, {}
    manifest = json.loads(MANIFEST.read_text())
    versions = {
        name: str(source.get("source_version"))
        for name, source in manifest.get("sources", {}).items()
    }
    return manifest.get("snapshot_started_utc"), versions


# --- Event flags (subsets) --------------------------------------------------------------------


def dsc_dates(path: Path = DSC_MATCHES) -> dict[str, list[dt.date]]:
    """Ingredient rxcui -> dates of FDA drug safety communications naming it (R-044.2)."""
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing: run the DSC ingestion first (SA3 part b)")
    data = json.loads(path.read_text())
    out: dict[str, list[dt.date]] = defaultdict(list)
    for entry in data["dscs"]:
        for rxcui in entry["matched_rxcuis"]:
            out[rxcui].append(as_date(entry["date"]))
    return dict(out)


def surge(ingredient_all: dict[int, int], windows: design.Windows) -> bool:
    """SA3 (a): mean weekly ingredient count over any 4 consecutive W weeks > 3x the B median."""
    baseline = [
        ingredient_all.get(w, 0) for w in range(windows.baseline[0], windows.baseline[1] + 1)
    ]
    threshold = 3 * median(baseline)
    start, end = windows.detection
    for first in range(start, end - 2):
        span = sum(ingredient_all.get(w, 0) for w in range(first, first + 4))
        if span / 4 > threshold:
            return True
    return False


def event_flags(
    units: list[BacktestUnit],
    data: Inputs,
    too_long_rows: list[Row],
    dscs: dict[str, list[dt.date]],
) -> dict[str, dict[str, bool]]:
    """Per-event booleans for the subset analyses (D-015 lists, SA3, SA5)."""
    too_long_ingredients = {r["ingredient_rxcui"] for r in too_long_rows if r["variant"] == "all"}
    too_long_pairs = {(r["firm_id"], r["ingredient_rxcui"]) for r in too_long_rows}
    flags: dict[str, dict[str, bool]] = {}
    for unit in units:
        if unit.role != "event":
            continue
        ingredient_all = data.ingredient_weekly.get(
            (unit.ingredient_rxcui, unit.t0.isoformat(), "ingredient", "all"), {}
        )
        w_start = unit.t0 + dt.timedelta(weeks=PRIMARY.windows.detection[0])
        dsc_in_w = any(w_start <= d < unit.t0 for d in dscs.get(unit.ingredient_rxcui, []))
        nitrosamine = "nitrosamine impurity" in unit.event.get("reason_categories", [])
        part_a = surge(ingredient_all, PRIMARY.windows)
        flags[unit.matched_set] = {
            "too_long_ingredient": unit.ingredient_rxcui in too_long_ingredients,
            "too_long_series": (unit.firm_id, unit.ingredient_rxcui) in too_long_pairs,
            "publicity_a_ingredient_surge": part_a,
            "publicity_b_dsc": dsc_in_w,
            "publicity_c_nitrosamine": nitrosamine,
            "publicity": part_a or dsc_in_w or nitrosamine,
            "patient_perceptible": unit.event.get("primary_reason_category") in PATIENT_PERCEPTIBLE,
            "s5_resolved": unit.s5_assessable,
        }
    return flags


# --- Main -------------------------------------------------------------------------------------


def build_name(build: tuple[str, str, bool]) -> str:
    recall_set, index, sham = build
    return f"{recall_set}_{index}" + ("_sham" if sham else "")


def run_backtest(
    settings: Any,
    log: Log = print,
    n_resamples: int = 10_000,
    stage_dir: Path = STAGE_DIR,
    results_dir: Path = RESULTS_DIR,
) -> dict[str, Any]:
    """Run every analysis once and write the results files."""
    from switchback.ingest import bq

    client = bq.client_for(settings)
    project = str(client.project)

    def run_query(sql: str) -> list[Row]:
        return [dict(row.items()) for row in client.query(sql).result()]

    progress = Progress(stage_dir / "progress.json")
    progress.step("static inputs")
    static = static_inputs(project, run_query, stage_dir)
    firm_series_pairs = {
        (r["firm_id"], r["ingredient_rxcui"])
        for r in cached_query(
            "firm_series_pairs", FIRM_SERIES_PAIRS_SQL.format(project=project), run_query, stage_dir
        )
    }
    dscs = dsc_dates()

    builds: dict[tuple[str, str, bool], list[BacktestUnit]] = {}
    sham_missing = 0
    for build in sorted({s.unit_build for s in ALL_SPECS}):
        recall_set, index, sham = build
        events = static[f"events_{recall_set}"]
        if sham:
            builds[build], sham_missing = build_sham_units(events, static["exclusions"])
        else:
            builds[build] = build_units(events, static["sdud"], static["exclusions"], index)
        progress.step(f"units {build_name(build)}: {len(builds[build])}")

    inputs: dict[tuple[str, str, bool], Inputs] = {}
    for build, units in builds.items():
        name = build_name(build)
        table = bq_steps.upload_units(client, units, name)
        weekly = cached_query(f"weekly_{name}", weekly_sql(project, table), run_query, stage_dir)
        ingredient = cached_query(
            f"ingredient_weekly_{name}", ingredient_weekly_sql(project, table), run_query, stage_dir
        )
        inputs[build] = index_inputs(
            weekly, ingredient, static["too_long"], static["sdud"], static["s5_actions"]
        )
        inputs[build].drug_quality_letters = {
            r["letter_url"] for r in static["drug_quality_letters"]
        }
        progress.step(f"FAERS inputs {name}: {len(weekly)} unit-week rows")

    for build, units in builds.items():
        specs = [s for s in ALL_SPECS if s.unit_build == build]
        bq_steps.run_s1(client, units, specs, inputs[build], run_query, log, stage_dir)
        progress.step(f"S1 {build_name(build)}")

    mgps_summary: dict[str, Any] = {}
    if any(s.s2_method == "mgps" for s in ALL_SPECS):
        mgps_summary = bq_steps.run_mgps(
            client,
            builds[PRIMARY.unit_build],
            PRIMARY,
            inputs[PRIMARY.unit_build],
            run_query,
            project,
            log,
        )
        progress.step(f"MGPS {mgps_summary}")

    signals: dict[str, SignalTable] = {}
    for spec in ALL_SPECS:
        data = inputs[spec.unit_build]
        signals[spec.analysis_id] = {
            u.unit_id: analysis.unit_signals(u, spec, data) for u in builds[spec.unit_build]
        }
        progress.step(f"signals {spec.analysis_id}")

    primary_units = builds[PRIMARY.unit_build]
    flags = event_flags(primary_units, inputs[PRIMARY.unit_build], static["too_long"], dscs)

    results: dict[str, dict[str, Any]] = {}
    for spec in ALL_SPECS:
        keep = subset_filter(spec.subset, flags) if spec.unit_build == PRIMARY.unit_build else None
        if spec.subset != "all" and spec.unit_build != PRIMARY.unit_build:
            raise ValueError("subsets are defined on the primary unit build only")
        metric_units = analysis.to_metric_units(
            builds[spec.unit_build], signals[spec.analysis_id], keep
        )
        results[spec.analysis_id] = analysis.evaluate(
            spec, metric_units, n_resamples, progress=lambda m: progress.step(f"metrics {m}")
        )

    payload = assemble(
        builds, signals, results, flags, static, firm_series_pairs, sham_missing, mgps_summary, dscs
    )
    write_all(payload, builds, signals, inputs, static, results_dir)
    progress.finish("complete")
    return payload


def assemble(
    builds: dict[tuple[str, str, bool], list[BacktestUnit]],
    signals: dict[str, SignalTable],
    results: dict[str, dict[str, Any]],
    flags: dict[str, dict[str, bool]],
    static: dict[str, list[Row]],
    firm_series_pairs: set[tuple[str, str]],
    sham_missing: int,
    mgps_summary: dict[str, Any],
    dscs: dict[str, list[dt.date]],
) -> dict[str, Any]:
    """Primary results, required analyses and the sensitivity table, ready to write."""
    primary = results["primary"]
    primary_units = builds[PRIMARY.unit_build]
    events = [u for u in primary_units if u.role == "event"]
    no_firm_series = sum(
        1 for u in events if (u.firm_id, u.ingredient_rxcui) not in firm_series_pairs
    )
    bulk_pairs = {(r["firm_id"], r["ingredient_rxcui"]) for r in static["bulk_pairs"]}
    affected_sets = {u.matched_set for u in events if (u.firm_id, u.ingredient_rxcui) in bulk_pairs}
    affected_units = {u.unit_id for u in primary_units if u.matched_set in affected_sets}

    sensitivity = []
    for spec in design.SENSITIVITY:
        row = {
            "analysis_id": spec.analysis_id,
            "required_by": spec.required_by,
            "description": spec.description,
            "result": results[spec.analysis_id],
        }
        if spec.sham:
            row["comparison"] = sham_comparison(builds, signals)
        else:
            row["comparison"] = analysis.conclusion_changes(primary, results[spec.analysis_id])
        sensitivity.append(row)

    unit_changes = {
        "sa12_per_name_vs_primary": analysis.unit_level_changes(
            primary_units, signals["primary"], signals["sa12_per_name"], None
        ),
        "sa11_dedup_vs_sa12_affected_sets": analysis.unit_level_changes(
            primary_units, signals["sa12_per_name"], signals["sa11_dedup_counting"], affected_units
        ),
        "sa11_affected_events": len(affected_sets),
    }
    flag_counts = {
        name: sum(1 for f in flags.values() if f[name]) for name in next(iter(flags.values()), {})
    }
    return {
        "primary": primary,
        "required": {
            "s5_without_inspections": {
                "signal_S5_no_inspections": primary["signals"]["S5_no_inspections"],
                "composite_without_inspections": primary["signals"]["Any_no_inspections"],
                "decision_without_inspections": primary.get("decision_without_inspections"),
                "note": "Inspections are dated at their end date (D-016), which biases S5 toward "
                "looking earlier; this analysis removes them.",
            },
            "recall_set_current": results["recall_set_current"],
            "without_37_too_long_ingredient_events": results[
                "without_37_too_long_ingredient_events"
            ],
            "without_22_directly_affected_events": results["without_22_directly_affected_events"],
            "insufficient_data": {
                "events_without_any_firm_level_faers_series": no_firm_series,
                "per_signal_primary": {
                    s: primary["signals"][s]["insufficient_data"] for s in design.REPORTED_SIGNALS
                },
            },
            "unit_level_changes": unit_changes,
            "sa6_fractional_attribution": design.NOT_COMPUTABLE["sa6_fractional_attribution"],
            "sa13_s5_drug_quality_letters_oai": {
                "drug_quality_letters": len(static["drug_quality_letters"]),
                "result": results["sa13_s5_drug_quality_letters_oai"],
            },
            "sa14_resolved_event_firms": {
                "events_with_resolved_firm": sum(1 for f in flags.values() if f["s5_resolved"]),
                "events": len(flags),
                "result": results["sa14_resolved_event_firms"],
            },
        },
        "sensitivity": sensitivity,
        "event_flags_counts": flag_counts,
        "sham_events_without_clean_date": sham_missing,
        "mgps": mgps_summary,
        "dsc_ingredients_with_a_communication": len(dscs),
    }


def sham_comparison(
    builds: dict[tuple[str, str, bool], list[BacktestUnit]], signals: dict[str, SignalTable]
) -> dict[str, Any]:
    """SA9: hit rates of the same events at their real and placebo index dates."""
    sham_units = builds[("recovered", "t0", True)]
    out: dict[str, Any] = {}
    for signal in design.REPORTED_SIGNALS:
        real_hits = sham_hits = both = 0
        for unit in sham_units:
            event_key = unit.matched_set
            real = signals["primary"][event_key][signal].fired
            sham = signals["sa9_sham_dates"][unit.unit_id][signal].fired
            if real is None or sham is None:
                continue
            both += 1
            real_hits += bool(real)
            sham_hits += bool(sham)
        out[signal] = {
            "events_assessable_at_both": both,
            "hits_real_date": real_hits,
            "hits_sham_date": sham_hits,
        }
    return out


def _signal_json(result: SignalResult) -> dict[str, Any]:
    return {
        "fired": result.fired,
        "first_date": result.first_date.isoformat() if result.first_date else None,
        "available": result.available.isoformat() if result.available else None,
        "n_alarms": result.n_alarms,
    }


def write_all(
    payload: dict[str, Any],
    builds: dict[tuple[str, str, bool], list[BacktestUnit]],
    signals: dict[str, SignalTable],
    inputs: dict[tuple[str, str, bool], Inputs],
    static: dict[str, list[Row]],
    results_dir: Path,
) -> None:
    """Results files with provenance, unit tables and per-event timelines."""
    snapshot, versions = snapshot_info()
    tags = git_tags_at_head()

    def stamp() -> Any:
        return current_provenance(
            data_snapshot_date=snapshot, source_versions=versions, seeds=SEEDS
        )

    common = {
        "tags_at_commit": tags,
        "protocol": "protocol-v1",
        "caveat": "Signals are for review, not evidence of a quality defect. FAERS reports "
        "do not establish causation. No behavioral score is attached to any real "
        "manufacturer.",
    }
    flowchart = json.loads(MODELS_BUILD.read_text()) if MODELS_BUILD.exists() else {}
    write_results(
        results_dir / "primary.json",
        {
            **common,
            "primary": payload["primary"],
            "required": payload["required"],
            "event_flags_counts": payload["event_flags_counts"],
            "mgps": payload["mgps"],
            "flowchart_recovered": flowchart.get("recall_flowchart_recovered"),
            "flowchart_current": flowchart.get("recall_flowchart_current"),
        },
        stamp(),
    )
    write_results(
        results_dir / "sensitivity.json",
        {
            **common,
            "sensitivity": payload["sensitivity"],
            "not_computable": design.NOT_COMPUTABLE,
            "sham_events_without_clean_date": payload["sham_events_without_clean_date"],
            "dsc_ingredients_with_a_communication": payload["dsc_ingredients_with_a_communication"],
        },
        stamp(),
    )
    primary_units = builds[PRIMARY.unit_build]
    write_results(
        results_dir / "units_primary.json",
        {
            **common,
            "units": [
                {
                    **u.public(),
                    "signals": {
                        s: _signal_json(r) for s, r in signals["primary"][u.unit_id].items()
                    },
                }
                for u in primary_units
            ],
        },
        stamp(),
    )
    write_timelines(
        primary_units, signals["primary"], inputs[PRIMARY.unit_build], results_dir / "timelines"
    )
    (results_dir / "COMPLETE").write_text(
        json.dumps(
            {"finished_utc": _now(), "tags": tags, "analyses": sorted(SPECS_BY_ID)}, indent=2
        )
    )


def write_timelines(
    units: list[BacktestUnit], signals: SignalTable, data: Inputs, folder: Path
) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    index = []
    for unit in units:
        if unit.role != "event":
            continue
        faers = data.weekly.get((unit.unit_id, "firm_unique", "all"), {})
        shares = analysis.relative_shares(unit, design.Windows((-104, -53), (-52, -1)), data)
        actions = data.actions.get(unit.firm_id or "", [])
        svg = timelines.render(
            {**unit.event, "ingredient_name": unit.ingredient_name, "family": unit.family},
            unit.t0,
            faers,
            shares,
            signals[unit.unit_id],
            actions,
        )
        name = f"{unit.unit_id}.svg".replace("/", "_").replace("|", "_")
        (folder / name).write_text(svg)
        index.append({"event_key": unit.unit_id, "file": name})
    (folder / "index.json").write_text(json.dumps(index, indent=2))
