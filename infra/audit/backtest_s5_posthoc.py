"""POST-HOC S5 comparisons without the control-selection asymmetry (owner R-048.B2).

Not a pre-specified analysis. Written after the analysis-v1.1 results were read.

Why: controls are drawn only from firms with no warning letter and no import-alert addition in
[t0 - 52 weeks, t0 + 12 weeks] (protocol Section 4). The S5 detection window W (weeks -52..-1)
lies inside that range, so a control can fire S5 only through an OAI inspection, while an event
can fire through a letter, an import alert or an inspection. In the registered result, S5
without inspections fired for 19 of 588 assessable events and 0 of 1,975 controls *by
construction*. Part of S5's advantage is structural.

Two comparisons remove the asymmetry. Neither changes units, windows, seeds or the event set:

* ``s5_oai_only``: S5 counts only OAI inspections in W, for events and controls alike (the only
  route open to both groups). The composite is recomputed with this S5.
* ``s5_letter_eligible_events``: S5 as registered, but only events whose own firm would have
  passed the control rule on letters and import alerts (no warning letter and no import-alert
  addition in [t0 - 52 weeks, t0 + 12 weeks]) and their matched controls. The recall criterion
  of the control rule is not applied, since every event has a recall.

Metrics use the same bootstrap and permutation seeds as the registered analysis. S5 is **not**
presented as a validated signal: these are descriptive post-hoc checks of how much of S5's
difference survives once both groups can fire the same way.

Inputs: ``results/backtest/units_primary.json``, ``results/backtest/primary.json`` and the run's
cached S5-action and exclusion queries. Writes ``results/backtest/posthoc_s5_symmetric.json``.
Run: ``uv run python infra/audit/backtest_s5_posthoc.py``
"""

from __future__ import annotations

import datetime as dt
import json
from collections import defaultdict
from typing import Any

from switchback.backtest import analysis
from switchback.backtest.design import COMPONENTS, PRIMARY
from switchback.backtest.outcomes import SignalResult, Unit, composite
from switchback.backtest.run import SEEDS, snapshot_info
from switchback.backtest.units import as_date
from switchback.backtest.warehouse import STAGE_DIR, read_rows
from switchback.provenance import REPO_ROOT, current_provenance, write_results

UNITS = REPO_ROOT / "results" / "backtest" / "units_primary.json"
PRIMARY_RESULTS = REPO_ROOT / "results" / "backtest" / "primary.json"
OUTPUT = REPO_ROOT / "results" / "backtest" / "posthoc_s5_symmetric.json"
N_RESAMPLES = 10_000


def as_result(raw: dict[str, Any]) -> SignalResult:
    def day(value: str | None) -> dt.date | None:
        return dt.date.fromisoformat(value) if value else None

    return SignalResult(
        raw["fired"], day(raw["first_date"]), raw["n_alarms"], day(raw["available"])
    )


def oai_s5(
    firm_id: str, t0: dt.date, assessable: bool, oai: dict[str, list[dt.date]]
) -> SignalResult:
    """S5 restricted to OAI inspections dated in W (inspections are available on their date)."""
    if not assessable:
        return SignalResult(None)
    start = t0 + dt.timedelta(weeks=PRIMARY.windows.detection[0])
    end = t0 - dt.timedelta(days=1)
    found = [d for d in oai.get(firm_id, []) if start <= d <= end]
    if not found:
        return SignalResult(False, n_alarms=0)
    return SignalResult(True, min(found), len(found), min(found))


def letter_eligible(firm_id: str, t0: dt.date, letters: dict[str, list[dt.date]]) -> bool:
    """The control rule on letters and import alerts, applied to the event's own firm."""
    start, end = t0 - dt.timedelta(weeks=52), t0 + dt.timedelta(weeks=12)
    return not any(start <= d <= end for d in letters.get(firm_id, []))


def metrics_for(units: list[Unit], signals: tuple[str, ...]) -> dict[str, Any]:
    weeks = PRIMARY.windows.detection_weeks
    return {
        s: analysis.signal_metrics(units, s, weeks, N_RESAMPLES, inferential=True) for s in signals
    }


