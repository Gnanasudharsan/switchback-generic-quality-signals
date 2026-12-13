"""Precomputed CUSUM decision limits and MaxSPRT critical values for the simulation (D-027).

Both are computed once with the project's exact, seeded routines (``signals/cusum.py``,
``signals/maxsprt.py``) and cached on disk, because the simulation needs them for thousands of
different baseline rates and horizons:

- CUSUM: decision limit h for an in-control ARL of 104 weeks on a log grid of lambda0 from 0.01 to
  1,000 (51 points, about 10 per decade); a cell uses the grid value nearest its lambda0 on the
  log scale (plan 5d; grid extended from 100 to 1,000 by D-027 so that high-count
  negative-control outcomes are covered).
- MaxSPRT: critical value for alpha = 0.05 on a log grid of horizons from 0.5 to 30,000
  (61 points); a cell's critical value is interpolated linearly in log horizon (D-027). Horizons
  beyond the grid use the end value.
"""

from __future__ import annotations

import json
import math
from functools import cache
from pathlib import Path

import numpy as np

from switchback.provenance import REPO_ROOT
from switchback.signals import cusum, maxsprt
from switchback.simulate import config as c

TABLE_DIR = REPO_ROOT / "data" / "staged" / "simulation"
CUSUM_TABLE = TABLE_DIR / "cusum_limits.json"
MAXSPRT_TABLE = TABLE_DIR / "maxsprt_cv.json"
CUSUM_GRID = c.CUSUM_GRID
MAXSPRT_GRID = (0.5, 30000.0, 61)


def _grid(lo: float, hi: float, n: int) -> list[float]:
    return [float(x) for x in np.exp(np.linspace(math.log(lo), math.log(hi), n))]


def build_cusum_table(path: Path = CUSUM_TABLE) -> dict[str, list[float]]:
    grid = _grid(*CUSUM_GRID)
    limits = [cusum.decision_limit(x, target_arl=c.CUSUM_ARL) for x in grid]
    table = {"lambda0": grid, "h": limits, "arl0": [c.CUSUM_ARL]}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(table, indent=1))
    return table


def build_maxsprt_table(path: Path = MAXSPRT_TABLE) -> dict[str, list[float]]:
    grid = _grid(*MAXSPRT_GRID)
    values = [maxsprt.critical_value(x, alpha=c.MAXSPRT_ALPHA) for x in grid]
    table = {"horizon": grid, "cv": values, "alpha": [c.MAXSPRT_ALPHA]}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(table, indent=1))
    return table


@cache
def cusum_table() -> tuple[np.ndarray, np.ndarray]:
    table = json.loads(CUSUM_TABLE.read_text()) if CUSUM_TABLE.exists() else build_cusum_table()
    return np.array(table["lambda0"]), np.array(table["h"])


@cache
def maxsprt_table() -> tuple[np.ndarray, np.ndarray]:
    if MAXSPRT_TABLE.exists():
        table = json.loads(MAXSPRT_TABLE.read_text())
    else:
        table = build_maxsprt_table()
    return np.array(table["horizon"]), np.array(table["cv"])


def cusum_limit(lambda0: float) -> float:
    """Decision limit at the grid value nearest ``lambda0`` on the log scale."""
    grid, limits = cusum_table()
    return float(limits[int(np.argmin(np.abs(np.log(grid) - math.log(lambda0))))])


def maxsprt_critical_value(horizon: float) -> float:
    """Critical value interpolated linearly in log horizon (end values beyond the grid)."""
    grid, values = maxsprt_table()
    return float(np.interp(math.log(horizon), np.log(grid), values))
