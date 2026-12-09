"""Product labels (SPL): openFDA drug labels and DailyMed SPL establishment data.

Used in Phase 3 to tell manufacturers from repackagers, relabelers and distributors:

* openFDA ``drug/label`` for scope ingredients: identifiers plus the "Manufactured by /
  for / Distributed by" lines from the package label text (not the whole label).
* DailyMed SPL XML for the same set IDs: the labeler and every listed establishment with its
  DUNS number and declared operations (for example MANUFACTURE, PACK, LABEL), where the label
  lists them.

Terms: openFDA https://open.fda.gov/terms/; DailyMed content is public NLM/FDA data
(https://dailymed.nlm.nih.gov/dailymed/about-dailymed.cfm).
"""

from __future__ import annotations

import re
from typing import Any
from xml.etree import ElementTree as ET

from pydantic import BaseModel

from switchback.ingest.common import IngestContext, as_list, clean_text, finish
from switchback.ingest.http import FetchError
from switchback.ingest.manifest import SourceRecord
from switchback.ingest.sources.faers import any_of
from switchback.ingest.sources.rxnorm import _read_staged
from switchback.ingest.validate import validate_and_stage

DATASET = "raw_labels"
LABEL_URL = "https://api.fda.gov/drug/label.json"
DAILYMED_SPL = "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/{set_id}.xml"
PAGE = 100  # labels are large; 100 per page keeps each response small
MAX_SKIP = 25000  # openFDA's paging ceiling
ROLE_LINE = re.compile(
    r"((?:Manufactured|Mfd\.?|Made|Marketed|Distributed|Packaged|Repackaged|Relabeled)"
    r"\s+(?:by|for)\s*:?[^\n]{0,160})",
    re.IGNORECASE,
)
DUNS_ROOT = "1.3.6.1.4.1.519.1"
HL7 = "{urn:hl7-org:v3}"


class LabelRecord(BaseModel):
    """One openFDA label version (current), slimmed to identity fields."""

    label_id: str
    set_id: str
    version: str | None
    effective_time: str | None
    substance_names: list[str]
    generic_names: list[str]
    brand_names: list[str]
    manufacturer_names: list[str]
    application_numbers: list[str]
    product_ndcs: list[str]
    routes: list[str]
    is_original_packager: bool | None
    role_lines: list[str]  # "Manufactured by ...", "Distributed by ..." lines


def label_row(record: dict[str, Any]) -> dict[str, Any]:
    """Slim one openFDA label to identity fields and its manufacturer/distributor lines."""
    openfda = record.get("openfda") or {}
    text = "\n".join(
        str(x)
        for key in ("package_label_principal_display_panel", "spl_unclassified_section")
        for x in (record.get(key) or [])
    )
    original = openfda.get("is_original_packager")
    return {
        "label_id": record.get("id"),
        "set_id": record.get("set_id"),
        "version": clean_text(record.get("version")),
        "effective_time": clean_text(record.get("effective_time")),
        "substance_names": as_list(openfda.get("substance_name")),
        "generic_names": as_list(openfda.get("generic_name")),
        "brand_names": as_list(openfda.get("brand_name")),
        "manufacturer_names": as_list(openfda.get("manufacturer_name")),
        "application_numbers": as_list(openfda.get("application_number")),
        "product_ndcs": as_list(openfda.get("product_ndc")),
        "routes": as_list(openfda.get("route")),
        "is_original_packager": original[0] if isinstance(original, list) and original else None,
        "role_lines": sorted({m.strip() for m in ROLE_LINE.findall(text)}),
    }


def fetch_labels(ctx: IngestContext, substance: str) -> list[dict[str, Any]]:
    """All current labels whose openFDA substance list includes ``substance`` (paged)."""
    rows: list[dict[str, Any]] = []
    skip = 0
    while skip <= MAX_SKIP:
        params = {
            "search": any_of("openfda.substance_name.exact", [substance]),
            "limit": str(PAGE),
            "skip": str(skip),
        }
        key = ctx.openfda_key()
        if key:
            params["api_key"] = key
        response = ctx.http.get(LABEL_URL, params, ok_statuses=frozenset({200, 404}))
        if response.status == 404:
            break
        payload = response.json()
        results = payload.get("results") or []
        rows.extend(label_row(r) for r in results)
        total = int(payload["meta"]["results"]["total"])
        skip += PAGE
        if skip >= total:
            break
    return rows


