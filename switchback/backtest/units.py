"""Events, matched controls and sham-date units (protocol Sections 3-4, SA4, SA9).

An *event* comes from ``fct_recall_events`` (recovered set, primary) or
``fct_recall_events_sensitivity`` (current set). Its index date is the recall initiation date
(``t0``) or, in SA4, the first enforcement report date.

*Controls* (Section 4, D-023): products (firm F, ingredient I, dosage-form family D) with SDUD
use of I/D in the 4 quarters before the index quarter, whose firm is resolved (so recalls,
letters and alerts can be checked) and is not the event's firm, and whose firm had no Class I/II
drug recall, warning letter or import-alert addition in [t0 - 52 weeks, t0 + 12 weeks]. Up to 3
are drawn with ``controls.select_controls`` (seed 20261208 and the event's position in the
event list sorted by ``event_key``).

*Sham units* (SA9): each event's own firm and product at a placebo index date drawn uniformly
from the days at least 104 weeks before t0 whose [-52, +12]-week window has no Class I/II recall,
warning letter or import-alert addition for the firm, and late enough that the 104-week
baseline lies inside the FAERS data (from 2004-01-01). The draw uses
``numpy.random.default_rng([20261208, position, 9])`` so it is independent of the control draw.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from switchback.backtest.controls import SEED, Candidate, select_controls

FAERS_START = dt.date(2004, 1, 1)
SHAM_STREAM = 9
PATIENT_PERCEPTIBLE = frozenset(
    {
        "dissolution",
        "potency",
        "content uniformity",
        "contamination",
        "physical defect",
        "mix-up / wrong product",
    }
)


@dataclass
class BacktestUnit:
    """An event, a control or a sham unit, with everything needed to compute its signals."""

    unit_id: str
    role: str  # event | control
    matched_set: str  # the event's key
    cluster: str  # the event's firm (bootstrap cluster)
    t0: dt.date
    firm_key: str
    firm_id: str | None
    ingredient_rxcui: str
    ingredient_name: str
    family: str
    s5_assessable: bool
    event: dict[str, Any] = field(default_factory=dict)  # public event fields (events only)

    def public(self) -> dict[str, Any]:
        """Fields safe to publish: identifiers and public regulatory facts only."""
        return {
            "unit_id": self.unit_id,
            "role": self.role,
            "matched_set": self.matched_set,
            "t0": self.t0.isoformat(),
            "firm_id": self.firm_id,
            "ingredient_rxcui": self.ingredient_rxcui,
            "ingredient_name": self.ingredient_name,
            "family": self.family,
            **self.event,
        }


def as_date(value: Any) -> dt.date:
    """A date from a date, a datetime or timestamp (BigQuery ML returns TIMESTAMP), or ISO text."""
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    text = str(value)
    return (
        dt.datetime.fromisoformat(text).date()
        if "T" in text or " " in text
        else dt.date.fromisoformat(text)
    )


def quarter_index(day: dt.date) -> int:
    """Same numbering as the warehouse: year * 4 + quarter - 1."""
    return day.year * 4 + (day.month - 1) // 3


def exclusion_dates(rows: list[dict[str, Any]]) -> dict[str, list[dt.date]]:
    """Firm -> dates of Class I/II recalls, warning letters and import-alert additions."""
    out: dict[str, list[dt.date]] = defaultdict(list)
    for row in rows:
        if row["firm_id"] and row["action_date"]:
            out[row["firm_id"]].append(as_date(row["action_date"]))
    for dates in out.values():
        dates.sort()
    return out


def index_date(event: dict[str, Any], which: str) -> dt.date | None:
    if which == "t0":
        return as_date(event["t0"])
    if which == "report_date":
        return as_date(event["first_report_date"]) if event.get("first_report_date") else None
    raise ValueError(f"unknown index date {which}")


def event_unit(event: dict[str, Any], t0: dt.date) -> BacktestUnit:
    public = {
        "event_key": event["event_key"],
        "firm_name": event["firm_name"],
        "recall_set": event["recall_set"],
        "recall_initiation_date": str(event["t0"]),
        "first_report_date": str(event.get("first_report_date")),
        "primary_reason_category": event.get("primary_reason_category"),
        "reason_categories": list(event.get("reason_categories") or []),
        "most_severe_class": event.get("most_severe_class"),
        "fda_event_ids": list(event.get("fda_event_ids") or []),
        "recall_numbers": list(event.get("recall_numbers") or []),
    }
    return BacktestUnit(
        unit_id=event["event_key"],
        role="event",
        matched_set=event["event_key"],
        cluster=event["firm_id"],
        t0=t0,
        firm_key=event["firm_id"],
        firm_id=event["firm_id"],
        ingredient_rxcui=event["ingredient_rxcui"],
        ingredient_name=event["ingredient_name"],
        family=event["dose_form_family"],
        s5_assessable=bool(event["s5_assessable"]),
        event=public,
    )


def candidates_by_product(
    sdud: list[dict[str, Any]],
) -> dict[tuple[str, str], list[dict[str, Any]]]:
    """(ingredient, family) -> SDUD rows with use, for control eligibility."""
    out: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in sdud:
        if row["used"] and row["firm_id"]:
            out[(row["ingredient_rxcui"], row["family"])].append(row)
    return out


def control_candidates(
    event_unit_: BacktestUnit,
    by_product: dict[tuple[str, str], list[dict[str, Any]]],
    exclusions: dict[str, list[dt.date]],
) -> list[Candidate]:
    """Resolved firms with SDUD use of the event's ingredient and family in quarters -4..-1."""
    q0 = quarter_index(event_unit_.t0)
    used_firms = {
        row["firm_id"]
        for row in by_product.get((event_unit_.ingredient_rxcui, event_unit_.family), [])
        if q0 - 4 <= row["quarter_index"] <= q0 - 1
    }
    return [Candidate(firm, True, tuple(exclusions.get(firm, ()))) for firm in sorted(used_firms)]


