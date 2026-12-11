"""Control selection (protocol Section 4).

Eligible: (firm F, ingredient I, family D) with SDUD use for I/D in the 4 quarters before t0,
and, in [t0 - 52 weeks, t0 + 12 weeks], no Class I/II recall of any product, no warning letter,
and no import-alert addition. Up to 3 controls per event are drawn without replacement from the
eligible firms sorted by id, with ``numpy.random.default_rng([20261208, position])`` where
``position`` is the event's place in the sorted event list. Each control takes the event's t0.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

import numpy as np

SEED = 20261208
MAX_CONTROLS = 3


@dataclass(frozen=True)
class Candidate:
    """A possible control firm for one event."""

    firm_id: str
    had_sdud_use_4q: bool
    exclusion_dates: tuple[dt.date, ...]  # recalls, warning letters, import-alert additions


def eligible(candidate: Candidate, t0: dt.date) -> bool:
    """Section 4 eligibility at index date t0."""
    start, end = t0 - dt.timedelta(weeks=52), t0 + dt.timedelta(weeks=12)
    clean = not any(start <= d <= end for d in candidate.exclusion_dates)
    return candidate.had_sdud_use_4q and clean


def select_controls(position: int, candidates: list[Candidate], t0: dt.date,
                    event_firm: str) -> list[str]:  # fmt: skip
    """Seeded draw of up to 3 eligible control firms (never the event's own firm)."""
    pool = sorted(c.firm_id for c in candidates if c.firm_id != event_firm and eligible(c, t0))
    if not pool:
        return []
    rng = np.random.default_rng([SEED, position])
    size = min(MAX_CONTROLS, len(pool))
    return sorted(str(x) for x in rng.choice(pool, size=size, replace=False))
