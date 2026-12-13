"""Recall response: affected synthetic members and pharmacies, alternatives, outreach queue.

Given a recall record for one or more (synthetic) NDCs:

1. **Affected members:** members with a fill of a recalled NDC in the lookback window
   [initiation week - 12, initiation week] (three 4-week fills, the supply they may still hold).
2. **Affected pharmacies:** pharmacies that dispensed a recalled NDC in the same window, with the
   number of fills and members.
3. **Alternatives:** products of the same molecule, strength and dosage form from **other**
   fictional manufacturers with the **same Orange Book TE code** (an "A" code), excluding any
   recalled NDC.
4. **Outreach queue:** one draft per affected member, in the member's preferred language, every
   draft with status ``pending_human_approval``. Nothing is sent by this code.

``time_to_list_seconds`` measures steps 1-3. Synthetic data only; a recall record here is a demo
input, not a real recall, and every alternative is a fictional product.
"""

from __future__ import annotations

import time
from collections import defaultdict

from pydantic import BaseModel, Field

from switchback.recall.catalog import Product, by_ndc
from switchback.recall.outreach import draft_notice, translation_review_label
from switchback.recall.synthetic import DispensingData

LOOKBACK_WEEKS = 12
APPROVAL_STATUS = "pending_human_approval"


class RecallRecord(BaseModel):
    """A recall to respond to (synthetic demo input)."""

    recall_id: str
    ndcs: list[str] = Field(min_length=1)
    classification: str = "Class II"
    initiation_week: int
    reason: str = "synthetic demo recall"


class AffectedPharmacy(BaseModel):
    pharmacy_id: str
    name: str
    fills: int
    members: int


class OutreachItem(BaseModel):
    member_id: str
    pharmacy_id: str
    language: str
    template: str
    text: str
    readability: dict[str, float]
    translation_review: str | None = None
    status: str = APPROVAL_STATUS


class RecallResponse(BaseModel):
    recall_id: str
    synthetic: bool = True
    caveat: str = (
        "Synthetic demo: fictional manufacturers and synthetic members only. Not medical advice; "
        "every outreach draft needs human approval before anything is sent."
    )
    recalled_products: list[Product]
    affected_members: list[str]
    affected_pharmacies: list[AffectedPharmacy]
    alternatives: list[Product]
    outreach_queue: list[OutreachItem]
    time_to_list_seconds: float


def alternatives_for(recalled: list[Product], catalog: list[Product]) -> list[Product]:
    """Same molecule, strength, form and TE code; other manufacturers; not recalled."""
    recalled_ndcs = {p.ndc for p in recalled}
    recalled_makers = {(p.molecule, p.manufacturer) for p in recalled}
    out = []
    for product in catalog:
        maker = (product.molecule, product.manufacturer)
        if product.ndc in recalled_ndcs or maker in recalled_makers:
            continue
        for r in recalled:
            if (
                product.molecule == r.molecule
                and product.strength == r.strength
                and product.dosage_form == r.dosage_form
                and product.te_code == r.te_code
                and product.te_code.startswith("A")
            ):
                out.append(product)
                break
    return sorted(out, key=lambda p: p.ndc)


def respond(recall: RecallRecord, data: DispensingData, catalog: list[Product]) -> RecallResponse:
    """Run the recall-response workflow on synthetic data."""
    started = time.perf_counter()
    products = by_ndc(catalog)
    unknown = [n for n in recall.ndcs if n not in products]
    if unknown:
        raise ValueError(f"NDCs not in the synthetic catalog: {unknown}")
    recalled = [products[n] for n in recall.ndcs]
    ndcs = set(recall.ndcs)
    lo, hi = recall.initiation_week - LOOKBACK_WEEKS, recall.initiation_week
    affected: set[str] = set()
    fills_by_pharmacy: dict[str, int] = defaultdict(int)
    members_by_pharmacy: dict[str, set[str]] = defaultdict(set)
    last_pharmacy: dict[str, tuple[int, str]] = {}
    for fill in data.fills:
        if fill.ndc in ndcs and lo <= fill.week <= hi:
            affected.add(fill.member_id)
            fills_by_pharmacy[fill.pharmacy_id] += 1
            members_by_pharmacy[fill.pharmacy_id].add(fill.member_id)
            if fill.member_id not in last_pharmacy or fill.week >= last_pharmacy[fill.member_id][0]:
                last_pharmacy[fill.member_id] = (fill.week, fill.pharmacy_id)
    names = {p.pharmacy_id: p.name for p in data.pharmacies}
    pharmacies = [
        AffectedPharmacy(
            pharmacy_id=pid,
            name=names.get(pid, pid),
            fills=fills_by_pharmacy[pid],
            members=len(members_by_pharmacy[pid]),
        )
        for pid in sorted(fills_by_pharmacy)
    ]
    alternatives = alternatives_for(recalled, catalog)
    elapsed = time.perf_counter() - started

    language = {m.member_id: m.language for m in data.members}
    queue = []
    for member in sorted(affected):
        lang = language.get(member, "en")
        text, readability = draft_notice(lang, recalled, alternatives)
        queue.append(
            OutreachItem(
                member_id=member,
                pharmacy_id=last_pharmacy[member][1],
                language=lang,
                template=f"recall_notice_v1_{lang}",
                text=text,
                readability=readability,
                translation_review=translation_review_label(lang),
            )
        )
    return RecallResponse(
        recall_id=recall.recall_id,
        recalled_products=recalled,
        affected_members=sorted(affected),
        affected_pharmacies=pharmacies,
        alternatives=alternatives,
        outreach_queue=queue,
        time_to_list_seconds=round(elapsed, 6),
    )
