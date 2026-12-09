"""Fetch scope: which ingredients the large sources (FAERS, SDUD, labels) are restricted to.

FAERS and SDUD are far too large to take whole, so Phase 2 fetches them only for a *candidate*
ingredient set. The set is deliberately a **superset** of what protocol-v1 can select, so no
eligible event is lost to the fetch step. It applies only the protocol rules that need no
identity resolution (Section 3, steps 1, 3, 4 and 5, in loose form):

1. openFDA enforcement, ``product_type = Drugs``, Class I or II, ``recall_initiation_date`` in
   2014-01-01..2024-12-31.
2. Not *labeling/packaging text only* (Appendix A).
3. At least one product concept (from the record's NDCs or openFDA RxCUIs) is a single-ingredient
   drug whose RxNorm dose form contains ``Tablet`` or ``Capsule``.

Steps 2 (ANDA), 6 (multisource), 7 (event grouping) and 8 (firm resolution) are applied later,
in Phase 3 and Phase 5, on top of this scope. Records the scope cannot resolve (no NDC and no
RxCUI) are counted in the manifest; the protocol excludes them anyway (step 2).
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Iterable
from typing import Any

INDEX_START = dt.date(2014, 1, 1)
INDEX_END = dt.date(2024, 12, 31)
ORAL_SOLID = re.compile(r"\b(Tablet|Capsule)s?\b", re.IGNORECASE)


def record_in_period(record: dict[str, Any]) -> bool:
    """Protocol step 1 (and the labeling-only part of step 5)."""
    started = record.get("recall_initiation_date")
    return (
        record.get("product_type") == "Drugs"
        and record.get("classification") in {"Class I", "Class II"}
        and started is not None
        and INDEX_START <= started <= INDEX_END
        and not record.get("reason_labeling_only")
    )


def is_single_oral_solid(concept: dict[str, Any]) -> bool:
    """Single-ingredient concept whose dose form is a tablet or capsule."""
    forms = " ".join(concept.get("dose_form_names") or [])
    if not forms:
        forms = concept.get("name") or ""
    return (
        concept.get("is_multiple_ingredient") is False
        and len(set(concept.get("ingredient_rxcuis") or [])) == 1
        and bool(ORAL_SOLID.search(forms))
    )


def record_rxcuis(
    record: dict[str, Any],
    ndc_to_rxcuis: dict[str, set[str]],
    product_to_ndc11s: dict[str, set[str]],
) -> set[str]:
    """All RxCUIs a recall record points to: openFDA RxCUIs plus RxCUIs of its NDCs."""
    from switchback.ingest.sources.rxnorm import normalize_ndc11

    rxcuis = set(record.get("openfda_rxcui") or [])
    ndcs = set(record.get("ndcs_in_text") or []) | set(record.get("openfda_package_ndc") or [])
    ndcs |= set(record.get("openfda_product_ndc") or [])
    for ndc in ndcs:
        ndc11 = normalize_ndc11(ndc)
        targets = {ndc11} if ndc11 else product_to_ndc11s.get(ndc, set())
        for target in targets:
            rxcuis |= ndc_to_rxcuis.get(target, set())
    return rxcuis


def scope_ingredients(
    records: Iterable[dict[str, Any]],
    ndc_to_rxcuis: dict[str, set[str]],
    product_to_ndc11s: dict[str, set[str]],
    concepts: dict[str, dict[str, Any]],
) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Return ({ingredient_rxcui: name}, per-record scope decisions)."""
    ingredients: dict[str, str] = {}
    decisions: list[dict[str, Any]] = []
    for record in records:
        if not record_in_period(record):
            continue
        rxcuis = record_rxcuis(record, ndc_to_rxcuis, product_to_ndc11s)
        resolved = [concepts[r] for r in sorted(rxcuis) if r in concepts]
        qualifying = [c for c in resolved if is_single_oral_solid(c)]
        for concept in qualifying:
            ingredient = concept["ingredient_rxcuis"][0]
            ingredients.setdefault(ingredient, concept["ingredient_names"][0])
        if not rxcuis:
            decision = "unresolved: no NDC or RxCUI"
        elif not resolved:
            decision = "unresolved: RxCUI details unavailable"
        elif not qualifying:
            decision = "out of scope: not a single-ingredient tablet or capsule"
        else:
            decision = "in scope"
        decisions.append(
            {
                "recall_number": record["recall_number"],
                "decision": decision,
                "rxcuis": sorted(rxcuis),
                "ingredient_rxcuis": sorted({c["ingredient_rxcuis"][0] for c in qualifying}),
            }
        )
    return dict(sorted(ingredients.items())), decisions
