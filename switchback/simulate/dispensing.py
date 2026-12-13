"""Seeded dispensing simulator with fictional manufacturers and planted defects (plan section 4).

One replicate simulates 104 weeks. Each week:

1. **Supply events** at each pharmacy and molecule: stockouts end; new contract changes (permanent
   switch of the stocked manufacturer) and stockouts (temporary substitute for 2-8 weeks) are
   drawn. These are the pharmacy-driven switches.
2. **Fills** for members whose fill week it is (one fill per 4-week cycle, fixed phase). The
   member gets the stocked manufacturer, unless a DAW 2 request (patient) or a DAW 1 code
   (prescriber; keeps the current manufacturer) applies. A fill whose manufacturer differs from
   the member's current one is a **switch**, with its true cause recorded.
3. **Outcomes** for the cycle: a latent adverse experience (raised by a recent switch, the nocebo
   effect, and by a planted defect), which can lead to a patient-driven switch request,
   discontinuation, add-on therapy or an ER visit; background outcomes; and two negative-control
   outcomes no product affects.

Everything observable is returned as arrays (fills and outcome events), with the ground truth
kept separately. Only fictional manufacturers appear.

**Warm-up (plan v2 section 1, D-032).** With ``config.BURN_IN_WEEKS`` > 0 the loop starts at week
-BURN_IN_WEEKS. In the warm-up, supply events run, members already on therapy at week 0 (cohort
start 0) fill every cycle, and adverse experiences and the switch requests they cause are drawn,
so current manufacturer, previous manufacturer and DAW 2 requests at week 0 have a history.
Nothing is observed (no fill or event before week 0 is written) and nobody leaves therapy in the
warm-up. With 0 warm-up weeks (plan v1) the random draws are exactly those of v1.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from switchback.simulate import config as c
from switchback.simulate.population import Cohort

TRUE_NONE, TRUE_PHARMACY, TRUE_PATIENT = 0, 1, 2
# "No stockout" marker. It must not be a week number: warm-up weeks are negative (plan v2), so
# the v1 marker -1 would collide with week -1 and end every pharmacy's stock there.
NO_STOCKOUT = -(10**6)
EVENT_TYPES = (*c.OUTCOMES, *c.NEGATIVE_CONTROLS)  # "switch" here is the latent request
EVENT_CODE = {name: i for i, name in enumerate(EVENT_TYPES)}


@dataclass(frozen=True)
class Defect:
    """Ground truth for one replicate: the defective cell, or none (plan 4)."""

    molecule: int | None
    manufacturer: int | None
    effect_size: float
    start: int = c.DEFECT_START
    end: int = c.DEFECT_END

    def as_json(self, molecules: tuple[str, ...]) -> dict[str, Any]:
        if self.molecule is None or self.manufacturer is None:
            return {"defect": False}
        return {
            "defect": True,
            "molecule": molecules[self.molecule],
            "manufacturer": c.MANUFACTURERS[self.manufacturer],
            "cell": cell_index(self.molecule, self.manufacturer),
            "start_week": self.start,
            "end_week": self.end,
            "effect_size": self.effect_size,
        }


def cell_index(molecule: int, manufacturer: int) -> int:
    return molecule * len(c.MANUFACTURERS) + manufacturer


@dataclass
class Replicate:
    """Observable data and ground truth of one simulated replicate."""

    molecules: tuple[str, ...]
    n_pharmacies: int
    defect: Defect
    # fills
    fill_member: np.ndarray
    fill_week: np.ndarray
    fill_molecule: np.ndarray
    fill_manufacturer: np.ndarray
    fill_pharmacy: np.ndarray
    fill_daw: np.ndarray
    fill_switched: np.ndarray
    fill_from: np.ndarray  # manufacturer before the switch (-1 when no switch)
    fill_true_cause: np.ndarray
    # outcome events (observed claims; the latent switch request is not observable)
    event_member: np.ndarray
    event_week: np.ndarray
    event_type: np.ndarray
    event_molecule: np.ndarray
    event_manufacturer: np.ndarray
    supply_events: dict[str, int] = field(default_factory=dict)

    @property
    def n_cells(self) -> int:
        return len(self.molecules) * len(c.MANUFACTURERS)


def draw_defect(effect_size: float, n_molecules: int, rng: np.random.Generator) -> Defect:
    """Defective cell drawn with probability proportional to starting share (plan 4)."""
    if effect_size == 1.0:
        return Defect(None, None, 1.0)
    shares = np.tile(np.array(c.START_SHARES), n_molecules)
    cell = int(rng.choice(shares.size, p=shares / shares.sum()))
    return Defect(cell // len(c.MANUFACTURERS), cell % len(c.MANUFACTURERS), effect_size)


def _other_manufacturer(current: np.ndarray, rng: np.random.Generator, drift: bool) -> np.ndarray:
    """A manufacturer different from ``current``, by share (or the cheapest with drift)."""
    shares = np.array(c.START_SHARES)
    k = shares.size
    out = np.empty_like(current)
    for i, cur in enumerate(current):
        if drift and cur != c.CHEAPEST and rng.random() < c.DRIFT_TO_CHEAPEST:
            out[i] = c.CHEAPEST
            continue
        p = shares.copy()
        p[cur] = 0.0
        out[i] = rng.choice(k, p=p / p.sum())
    return out


def _request_switch(
    members: np.ndarray,
    previous: np.ndarray,
    current: np.ndarray,
    daw_target: np.ndarray,
    rng: np.random.Generator,
) -> None:
    """A latent patient-driven switch request, honored by DAW 2 on later fills with
    probability 0.6: back to the previous manufacturer (a switchback) when it differs from the
    current one, otherwise to another manufacturer drawn by share."""
    target = previous[members].copy()
    needs_other = (target < 0) | (target == current[members])
    if needs_other.any():
        target[needs_other] = _other_manufacturer(current[members][needs_other], rng, False)
    persist = rng.random(members.size) < c.DAW2_PERSIST
    daw_target[members[persist]] = target[persist]


def _winter(week: int) -> bool:
    return any(lo <= week <= hi for lo, hi in c.WINTER_WEEKS)


def simulate(cohort: Cohort, churn: str, defect: Defect, rng: np.random.Generator) -> Replicate:
    """Simulate one replicate (plan 4)."""
    n = cohort.size
    n_mol = len(cohort.molecules)
    k = len(c.MANUFACTURERS)
    shares = np.array(c.START_SHARES)
    n_pharm = max(c.MIN_PHARMACIES, -(-n // c.MEMBERS_PER_PHARMACY))
    drift = churn in ("medium", "high")
    weekly_rate = c.CHURN_RATES[churn] / 52.0

    stock = rng.choice(k, size=(n_pharm, n_mol), p=shares)
    stockout_until = np.full((n_pharm, n_mol), NO_STOCKOUT)
    stockout_return = np.full((n_pharm, n_mol), NO_STOCKOUT)

    pharmacy = rng.integers(0, n_pharm, n)
    phase = rng.integers(0, c.CYCLE_WEEKS, n)
    current = np.full(n, -1)
    previous = np.full(n, -1)
    daw_target = np.full(n, -1)
    active = np.ones(n, dtype=bool)

    fills: dict[str, list[np.ndarray]] = {
        name: []
        for name in (
            "member", "week", "molecule", "manufacturer", "pharmacy", "daw", "switched",
            "from", "cause",
        )
    }  # fmt: skip
    events: dict[str, list[np.ndarray]] = {
        name: [] for name in ("member", "week", "type", "molecule", "manufacturer")
    }
    supply = {"contract_changes": 0, "stockouts": 0}

    def add_events(members: np.ndarray, weeks: np.ndarray, kind: str) -> None:
        keep = weeks < c.WEEKS
        members, weeks = members[keep], weeks[keep]
        events["member"].append(members)
        events["week"].append(weeks)
        events["type"].append(np.full(members.size, EVENT_CODE[kind]))
        events["molecule"].append(cohort.molecule[members])
        events["manufacturer"].append(current[members])

    for week in range(-c.BURN_IN_WEEKS, c.WEEKS):
        warm_up = week < 0
        # 1. Supply events: stockouts end, then new contract changes and stockouts.
        ending = stockout_until == week
        stock[ending] = stockout_return[ending]
        stockout_until[ending] = NO_STOCKOUT
        stockout_return[ending] = NO_STOCKOUT
        hit = np.argwhere(rng.random((n_pharm, n_mol)) < weekly_rate)
        if hit.size:
            contract = rng.random(len(hit)) < c.CONTRACT_SHARE
            for (p, m), is_contract in zip(hit, contract, strict=True):
                in_stockout = stockout_until[p, m] != NO_STOCKOUT
                if is_contract:
                    base = stockout_return[p, m] if in_stockout else stock[p, m]
                    new = _other_manufacturer(np.array([base]), rng, drift)[0]
                    if in_stockout:
                        stockout_return[p, m] = new
                    else:
                        stock[p, m] = new
                    supply["contract_changes"] += 1
                elif not in_stockout:
                    stockout_return[p, m] = stock[p, m]
                    stock[p, m] = _other_manufacturer(np.array([stock[p, m]]), rng, False)[0]
                    low, high = c.STOCKOUT_WEEKS
                    stockout_until[p, m] = week + int(rng.integers(low, high + 1))
                    supply["stockouts"] += 1

        # 2. Fills.
        on_therapy = (cohort.start == 0) if warm_up else (cohort.start <= week)
        due = np.flatnonzero(
            active & on_therapy & (cohort.stop >= week) & (phase == week % c.CYCLE_WEEKS)
        )
        if due.size == 0:
            continue
        moves = rng.random(due.size) < c.MOVE_PER_CYCLE
        pharmacy[due[moves]] = rng.integers(0, n_pharm, int(moves.sum()))
        mol = cohort.molecule[due]
        dispensed = stock[pharmacy[due], mol].copy()
        daw = np.zeros(due.size, dtype=int)
        daw1 = (rng.random(due.size) < c.DAW1_RATE) & (current[due] >= 0)
        dispensed[daw1] = current[due][daw1]
        daw[daw1] = 1
        daw2 = daw_target[due] >= 0
        dispensed[daw2] = daw_target[due][daw2]
        daw[daw2] = 2
        switched = (current[due] >= 0) & (dispensed != current[due])
        cause = np.where(switched, np.where(daw == 2, TRUE_PATIENT, TRUE_PHARMACY), TRUE_NONE)
        from_mfr = np.where(switched, current[due], -1)
        previous[due[switched]] = current[due[switched]]
        current[due] = dispensed

        if not warm_up:
            for name, values in (
                ("member", due), ("week", np.full(due.size, week)), ("molecule", mol),
                ("manufacturer", dispensed), ("pharmacy", pharmacy[due]), ("daw", daw),
                ("switched", switched), ("from", from_mfr), ("cause", cause),
            ):  # fmt: skip
                fills[name].append(values)

        # 3. Outcomes for the cycle.
        p_adverse = np.full(due.size, c.P_ADVERSE)
        p_adverse[switched] *= c.NOCEBO_MULTIPLIER
        if defect.molecule is not None and defect.start <= week <= defect.end:
            on_defect = (mol == defect.molecule) & (dispensed == defect.manufacturer)
            p_adverse[on_defect] *= defect.effect_size
        adverse = rng.random(due.size) < p_adverse
        if warm_up:
            # Only the latent switch request is drawn; nothing is observed and nobody leaves.
            request = (adverse & (rng.random(due.size) < c.P_GIVEN_ADVERSE["switch"])) | (
                rng.random(due.size) < c.P_BACKGROUND["switch"]
            )
            _request_switch(due[request], previous, current, daw_target, rng)
            continue
        later = week + rng.integers(0, c.CYCLE_WEEKS, due.size)

        for outcome in c.OUTCOMES:
            background = c.P_BACKGROUND[outcome]
            if outcome == "er" and _winter(week):
                background *= c.WINTER_ER_MULTIPLIER
            occurs = (adverse & (rng.random(due.size) < c.P_GIVEN_ADVERSE[outcome])) | (
                rng.random(due.size) < background
            )
            members = due[occurs]
            if outcome == "switch":
                _request_switch(members, previous, current, daw_target, rng)
            elif outcome == "discontinue":
                stop_week = week + c.CYCLE_WEEKS
                observed = members[cohort.stop[members] >= stop_week]
                add_events(observed, np.full(observed.size, stop_week), "discontinue")
                active[members] = False
            else:
                add_events(members, later[occurs], outcome)
        for outcome in c.NEGATIVE_CONTROLS:
            occurs = rng.random(due.size) < c.P_NEGATIVE_CONTROL[outcome]
            add_events(due[occurs], later[occurs], outcome)

    def cat(parts: list[np.ndarray], dtype: Any = int) -> np.ndarray:
        return np.concatenate(parts).astype(dtype) if parts else np.array([], dtype=dtype)

    return Replicate(
        molecules=cohort.molecules,
        n_pharmacies=n_pharm,
        defect=defect,
        fill_member=cat(fills["member"]),
        fill_week=cat(fills["week"]),
        fill_molecule=cat(fills["molecule"]),
        fill_manufacturer=cat(fills["manufacturer"]),
        fill_pharmacy=cat(fills["pharmacy"]),
        fill_daw=cat(fills["daw"]),
        fill_switched=cat(fills["switched"], bool),
        fill_from=cat(fills["from"]),
        fill_true_cause=cat(fills["cause"]),
        event_member=cat(events["member"]),
        event_week=cat(events["week"]),
        event_type=cat(events["type"]),
        event_molecule=cat(events["molecule"]),
        event_manufacturer=cat(events["manufacturer"]),
        supply_events=supply,
    )
