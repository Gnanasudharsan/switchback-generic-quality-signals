"""Therapy episodes from the Synthea population and resampled member cohorts (plan sections 2-3).

Synthea writes one row per medication order to ``medications.csv`` (columns include ``START``,
``STOP``, ``PATIENT`` and ``DESCRIPTION``). A **therapy episode** is one patient's orders for one
study molecule, from the earliest start to the latest stop (an empty stop means still active at
the end of the export). Combination products (a ``/`` in the description) are not counted.

Resampling (plan 2): a member is a draw, with replacement, of one episode. The simulation window
of 104 weeks is laid over the episode's own timeline: it ends ``offset`` weeks before the end of
the Synthea export (``offset`` uniform on 0-104), and the member is on therapy for the weeks of the
window the episode covers. Draws whose episode does not overlap their window are drawn again.
This keeps the realistic mix of members already on therapy at week 0 and members starting later.
"""

from __future__ import annotations

import csv
import datetime as dt
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from switchback.simulate.config import MIN_MEMBERS_PER_MOLECULE, MOLECULE_ROWS, WEEKS


@dataclass(frozen=True)
class Episode:
    patient: str
    molecule: str
    start: dt.date
    stop: dt.date | None


def _date(text: str) -> dt.date | None:
    text = text.strip()
    return dt.date.fromisoformat(text[:10]) if text else None


def molecule_of(description: str, molecules: list[str]) -> str | None:
    """The study molecule a single-ingredient medication description names, if any."""
    lowered = description.lower()
    if "/" in lowered:
        return None
    for molecule in molecules:
        if molecule in lowered:
            return molecule
    return None


def read_episodes(medications_csv: Path) -> tuple[list[Episode], dt.date]:
    """Episodes for every candidate molecule, and the last date in the export."""
    candidates = [m for _, row in MOLECULE_ROWS for m in row]
    starts: dict[tuple[str, str], dt.date] = {}
    stops: dict[tuple[str, str], dt.date | None] = {}
    last = dt.date.min
    with medications_csv.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            start = _date(row["START"])
            stop = _date(row["STOP"])
            for day in (start, stop):
                if day and day > last:
                    last = day
            molecule = molecule_of(row["DESCRIPTION"], candidates)
            if molecule is None or start is None:
                continue
            key = (row["PATIENT"], molecule)
            if key not in starts or start < starts[key]:
                starts[key] = start
            previous = stops.get(key)
            if key not in stops or (previous is not None and (stop is None or stop > previous)):
                stops[key] = stop
    episodes = [Episode(p, m, starts[(p, m)], stops[(p, m)]) for (p, m) in sorted(starts)]
    return episodes, last


def members_per_molecule(episodes: list[Episode]) -> dict[str, int]:
    patients: dict[str, set[str]] = defaultdict(set)
    for episode in episodes:
        patients[episode.molecule].add(episode.patient)
    return {m: len(p) for m, p in sorted(patients.items())}


def select_molecules(counts: dict[str, int]) -> dict[str, str | None]:
    """Per condition row, the first molecule with enough members (plan 2), or None (row dropped)."""
    chosen: dict[str, str | None] = {}
    for condition, row in MOLECULE_ROWS:
        chosen[condition] = next(
            (m for m in row if counts.get(m, 0) >= MIN_MEMBERS_PER_MOLECULE), None
        )
    return chosen


@dataclass
class Cohort:
    """Members of one replicate: molecule index and on-therapy weeks [start, stop] (inclusive)."""

    molecule: np.ndarray  # int, index into ``molecules``
    start: np.ndarray  # int week
    stop: np.ndarray  # int week
    molecules: tuple[str, ...]

    @property
    def size(self) -> int:
        return int(self.molecule.size)


def draw_cohort(
    episodes: list[Episode],
    molecules: tuple[str, ...],
    export_end: dt.date,
    size: int,
    rng: np.random.Generator,
) -> Cohort:
    """Draw ``size`` members with replacement and lay the 104-week window over each (plan 2)."""
    pool = [e for e in episodes if e.molecule in molecules]
    index_of = {m: i for i, m in enumerate(molecules)}
    start_days = np.array([(e.start - export_end).days for e in pool])
    stop_days = np.array([(e.stop - export_end).days if e.stop else 0 for e in pool])
    mol = np.array([index_of[e.molecule] for e in pool])
    out_mol: list[np.ndarray] = []
    out_start: list[np.ndarray] = []
    out_stop: list[np.ndarray] = []
    have = 0
    while have < size:
        n = (size - have) * 2
        pick = rng.integers(0, len(pool), n)
        offset = rng.integers(0, WEEKS + 1, n)
        window_end_day = -7 * offset  # days relative to the export end
        window_start_day = window_end_day - 7 * WEEKS
        first = np.ceil((start_days[pick] - window_start_day) / 7).astype(int)
        last = np.floor((stop_days[pick] - window_start_day) / 7).astype(int)
        first = np.maximum(first, 0)
        last = np.minimum(last, WEEKS - 1)
        keep = first <= last
        take = np.flatnonzero(keep)[: size - have]
        out_mol.append(mol[pick][take])
        out_start.append(first[take])
        out_stop.append(last[take])
        have += take.size
    return Cohort(
        np.concatenate(out_mol), np.concatenate(out_start), np.concatenate(out_stop), molecules
    )