class Establishment(BaseModel):
    """One organization named in an SPL (labeler, registrant or establishment)."""

    set_id: str
    spl_version: str | None
    effective_time: str | None
    role: str  # labeler | registrant | establishment
    name: str | None
    duns: str | None
    operations: list[str]


def _duns(org: ET.Element) -> str | None:
    for ident in org.findall(f"{HL7}id"):
        if ident.get("root") == DUNS_ROOT:
            return ident.get("extension")
    return None


def establishments(set_id: str, xml_text: str) -> list[dict[str, Any]]:
    """Labeler, registrant and establishments (with operations) from one SPL document."""
    root = ET.fromstring(xml_text)  # noqa: S314 - NLM-served SPL, parsed without DTDs
    version = root.find(f"{HL7}versionNumber")
    effective = root.find(f"{HL7}effectiveTime")
    common = {
        "set_id": set_id,
        "spl_version": version.get("value") if version is not None else None,
        "effective_time": effective.get("value") if effective is not None else None,
    }
    rows: list[dict[str, Any]] = []
    labeler = root.find(f"{HL7}author/{HL7}assignedEntity/{HL7}representedOrganization")
    if labeler is None:
        return rows

    def add(org: ET.Element, role: str, operations: list[str]) -> None:
        name = org.find(f"{HL7}name")
        rows.append(
            {
                **common,
                "role": role,
                "name": clean_text(name.text if name is not None else None),
                "duns": _duns(org),
                "operations": operations,
            }
        )

    add(labeler, "labeler", [])
    for registrant_entity in labeler.findall(f"{HL7}assignedEntity"):
        registrant = registrant_entity.find(f"{HL7}assignedOrganization")
        if registrant is None:
            continue
        add(registrant, "registrant", [])
        for site_entity in registrant.findall(f"{HL7}assignedEntity"):
            site = site_entity.find(f"{HL7}assignedOrganization")
            if site is None:
                continue
            operations = sorted(
                {
                    code.get("displayName") or code.get("code") or ""
                    for code in site_entity.iter(f"{HL7}code")
                    if code.get("codeSystem") == "2.16.840.1.113883.3.26.1.1"
                }
                - {""}
            )
            add(site, "establishment", operations)
    return rows


def ingest_labels(ctx: IngestContext) -> SourceRecord:
    """openFDA labels for scope substances, then DailyMed establishments for those set IDs."""
    source = "labels"
    scope = _read_staged("rxnorm", "scope_ingredients")
    substances = sorted({s for row in scope for s in row["substance_names"]})
    labels: dict[str, dict[str, Any]] = {}
    for batch in ctx.http.map(lambda s: fetch_labels(ctx, s), substances, workers=4):
        for row in batch:
            labels[row["label_id"]] = row
    ctx.log(f"  labels: {len(substances)} substances, {len(labels)} labels")
    # Single-ingredient oral labels only, to keep the DailyMed pass small.
    set_ids = sorted(
        {
            row["set_id"]
            for row in labels.values()
            if len(row["substance_names"]) == 1 and "ORAL" in row["routes"]
        }
    )
    ctx.log(f"  DailyMed: {len(set_ids)} single-ingredient oral set IDs")

    def one(set_id: str) -> list[dict[str, Any]] | None:
        try:
            return establishments(set_id, ctx.http.get(DAILYMED_SPL.format(set_id=set_id)).text)
        except (FetchError, ET.ParseError) as exc:
            ctx.log(f"  DailyMed {set_id}: {type(exc).__name__}")
            return None

    results = ctx.http.map(one, set_ids, workers=4)
    failures = sum(r is None for r in results)
    sites = [row for batch in results if batch for row in batch]
    stages = [
        validate_and_stage(source, "openfda_labels", LabelRecord, list(labels.values())),
        validate_and_stage(source, "spl_establishments", Establishment, sites),
    ]
    return finish(
        ctx,
        source,
        DATASET,
        [],
        stages,
        source_version="openFDA drug/label and DailyMed SPL (current versions)",
        notes=[
            "Current label versions only; historical SPL versions are not fetched.",
            f"DailyMed documents that failed to fetch or parse: {failures}",
        ],
        descriptions={
            "openfda_labels": "openFDA labels for scope substances (identity fields only)",
            "spl_establishments": "Labeler, registrant and establishments listed in each SPL",
        },
    )
