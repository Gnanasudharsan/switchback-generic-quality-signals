"""CDS Hooks service for pharmacists (FastAPI; synthetic demo; CDS Hooks 2.0).

- ``GET /cds-services``: discovery. One service, ``switchback-generic-quality``, on the
  ``order-select`` hook, with a ``draftOrders`` prefetch-free request (the medication comes in the
  context).
- ``POST /cds-services/switchback-generic-quality``: reads the NDC codings of the draft
  ``MedicationRequest`` resources in ``context.draftOrders`` and returns cards:
  - **"Under recall (synthetic demo)"** (indicator ``warning``) when the NDC is in an open
    synthetic recall, with the same-TE-code alternatives as suggestions text;
  - **"Open review signal (synthetic demo)"** (indicator ``info``) when a fictional product has
    an open behavioral signal for review, labelled "signal for review, not evidence of a quality
    defect".

Cards follow the 2.0 card schema: ``uuid``, ``summary`` (under 140 characters), ``indicator``,
``source.label`` and optional ``detail`` (markdown). No card gives medical advice: the recall card
says any change is the pharmacist's and prescriber's decision. Synthetic data only.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from switchback.recall.catalog import Product, by_ndc
from switchback.recall.response import RecallRecord, alternatives_for

SERVICE_ID = "switchback-generic-quality"
NDC_SYSTEM = "http://hl7.org/fhir/sid/ndc"
SOURCE = {
    "label": "Switchback (synthetic demo)",
    "url": "https://github.com/Gnanasudharsan/switchback-generic-quality-signals",
}
SIGNAL_CAVEAT = "Signal for review, not evidence of a quality defect."


class HookRequest(BaseModel):
    """The parts of a CDS Hooks request this service reads."""

    hook: str
    hookInstance: str  # noqa: N815 (CDS Hooks field name)
    context: dict[str, Any] = Field(default_factory=dict)


class OpenSignal(BaseModel):
    """A behavioral signal for review on a fictional product (from synthetic data)."""

    ndc: str
    description: str


def discovery() -> dict[str, Any]:
    return {
        "services": [
            {
                "hook": "order-select",
                "id": SERVICE_ID,
                "title": "Generic quality: recalls and review signals (synthetic demo)",
                "description": "Shows whether a selected generic product (synthetic NDC) is under "
                "a synthetic recall or has an open behavioral signal for review. Fictional "
                "manufacturers only.",
            }
        ]
    }


def selected_ndcs(context: dict[str, Any]) -> list[str]:
    """NDC codes of MedicationRequest resources in context.draftOrders (a FHIR Bundle)."""
    out = []
    bundle = context.get("draftOrders") or {}
    for entry in bundle.get("entry", []):
        resource = entry.get("resource", {})
        if resource.get("resourceType") != "MedicationRequest":
            continue
        for coding in resource.get("medicationCodeableConcept", {}).get("coding", []):
            if coding.get("system") == NDC_SYSTEM and coding.get("code"):
                out.append(str(coding["code"]))
    return out


def _card(summary: str, indicator: str, detail: str) -> dict[str, Any]:
    if len(summary) >= 140:
        raise ValueError("CDS Hooks card summary must be under 140 characters")
    return {
        "uuid": str(uuid.uuid4()),
        "summary": summary,
        "indicator": indicator,
        "detail": detail,
        "source": SOURCE,
    }


def cards_for(
    ndcs: list[str],
    recalls: list[RecallRecord],
    signals: list[OpenSignal],
    catalog: list[Product],
) -> list[dict[str, Any]]:
    products = by_ndc(catalog)
    cards = []
    for ndc in ndcs:
        product = products.get(ndc)
        if product is None:
            continue
        for recall in recalls:
            if ndc in recall.ndcs:
                alts = alternatives_for([product], catalog)
                alt_text = "\n".join(f"- {a.manufacturer} (synthetic NDC {a.ndc})" for a in alts)
                cards.append(
                    _card(
                        f"Under recall (synthetic demo): {product.molecule} from "
                        f"{product.manufacturer}",
                        "warning",
                        f"Synthetic recall {recall.recall_id} ({recall.classification}) covers "
                        f"NDC {ndc}. Products with the same Orange Book TE code "
                        f"({product.te_code}) from other fictional manufacturers:\n{alt_text}\n\n"
                        "Any change is the pharmacist's and prescriber's decision. Not medical "
                        "advice.",
                    )
                )
        for signal in signals:
            if signal.ndc == ndc:
                cards.append(
                    _card(
                        f"Open review signal (synthetic demo): {product.molecule} from "
                        f"{product.manufacturer}",
                        "info",
                        f"{signal.description} {SIGNAL_CAVEAT} Fictional manufacturer, "
                        "synthetic data.",
                    )
                )
    return cards


def create_app(
    catalog: list[Product], recalls: list[RecallRecord], signals: list[OpenSignal]
) -> FastAPI:
    api = FastAPI(title="Switchback CDS Hooks (synthetic demo)")

    @api.get("/cds-services")
    def services() -> dict[str, Any]:
        return discovery()

    @api.post(f"/cds-services/{SERVICE_ID}")
    def service(request: HookRequest) -> dict[str, Any]:
        if request.hook != "order-select":
            raise HTTPException(status_code=400, detail="this service answers order-select")
        return {"cards": cards_for(selected_ndcs(request.context), recalls, signals, catalog)}

    return api


def _default_app() -> FastAPI:
    from switchback.recall.build import demo_recall
    from switchback.recall.catalog import load_catalog, synthetic_ndc

    demo_signal = OpenSignal(
        ndc=synthetic_ndc(2, "amlodipine"),
        description="Patient-driven switches away from this product rose above the other "
        "manufacturers' rate in the synthetic Phase 6 data.",
    )
    return create_app(load_catalog(), [demo_recall()], [demo_signal])


app = _default_app()
