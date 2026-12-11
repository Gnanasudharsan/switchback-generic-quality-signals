"""S2: shrinkage information component per 13-week block (protocol Section 6, ADR 0002).

For firm F and ingredient I in one block: a = F's attributed reports with a quality-related
preferred term, b = F's other attributed reports, c and d = the same for all other firms of I.
O = a, E = (a + b)(a + c) / (a + b + c + d), IC = log2((O + 1/2) / (E + 1/2)), and IC025 = log2 of
the 2.5% quantile of Gamma(shape O + 1/2, rate E + 1/2). The signal fires in a block when
IC025 > 0 and O >= 3. The four blocks of W are weeks -52..-40, -39..-27, -26..-14, -13..-1.

Also here, for sensitivity analysis SA8: the proportional reporting ratio (PRR) with the
Evans et al. (2001) rule (PRR >= 2, a >= 3, chi-squared >= 4).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from scipy.stats import gamma

BLOCKS: tuple[tuple[int, int], ...] = ((-52, -40), (-39, -27), (-26, -14), (-13, -1))
MIN_OBSERVED = 3


@dataclass(frozen=True)
class Table2x2:
    """Counts of one block: a, b for the firm; c, d for the ingredient's other firms."""

    a: int
    b: int
    c: int
    d: int

    @property
    def expected(self) -> float:
        n = self.a + self.b + self.c + self.d
        return (self.a + self.b) * (self.a + self.c) / n if n else 0.0


def ic(observed: float, expected: float) -> float:
    """Shrinkage IC, log2((O + 1/2) / (E + 1/2))."""
    return math.log2((observed + 0.5) / (expected + 0.5))


def ic025(observed: float, expected: float) -> float:
    """Exact lower 95% credibility limit of the IC (Gamma posterior quantile, log2)."""
    q = gamma.ppf(0.025, a=observed + 0.5, scale=1.0 / (expected + 0.5))
    return math.log2(float(q))


def ic025_approx(observed: float, expected: float) -> float:
    """Closed-form approximation of IC025 used for a consistency check (not the primary)."""
    shape = observed + 0.5
    return float(ic(observed, expected) - 3.3 * shape**-0.5 - 2.0 * shape**-1.5)


def s2_fires(table: Table2x2) -> bool:
    """Primary S2 rule for one block."""
    return table.a >= MIN_OBSERVED and ic025(table.a, table.expected) > 0


def prr_signal(table: Table2x2) -> bool:
    """SA8 PRR rule: PRR >= 2, a >= 3 and Pearson chi-squared (1 df, no correction) >= 4."""
    a, b, c, d = table.a, table.b, table.c, table.d
    if a < MIN_OBSERVED or (a + b) == 0 or (c + d) == 0 or c == 0:
        return False
    prr = (a / (a + b)) / (c / (c + d))
    n = a + b + c + d
    denominator = (a + b) * (c + d) * (a + c) * (b + d)
    chi2 = n * (a * d - b * c) ** 2 / denominator if denominator else 0.0
    return prr >= 2 and chi2 >= 4
