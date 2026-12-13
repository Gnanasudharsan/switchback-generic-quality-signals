"""Synthetic FHIR R4 bundle: Patient, Organization and MedicationDispense with NDC coding.

The bundle is a ``collection`` of plain JSON resources (no FHIR library needed):

- ``Patient``: a synthetic member (id only, plus a ``meta.tag`` marking synthetic data and the
  preferred language as ``communication``). No name, birth date or address.
- ``Organization``: each synthetic pharmacy and each **fictional** manufacturer.
- ``MedicationDispense``: one per fill, ``status`` completed, ``medicationCodeableConcept`` coded
  with the synthetic NDC (system ``http://hl7.org/fhir/sid/ndc``), ``subject`` and ``performer``
  references, ``quantity`` 30 tablets, ``daysSupply`` 28 days and ``whenHandedOver``.

Fills are dated from a fixed synthetic reference date (week 0 = ``REFERENCE_DATE``).
``validate_bundle`` checks the structure the tests and the HAPI round trip rely on: resource
types, required elements, fullUrl/id agreement and that every reference resolves in the bundle.

``fullUrl`` values are ``urn:uuid:`` URIs, which FHIR requires to hold a real lowercase RFC 4122
UUID. Each one is a name-based UUID (version 5) of ``"<resourceType>/<id>"``, so the same resource
always gets the same UUID; the readable synthetic id (``SYN-M000001``) stays in ``resource.id``.
Each resource also carries a one-line generated narrative (``text``), as FHIR recommends (dom-6).
"""

from __future__ import annotations

import datetime as dt
import re
import uuid
from typing import Any

from switchback.recall.catalog import Product, by_ndc
from switchback.recall.synthetic import DispensingData

