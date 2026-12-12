"""S4: SDUD market-share shift (protocol Section 6).

share_q = units(F, I, D) / units(all firms, I, D), per quarter, summed over states, with
quarters numbered relative to the index quarter (q = -1 is the quarter before t0's quarter).
Baseline changes are the quarter-to-quarter changes within quarters -8..-5 (three changes);
SD uses ddof=1. The signal fires in a quarter q in -4..-1 when the change from q-1 to q is a
fall of more than 3 SD (``sd_multiplier``; 2 and 4 in SA1) **and** at least 2 percentage points.
Interpretation recorded for owner review (R-024 U-6): "falls by" is read as the change from the
previous quarter.
"""

from __future__ import annotations

import statistics

MIN_FALL = 0.02


def fired_quarters(shares: dict[int, float], sd_multiplier: float = 3.0,
                   baseline: tuple[int, int] = (-8, -5), detection: tuple[int, int] = (-4, -1)
                   ) -> list[int] | None:  # fmt: skip
    """Detection quarters that fire; None when any needed quarter is missing.

    Baseline changes are taken within the baseline quarters (three changes for four quarters);
    SA2 passes other quarter ranges (D-023).
    """
    needed = range(baseline[0], 0)
    if any(q not in shares for q in needed):
        return None
    changes = [shares[q] - shares[q - 1] for q in range(baseline[0] + 1, baseline[1] + 1)]
    sd = statistics.stdev(changes)
    fired = []
    for q in range(detection[0], detection[1] + 1):
        change = shares[q] - shares[q - 1]
        if change < -sd_multiplier * sd and change <= -MIN_FALL:
            fired.append(q)
    return fired
