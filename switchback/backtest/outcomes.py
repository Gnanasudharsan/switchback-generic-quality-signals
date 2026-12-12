"""Per-unit signal results, assessability and the composite (protocol Sections 6 and 7).

A unit is an event or a control product at the event's index date. Each signal result is
``fired`` True/False, or None when the signal is not assessable for the unit ("insufficient
data", reported as its own category and never counted as "no signal"). The composite is
assessable when at least one component is, fires when any assessable component fires, and its
first signal date is the earliest component date.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

COMPONENTS: tuple[str, ...] = ("S1", "S2", "S3", "S4", "S5")
MIN_FAERS_REPORTS = 5  # attributed reports in B and W together (Section 6, assessability)


@dataclass(frozen=True)
class SignalResult:
    """One signal for one unit."""

    fired: bool | None
    first_date: dt.date | None = None
    n_alarms: int | None = None  # every alarm in W (D-019 secondary metric); None if not counted
    available: dt.date | None = None  # when the first signal's data were public (Section 7.4)


@dataclass
class Unit:
    """An event or a control at the event's index date t0."""

    unit_id: str
    role: str  # "event" | "control"
    matched_set: str  # the event's id
    cluster: str  # the event's firm (bootstrap cluster)
    t0: dt.date
    results: dict[str, SignalResult] = field(default_factory=dict)


def faers_assessable(baseline_and_detection_reports: int) -> bool:
    """FAERS-based signals need at least 5 attributed reports in B and W."""
    return baseline_and_detection_reports >= MIN_FAERS_REPORTS


def composite(results: dict[str, SignalResult], components: tuple[str, ...] = COMPONENTS
              ) -> SignalResult:  # fmt: skip
    """Composite of the given components (default S1..S5)."""
    parts = [results[c] for c in components if c in results and results[c].fired is not None]
    if not parts:
        return SignalResult(None)
    dates = [p.first_date for p in parts if p.fired and p.first_date is not None]
    available = [p.available for p in parts if p.fired and p.available is not None]
    fired = any(p.fired for p in parts)
    alarms = [p.n_alarms for p in parts if p.n_alarms is not None]
    return SignalResult(fired, min(dates) if dates else None,
                        sum(alarms) if len(alarms) == len(parts) else None,
                        min(available) if available else None)  # fmt: skip


def insufficient_counts(units: list[Unit], signals: tuple[str, ...]) -> dict[str, int]:
    """Number of units where each signal is not assessable (reported, Section 6)."""
    return {s: sum(1 for u in units if u.results.get(s, SignalResult(None)).fired is None)
            for s in signals}  # fmt: skip