def build_units(
    events: list[dict[str, Any]],
    sdud: list[dict[str, Any]],
    exclusion_rows: list[dict[str, Any]],
    which_index: str = "t0",
) -> list[BacktestUnit]:
    """Events and their matched controls for one recall set and index-date rule."""
    exclusions = exclusion_dates(exclusion_rows)
    by_product = candidates_by_product(sdud)
    units: list[BacktestUnit] = []
    ordered = sorted(events, key=lambda e: e["event_key"])
    for position, event in enumerate(ordered):
        t0 = index_date(event, which_index)
        if t0 is None:
            continue
        unit = event_unit(event, t0)
        units.append(unit)
        chosen = select_controls(
            position,
            control_candidates(unit, by_product, exclusions),
            t0,
            event_firm=unit.firm_id or "",
        )
        for firm in chosen:
            units.append(
                BacktestUnit(
                    unit_id=f"{unit.unit_id}|control|{firm}",
                    role="control",
                    matched_set=unit.matched_set,
                    cluster=unit.cluster,
                    t0=t0,
                    firm_key=firm,
                    firm_id=firm,
                    ingredient_rxcui=unit.ingredient_rxcui,
                    ingredient_name=unit.ingredient_name,
                    family=unit.family,
                    s5_assessable=True,
                )
            )
    return units


def sham_date(position: int, t0: dt.date, firm_dates: list[dt.date]) -> dt.date | None:
    """SA9 placebo index date for one event, or None when no clean day exists."""
    earliest = FAERS_START + dt.timedelta(weeks=104)
    latest = t0 - dt.timedelta(weeks=104)
    if latest < earliest:
        return None
    clean: list[dt.date] = []
    day = earliest
    while day <= latest:
        start, end = day - dt.timedelta(weeks=52), day + dt.timedelta(weeks=12)
        if not any(start <= d <= end for d in firm_dates):
            clean.append(day)
        day += dt.timedelta(days=1)
    if not clean:
        return None
    rng = np.random.default_rng([SEED, position, SHAM_STREAM])
    return clean[int(rng.integers(0, len(clean)))]


def build_sham_units(
    events: list[dict[str, Any]], exclusion_rows: list[dict[str, Any]]
) -> tuple[list[BacktestUnit], int]:
    """SA9 units (events only, at placebo dates) and the number of events without a sham date."""
    exclusions = exclusion_dates(exclusion_rows)
    units: list[BacktestUnit] = []
    missing = 0
    for position, event in enumerate(sorted(events, key=lambda e: e["event_key"])):
        t0 = as_date(event["t0"])
        placebo = sham_date(position, t0, exclusions.get(event["firm_id"], []))
        if placebo is None:
            missing += 1
            continue
        unit = event_unit(event, placebo)
        unit.unit_id = f"{unit.unit_id}|sham"
        unit.event = {**unit.event, "sham_index_date": placebo.isoformat()}
        units.append(unit)
    return units, missing


# --- Subsets of matched sets (applied when computing metrics) --------------------------------


def subset_filter(subset: str, flags: dict[str, dict[str, bool]]) -> set[str] | None:
    """Matched sets to keep, or None for all. ``flags[event_key]`` holds per-event booleans:
    too_long_ingredient, too_long_series, publicity, patient_perceptible."""
    if subset == "all":
        return None
    rules: dict[str, Callable[[dict[str, bool]], bool]] = {
        "without_too_long_ingredients": lambda f: not f["too_long_ingredient"],
        "without_too_long_series": lambda f: not f["too_long_series"],
        "without_publicity": lambda f: not f["publicity"],
        "patient_perceptible": lambda f: f["patient_perceptible"],
        "other_reasons": lambda f: not f["patient_perceptible"],
        "resolved_event_firm": lambda f: f["s5_resolved"],
    }
    if subset not in rules:
        raise ValueError(f"unknown subset {subset}")
    keep = rules[subset]
    return {key for key, f in flags.items() if keep(f)}