NDC_SYSTEM = "http://hl7.org/fhir/sid/ndc"
SYNTHETIC_TAG = {
    "system": "https://github.com/Gnanasudharsan/switchback-generic-quality-signals/tags",
    "code": "synthetic",
    "display": "Synthetic data (fictional manufacturers, synthetic members)",
}
REFERENCE_DATE = dt.date(2026, 1, 5)  # synthetic week 0 (a Monday)
LANGUAGE_DISPLAY = {"en": "English", "es": "Spanish", "zh": "Chinese", "vi": "Vietnamese"}
_ID = re.compile(r"^[A-Za-z0-9\-.]{1,64}$")  # FHIR id datatype
_UUID_URN = re.compile(r"^urn:uuid:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
UUID_NAMESPACE = uuid.uuid5(
    uuid.NAMESPACE_URL, "https://github.com/Gnanasudharsan/switchback-generic-quality-signals"
)


def full_url(resource_type: str, resource_id: str) -> str:
    """The stable ``urn:uuid:`` fullUrl for one resource (UUID v5 of ``type/id``)."""
    return f"urn:uuid:{uuid.uuid5(UUID_NAMESPACE, f'{resource_type}/{resource_id}')}"


def _org_id(name: str) -> str:
    return "MFR-" + re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-")


def _narrative(summary: str) -> dict[str, str]:
    """A minimal generated narrative; ``summary`` must already be plain, XHTML-safe text."""
    return {
        "status": "generated",
        "div": f'<div xmlns="http://www.w3.org/1999/xhtml">{summary} (synthetic data)</div>',
    }


def _entry(resource: dict[str, Any], summary: str) -> dict[str, Any]:
    resource.setdefault("meta", {})["tag"] = [SYNTHETIC_TAG]
    resource["text"] = _narrative(summary)
    return {"fullUrl": full_url(resource["resourceType"], resource["id"]), "resource": resource}


def build_bundle(
    data: DispensingData, catalog: list[Product], max_fills: int | None = None
) -> dict[str, Any]:
    """A FHIR R4 collection bundle for the members, pharmacies and fills in ``data``."""
    products = by_ndc(catalog)
    fills = data.fills if max_fills is None else data.fills[:max_fills]
    member_ids = {f.member_id for f in fills}
    pharmacy_ids = {f.pharmacy_id for f in fills}
    makers = sorted({products[f.ndc].manufacturer for f in fills})
    entries: list[dict[str, Any]] = []
    for member in data.members:
        if member.member_id not in member_ids:
            continue
        entries.append(
            _entry(
                {
                    "resourceType": "Patient",
                    "id": member.member_id,
                    "communication": [
                        {
                            "language": {
                                "coding": [
                                    {
                                        "system": "urn:ietf:bcp:47",
                                        "code": member.language,
                                        "display": LANGUAGE_DISPLAY.get(member.language),
                                    }
                                ]
                            },
                            "preferred": True,
                        }
                    ],
                },
                f"Synthetic member {member.member_id}",
            )
        )
    for pharmacy in data.pharmacies:
        if pharmacy.pharmacy_id not in pharmacy_ids:
            continue
        entries.append(
            _entry(
                {
                    "resourceType": "Organization",
                    "id": pharmacy.pharmacy_id,
                    "active": True,
                    "type": [{"text": "Pharmacy (synthetic)"}],
                    "name": pharmacy.name,
                },
                f"Synthetic pharmacy {pharmacy.pharmacy_id}",
            )
        )
    for maker in makers:
        entries.append(
            _entry(
                {
                    "resourceType": "Organization",
                    "id": _org_id(maker),
                    "active": True,
                    "type": [{"text": "Manufacturer (fictional)"}],
                    "name": maker,
                },
                f"Fictional manufacturer {maker}",
            )
        )
    for index, fill in enumerate(fills):
        product = products[fill.ndc]
        handed = REFERENCE_DATE + dt.timedelta(weeks=fill.week)
        entries.append(
            _entry(
                {
                    "resourceType": "MedicationDispense",
                    "id": f"SYN-MD{index:08d}",
                    "status": "completed",
                    "medicationCodeableConcept": {
                        "coding": [
                            {
                                "system": NDC_SYSTEM,
                                "code": product.ndc,
                                "display": f"{product.molecule} {product.strength} "
                                f"{product.dosage_form} ({product.manufacturer}, synthetic)",
                            }
                        ],
                        "text": f"{product.molecule} {product.strength.lower()} tablet",
                    },
                    "subject": {"reference": full_url("Patient", fill.member_id)},
                    "performer": [
                        {"actor": {"reference": full_url("Organization", fill.pharmacy_id)}}
                    ],
                    "quantity": {
                        "value": 30,
                        "unit": "tablet",
                        "system": "http://terminology.hl7.org/CodeSystem/v3-orderableDrugForm",
                        "code": "TAB",
                    },
                    "daysSupply": {
                        "value": 28,
                        "unit": "day",
                        "system": "http://unitsofmeasure.org",
                        "code": "d",
                    },
                    "whenHandedOver": handed.isoformat(),
                    "note": [{"text": f"Manufacturer: {product.manufacturer} (fictional)"}],
                },
                f"Dispense of NDC {product.ndc} on {handed.isoformat()}",
            )
        )
    return {
        "resourceType": "Bundle",
        "id": "switchback-synthetic-demo",
        "meta": {"tag": [SYNTHETIC_TAG]},
        "type": "collection",
        "timestamp": dt.datetime.combine(REFERENCE_DATE, dt.time(), dt.UTC).isoformat(),
        "entry": entries,
    }


REQUIRED = {
    "Patient": ("id",),
    "Organization": ("id", "name"),
    "MedicationDispense": ("id", "status", "medicationCodeableConcept", "subject"),
}
DISPENSE_STATUSES = {
    "preparation", "in-progress", "cancelled", "on-hold", "completed", "entered-in-error",
    "stopped", "declined", "unknown",
}  # fmt: skip


def validate_bundle(bundle: dict[str, Any]) -> list[str]:
    """Structural problems (empty when the bundle passes)."""
    problems: list[str] = []
    if bundle.get("resourceType") != "Bundle":
        problems.append("not a Bundle")
    if bundle.get("type") != "collection":
        problems.append("bundle type is not collection")
    urls = {e.get("fullUrl") for e in bundle.get("entry", [])}
    for i, entry in enumerate(bundle.get("entry", [])):
        resource = entry.get("resource", {})
        kind = resource.get("resourceType")
        if kind not in REQUIRED:
            problems.append(f"entry {i}: unexpected resourceType {kind}")
            continue
        for field in REQUIRED[kind]:
            if field not in resource:
                problems.append(f"entry {i}: {kind} missing {field}")
        if not _ID.match(str(resource.get("id", ""))):
            problems.append(f"entry {i}: invalid id {resource.get('id')!r}")
        url = str(entry.get("fullUrl", ""))
        if not _UUID_URN.match(url):
            problems.append(f"entry {i}: fullUrl is not a lowercase urn:uuid")
        elif url != full_url(str(kind), str(resource.get("id"))):
            problems.append(f"entry {i}: fullUrl does not match id")
        if kind == "MedicationDispense":
            if resource.get("status") not in DISPENSE_STATUSES:
                problems.append(f"entry {i}: invalid status")
            codings = resource.get("medicationCodeableConcept", {}).get("coding", [])
            if not any(
                c.get("system") == NDC_SYSTEM
                and re.match(r"^\d{5}-\d{4}-\d{2}$", c.get("code", ""))
                for c in codings
            ):
                problems.append(f"entry {i}: no NDC coding")
            refs = [resource["subject"]["reference"]] + [
                p["actor"]["reference"] for p in resource.get("performer", [])
            ]
            for ref in refs:
                if ref not in urls:
                    problems.append(f"entry {i}: unresolved reference {ref}")
    return problems
