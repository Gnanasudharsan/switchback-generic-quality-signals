"""Fixed settings of the Phase 6 simulation, transcribed from ``docs/simulation-plan.md`` (v1).

Every constant here cites the plan section it comes from. The plan is frozen by SHA-256
(``docs/simulation-plan.sha256``); the Monte Carlo runner checks that hash before it starts, so
these values cannot drift from the plan without a logged deviation.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from switchback.provenance import REPO_ROOT

# Plan version (D-032). Version 1 is the default and reproduces the v1 grid exactly; version 2
# (``SWITCHBACK_SIM_PLAN=2``) adds the warm-up, 100 replicates everywhere with Cox on all of them,
# and the family-wise failure rule. Worker processes inherit the environment variable.
PLAN_VERSION = int(os.environ.get("SWITCHBACK_SIM_PLAN", "1"))
if PLAN_VERSION not in (1, 2):
    raise ValueError(f"unknown simulation plan version {PLAN_VERSION}")
_V2 = PLAN_VERSION == 2
PLAN = REPO_ROOT / "docs" / ("simulation-plan-v2.md" if _V2 else "simulation-plan.md")
PLAN_HASH_FILE = (
    REPO_ROOT / "docs" / ("simulation-plan-v2.sha256" if _V2 else "simulation-plan.sha256")
)
RESULTS_SUBDIR = "v2" if _V2 else "v1"
MASTER_SEED = 20261213  # plan 6

# --- Plan 3: molecules and fictional manufacturers -----------------------------------------------

# Condition rows: first choice, then fallbacks in order (plan 3).
MOLECULE_ROWS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("hypothyroidism", ("levothyroxine",)),
    ("epilepsy", ("lamotrigine", "levetiracetam", "phenytoin")),
    ("depression", ("sertraline", "citalopram", "fluoxetine")),
    ("type 2 diabetes", ("metformin",)),
    ("hypertension", ("amlodipine", "lisinopril", "hydrochlorothiazide")),
)
MIN_MEMBERS_PER_MOLECULE = 100  # plan 2

MANUFACTURERS: tuple[str, ...] = (
    "Halden Labs",
    "Mireva Pharma",
    "Ostrava Generics",
    "Pellwick Labs",  # replaces "Pellwick Pharmaceuticals" (name check, D-027)
)
START_SHARES: tuple[float, ...] = (0.40, 0.30, 0.20, 0.10)
CHEAPEST = 3  # M4 gains share under medium and high churn (plan 4)
NAME_MATCH_THRESHOLD = 90  # token-set ratio (plan 3)

# --- Plan 4: dispensing simulator ----------------------------------------------------------------

WEEKS = 104
BURN_IN_WEEKS = 52 if _V2 else 0  # plan v2 section 1: unobserved warm-up weeks -52..-1
CYCLE_WEEKS = 4
MEMBERS_PER_PHARMACY = 400
MIN_PHARMACIES = 5
MOVE_PER_CYCLE = 0.05 / 13

CHURN_RATES = {"low": 0.5, "medium": 1.5, "high": 4.0}  # events per pharmacy-molecule-year
CONTRACT_SHARE = 0.6  # the rest are stockouts
STOCKOUT_WEEKS = (2, 8)
DRIFT_TO_CHEAPEST = 0.4  # medium and high churn only

DAW1_RATE = 0.02
DAW2_PERSIST = 0.6

P_ADVERSE = 0.02
P_GIVEN_ADVERSE = {"switch": 0.35, "discontinue": 0.15, "addon": 0.10, "er": 0.05}
P_BACKGROUND = {"er": 0.01, "discontinue": 0.01, "addon": 0.005, "switch": 0.005}
P_NEGATIVE_CONTROL = {"injury_er": 0.003, "dental": 0.04}
NOCEBO_MULTIPLIER = 1.3
WINTER_WEEKS = ((0, 12), (52, 64))
WINTER_ER_MULTIPLIER = 1.25

DEFECT_START = 40
DEFECT_END = 65  # inclusive: 26 weeks

# --- Plan 5: signal methods ----------------------------------------------------------------------

BASELINE_WEEKS = (0, 25)
MONITOR_START = 26
LOOK_EVERY = 4
SELF_CONTROL_WEEKS = 12
PHARMACY_SWITCH_MIN_MEMBERS = 3
PHARMACY_SWITCH_MIN_SHARE = 0.30
SWITCHBACK_WITHIN_WEEKS = 12
FDR_Q = 0.05
COX_LOOKS = (52, 66, 80, 92)
COX_REPLICATES = 100 if _V2 else 20  # plan v2 section 3
CUSUM_ARL = 104.0
CUSUM_GRID = (0.01, 1000.0, 51)  # D-027 (plan: 0.01-100, 41 points)
MAXSPRT_ALPHA = 0.05
EB_QUANTILE = 0.05
COMPOSITE_WITHIN_WEEKS = 8

OUTCOMES = ("switch", "discontinue", "addon", "er")
NEGATIVE_CONTROLS = ("injury_er", "dental")

# --- Plan 6 and 7: scenarios and metrics ---------------------------------------------------------

EFFECT_SIZES = (1.0, 1.25, 1.5, 2.0, 3.0)
POPULATIONS = (5_000, 20_000, 50_000)
CHURN_LEVELS = ("low", "medium", "high")
REPLICATES_NULL = 100
REPLICATES_DEFECT = 100 if _V2 else 50  # plan v2 section 3
FAMILY_WISE_FAIL = 0.20 if _V2 else None  # plan v2 section 2
DETECTION_WINDOW = (40, 91)
BOOTSTRAP_RESAMPLES = 2_000


@dataclass(frozen=True)
class Scenario:
    """One cell of the plan 6 grid."""

    index: int
    effect_size: float
    population: int
    churn: str

    @property
    def defect(self) -> bool:
        return self.effect_size != 1.0

    @property
    def replicates(self) -> int:
        return REPLICATES_DEFECT if self.defect else REPLICATES_NULL

    @property
    def label(self) -> str:
        return f"RR{self.effect_size:g}_N{self.population}_{self.churn}"


def scenarios() -> list[Scenario]:
    """The 45 scenarios, indexed with RR fastest, then population, then churn (plan 6)."""
    out: list[Scenario] = []
    for churn in CHURN_LEVELS:
        for population in POPULATIONS:
            for effect in EFFECT_SIZES:
                out.append(Scenario(len(out), effect, population, churn))
    return out


def plan_hash(path: Path = PLAN) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_plan_hash(path: Path = PLAN_HASH_FILE) -> str:
    return path.read_text().split()[0]


def check_plan_frozen() -> None:
    """Refuse to run if the plan differs from the hash committed before any replicate."""
    actual, frozen = plan_hash(), frozen_plan_hash()
    if actual != frozen:
        raise RuntimeError(f"simulation plan hash {actual} differs from the frozen {frozen}")