def main() -> None:
    oai: dict[str, list[dt.date]] = defaultdict(list)
    for row in read_rows(STAGE_DIR / "queries" / "s5_actions.jsonl.gz"):
        if row["action_type"] == "inspection_oai":
            oai[row["firm_id"]].append(as_date(row["action_date"]))
    letters: dict[str, list[dt.date]] = defaultdict(list)
    for row in read_rows(STAGE_DIR / "queries" / "exclusions.jsonl.gz"):
        if row["action_type"] in ("warning_letter", "import_alert"):
            letters[row["firm_id"]].append(as_date(row["action_date"]))

    raw_units = json.loads(UNITS.read_text())["units"]
    event_firm = {u["unit_id"]: u["firm_id"] for u in raw_units if u["role"] == "event"}
    event_t0 = {u["unit_id"]: dt.date.fromisoformat(u["t0"]) for u in raw_units}

    oai_units: list[Unit] = []
    registered_units: list[Unit] = []
    for raw in raw_units:
        t0 = event_t0[raw["unit_id"]]
        role = raw["role"]
        base = {name: as_result(value) for name, value in raw["signals"].items()}
        assessable = base["S5"].fired is not None
        cluster = raw["firm_id"] if role == "event" else event_firm[raw["matched_set"]]
        s5 = oai_s5(raw["firm_id"] or "", t0, assessable, oai)
        results = {**base, "S5": s5}
        results["Any"] = composite(results, COMPONENTS)
        oai_units.append(Unit(raw["unit_id"], role, raw["matched_set"], cluster, t0, results))
        registered_units.append(Unit(raw["unit_id"], role, raw["matched_set"], cluster, t0, base))

    eligible_sets = {
        u["unit_id"]
        for u in raw_units
        if u["role"] == "event"
        and u["signals"]["S5"]["fired"] is not None
        and letter_eligible(u["firm_id"], event_t0[u["unit_id"]], letters)
    }
    assessable_events = sum(
        1 for u in raw_units if u["role"] == "event" and u["signals"]["S5"]["fired"] is not None
    )
    restricted = [u for u in registered_units if u.matched_set in eligible_sets]

    primary = json.loads(PRIMARY_RESULTS.read_text())["primary"]
    registered = {
        s: {
            k: primary["signals"][s].get(k)
            for k in ("events", "controls", "delta", "delta_ci95", "permutation_p")
        }
        for s in ("S5", "S5_no_inspections", "Any")
    }
    snapshot, versions = snapshot_info()
    payload = {
        "status": "POST-HOC descriptive comparisons written after the analysis-v1.1 results were "
        "read (owner R-048.B2). Not pre-specified; S5 is not presented as a validated signal. "
        "The registered S5 result in primary.json remains the primary result.",
        "caveat": "Signals are for review, not evidence of a quality defect. Real firms appear "
        "only through public FDA records. No behavioral score is attached to any real "
        "manufacturer.",
        "structural_asymmetry": {
            "rule": "controls have no warning letter or import-alert addition in "
            "[t0 - 52 weeks, t0 + 12 weeks], which contains W (weeks -52..-1)",
            "registered_s5_without_inspections": {
                "events": registered["S5_no_inspections"]["events"],
                "controls": registered["S5_no_inspections"]["controls"],
            },
        },
        "registered_primary": registered,
        "s5_oai_only": {
            "definition": "S5 = OAI inspection dated in W, for events and controls; composite "
            "recomputed with this S5",
            "metrics": metrics_for(oai_units, ("S5", "Any")),
        },
        "s5_letter_eligible_events": {
            "definition": "registered S5, restricted to S5-assessable events whose firm had no "
            "warning letter and no import-alert addition in [t0 - 52 weeks, t0 + 12 weeks], "
            "and their matched controls",
            "events_kept": len(eligible_sets),
            "events_s5_assessable": assessable_events,
            "metrics": metrics_for(restricted, ("S5", "Any")),
        },
    }
    write_results(
        OUTPUT,
        payload,
        current_provenance(data_snapshot_date=snapshot, source_versions=versions, seeds=SEEDS),
    )
    print(f"wrote {OUTPUT.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
