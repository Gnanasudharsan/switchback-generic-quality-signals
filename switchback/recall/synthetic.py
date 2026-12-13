"""Synthetic dispensing data for the recall-response demo, from the Phase 6 simulator.

Members, pharmacies and fills come from one simulated replicate (fictional manufacturers only).
Identifiers are synthetic (``SYN-M000001``, ``SYN-PH0001``) and each fill carries the synthetic
NDC of its fictional product. Preferred languages are drawn from a fixed, seeded distribution so
the outreach queue has non-English drafts to test. No real person, pharmacy or manufacturer.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from pydantic import BaseModel

from switchback.recall.catalog import synthetic_ndc
from switchback.simulate.dispensing import Replicate

LANGUAGES: tuple[str, ...] = ("en", "es", "zh", "vi")
LANGUAGE_WEIGHTS: tuple[float, ...] = (0.75, 0.15, 0.06, 0.04)
DEMO_SEED = 20261213


class Member(BaseModel):
    member_id: str
    language: str
    home_pharmacy_id: str


class Pharmacy(BaseModel):
    pharmacy_id: str
    name: str


class Fill(BaseModel):
    member_id: str
    week: int
    ndc: str
    pharmacy_id: str


class DispensingData(BaseModel):
    """Everything the recall workflow reads. Synthetic only."""

    synthetic: bool = True
    members: list[Member]
    pharmacies: list[Pharmacy]
    fills: list[Fill]

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.model_dump_json())

    @classmethod
    def load(cls, path: Path) -> DispensingData:
        return cls.model_validate(json.loads(path.read_text()))


def member_id(index: int) -> str:
    return f"SYN-M{index:06d}"


def pharmacy_id(index: int) -> str:
    return f"SYN-PH{index:04d}"


def from_replicate(rep: Replicate, seed: int = DEMO_SEED) -> DispensingData:
    """Turn a simulated replicate into named synthetic records."""
    rng = np.random.default_rng(seed)
    members_seen = np.unique(rep.fill_member)
    language = rng.choice(len(LANGUAGES), size=members_seen.size, p=LANGUAGE_WEIGHTS)
    last_pharmacy: dict[int, int] = {}
    for m, p in zip(rep.fill_member.tolist(), rep.fill_pharmacy.tolist(), strict=True):
        last_pharmacy[m] = p
    members = [
        Member(
            member_id=member_id(int(m)),
            language=LANGUAGES[int(lang)],
            home_pharmacy_id=pharmacy_id(last_pharmacy[int(m)]),
        )
        for m, lang in zip(members_seen.tolist(), language.tolist(), strict=True)
    ]
    pharmacies = [
        Pharmacy(pharmacy_id=pharmacy_id(i), name=f"Synthetic Pharmacy {i:04d}")
        for i in range(rep.n_pharmacies)
    ]
    fills = [
        Fill(
            member_id=member_id(int(m)),
            week=int(w),
            ndc=synthetic_ndc(int(mfr), rep.molecules[int(mol)]),
            pharmacy_id=pharmacy_id(int(p)),
        )
        for m, w, mol, mfr, p in zip(
            rep.fill_member.tolist(),
            rep.fill_week.tolist(),
            rep.fill_molecule.tolist(),
            rep.fill_manufacturer.tolist(),
            rep.fill_pharmacy.tolist(),
            strict=True,
        )
    ]
    return DispensingData(members=members, pharmacies=pharmacies, fills=fills)
