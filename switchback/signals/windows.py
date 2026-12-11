"""Week indexing relative to the index date t0 (protocol Section 5).

Weeks are 7-day blocks counted from t0: week -1 is [t0 - 7 d, t0 - 1 d], week 0 is
[t0, t0 + 6 d]. Window B is weeks -104 to -53, W is -52 to -1, P is 0 to +12.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable

BASELINE = (-104, -53)
DETECTION = (-52, -1)
POST = (0, 12)


def week_of(day: dt.date, t0: dt.date) -> int:
    """Week index of ``day`` relative to ``t0`` (floor division, so t0 - 1 d is week -1)."""
    return (day - t0).days // 7


def week_start(week: int, t0: dt.date) -> dt.date:
    """First day of a week."""
    return t0 + dt.timedelta(days=7 * week)


def week_end(week: int, t0: dt.date) -> dt.date:
    """Last day of a week (used as the signal date of a firing week)."""
    return week_start(week, t0) + dt.timedelta(days=6)


def weekly_counts(
    daily: Iterable[tuple[dt.date, int]], t0: dt.date, first: int, last: int
) -> list[int]:
    """Counts per week for weeks ``first..last`` (inclusive); days outside are ignored."""
    counts = [0] * (last - first + 1)
    for day, n in daily:
        week = week_of(day, t0)
        if first <= week <= last:
            counts[week - first] += n
    return counts


def in_window(day: dt.date, t0: dt.date, window: tuple[int, int]) -> bool:
    """Whether ``day`` falls in the window's weeks."""
    return window[0] <= week_of(day, t0) <= window[1]
