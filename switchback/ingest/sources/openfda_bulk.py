"""openFDA bulk downloads: drug enforcement (recalls) and the NDC directory.

Both are small enough to take whole from openFDA's published bulk files
(``https://api.fda.gov/download.json`` lists every partition with its export date), which is
cheaper for openFDA than paging the API. Terms: https://open.fda.gov/terms/ (CC0 data, no
endorsement implied, rate limits apply).
"""

from __future__ import annotations

import datetime as dt
import json
import re
import zipfile
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from switchback.ingest.common import (
    IngestContext,
    as_list,
    clean_text,
    finish,
    parse_yyyymmdd,
)
from switchback.ingest.manifest import FileRecord, SourceRecord, file_record
from switchback.ingest.paths import raw_dir
from switchback.ingest.recall_reasons import categorize, labeling_only, primary_category
from switchback.ingest.validate import validate_and_stage

DOWNLOAD_INDEX = "https://api.fda.gov/download.json"
DATASET = "raw_openfda"

# NDCs written in recall product descriptions: 4-4-2, 5-3-2, 5-4-1 (package) or 4-4, 5-3, 5-4
# (product), optionally preceded by "NDC". Matched on hyphenated forms only, to avoid catching
# lot numbers.
NDC_IN_TEXT = re.compile(r"(?<![\d-])(\d{4,5}-\d{3,4}(?:-\d{1,2})?)(?![\d-])")


def bulk_partitions(ctx: IngestContext, endpoint: str) -> tuple[str, list[dict[str, Any]]]:
    """Export date and partition list for ``drug/<endpoint>`` from openFDA's download index."""
    index = ctx.http.get(DOWNLOAD_INDEX, use_cache=False).json()
    entry = index["results"]["drug"][endpoint]
    return str(entry["export_date"]), list(entry["partitions"])


def download_partitions(
    ctx: IngestContext, source: str, partitions: list[dict[str, Any]]
) -> list[Path]:
    """Download each zip partition into ``data/raw/<source>/`` (skipping ones already there)."""
    paths: list[Path] = []
    for part in partitions:
        url = str(part["file"])
        dest = raw_dir(source) / url.rsplit("/", 1)[-1]
        if not dest.is_file():
            ctx.log(f"  downloading {url} ({part.get('size_mb')} MB)")
            ctx.http.stream_to_file(url, dest)
        paths.append(dest)
    return paths


def read_results(zip_path: Path) -> list[dict[str, Any]]:
    """The ``results`` array of the single JSON file inside an openFDA bulk zip."""
    with zipfile.ZipFile(zip_path) as archive:
        (name,) = [n for n in archive.namelist() if n.endswith(".json")]
        with archive.open(name) as handle:
            payload = json.load(handle)
    return list(payload["results"])


# ----- enforcement ---------------------------------------------------------------------------


class RecallRecord(BaseModel):
    """One openFDA drug enforcement record (one recalled product)."""

    recall_number: str
    event_id: str
    status: str | None
    classification: str | None
    product_type: str | None
    voluntary_mandated: str | None
    initial_firm_notification: str | None
    recalling_firm: str
    address_1: str | None
    address_2: str | None
    city: str | None
    state: str | None
    postal_code: str | None
    country: str | None
    distribution_pattern: str | None
    product_description: str | None
    product_quantity: str | None
    code_info: str | None
    more_code_info: str | None
    reason_for_recall: str | None
    reason_categories: list[str]
    reason_primary_category: str
    reason_labeling_only: bool
    recall_initiation_date: dt.date
    center_classification_date: dt.date | None
    report_date: dt.date | None
    termination_date: dt.date | None
    ndcs_in_text: list[str]
    openfda_application_number: list[str]
    openfda_brand_name: list[str]
    openfda_generic_name: list[str]
    openfda_substance_name: list[str]
    openfda_manufacturer_name: list[str]
    openfda_product_ndc: list[str]
    openfda_package_ndc: list[str]
    openfda_route: list[str]
    openfda_rxcui: list[str]
    openfda_spl_set_id: list[str]
    openfda_unii: list[str]
    source_url: str


def recall_row(record: dict[str, Any]) -> dict[str, Any]:
    """Flatten one enforcement record; dates parsed, reason categorized (Appendix A)."""
    openfda = record.get("openfda") or {}
    reason = clean_text(record.get("reason_for_recall"))
    categories = categorize(reason)
    text = " ".join(
        str(record.get(k) or "") for k in ("product_description", "code_info", "more_code_info")
    )
    number = clean_text(record.get("recall_number"))
    return {
        "recall_number": number,
        "event_id": clean_text(record.get("event_id")),
        "status": clean_text(record.get("status")),
        "classification": clean_text(record.get("classification")),
        "product_type": clean_text(record.get("product_type")),
        "voluntary_mandated": clean_text(record.get("voluntary_mandated")),
        "initial_firm_notification": clean_text(record.get("initial_firm_notification")),
        "recalling_firm": clean_text(record.get("recalling_firm")),
        "address_1": clean_text(record.get("address_1")),
        "address_2": clean_text(record.get("address_2")),
        "city": clean_text(record.get("city")),
        "state": clean_text(record.get("state")),
        "postal_code": clean_text(record.get("postal_code")),
        "country": clean_text(record.get("country")),
        "distribution_pattern": clean_text(record.get("distribution_pattern")),
        "product_description": clean_text(record.get("product_description")),
        "product_quantity": clean_text(record.get("product_quantity")),
        "code_info": clean_text(record.get("code_info")),
        "more_code_info": clean_text(record.get("more_code_info")),
        "reason_for_recall": reason,
        "reason_categories": categories,
        "reason_primary_category": primary_category(categories),
        "reason_labeling_only": labeling_only(categories),
        "recall_initiation_date": parse_yyyymmdd(record.get("recall_initiation_date")),
        "center_classification_date": parse_yyyymmdd(record.get("center_classification_date")),
        "report_date": parse_yyyymmdd(record.get("report_date")),
        "termination_date": parse_yyyymmdd(record.get("termination_date")),
        "ndcs_in_text": sorted(set(NDC_IN_TEXT.findall(text))),
        "openfda_application_number": as_list(openfda.get("application_number")),
        "openfda_brand_name": as_list(openfda.get("brand_name")),
        "openfda_generic_name": as_list(openfda.get("generic_name")),
        "openfda_substance_name": as_list(openfda.get("substance_name")),
        "openfda_manufacturer_name": as_list(openfda.get("manufacturer_name")),
        "openfda_product_ndc": as_list(openfda.get("product_ndc")),
        "openfda_package_ndc": as_list(openfda.get("package_ndc")),
        "openfda_route": as_list(openfda.get("route")),
        "openfda_rxcui": as_list(openfda.get("rxcui")),
        "openfda_spl_set_id": as_list(openfda.get("spl_set_id")),
        "openfda_unii": as_list(openfda.get("unii")),
        "source_url": (
            f'https://api.fda.gov/drug/enforcement.json?search=recall_number:"{number}"'
        ),
    }


def ingest_enforcement(ctx: IngestContext) -> SourceRecord:
    """Download the enforcement bulk file, validate, stage and load ``raw_openfda.enforcement``."""
    source = "openfda_enforcement"
    export_date, partitions = bulk_partitions(ctx, "enforcement")
    paths = download_partitions(ctx, source, partitions)
    files: list[FileRecord] = [
        file_record(p, source_url=str(part["file"]))
        for p, part in zip(paths, partitions, strict=True)
    ]
    rows = (recall_row(r) for p in paths for r in read_results(p))
    stage = validate_and_stage(source, "enforcement", RecallRecord, rows)
    return finish(
        ctx,
        source,
        DATASET,
        files,
        [stage],
        source_version=f"openFDA export {export_date}",
        descriptions={"enforcement": "openFDA drug enforcement (recalls), one row per product"},
    )


# ----- NDC directory -------------------------------------------------------------------------


class NdcProduct(BaseModel):
    """One NDC directory product (labeler + product code)."""

    product_ndc: str
    product_id: str
    labeler_name: str
    labeler_code: str
    brand_name: str | None
    generic_name: str | None
    active_ingredient_names: list[str]
    active_ingredient_strengths: list[str]
    dosage_form: str | None
    route: list[str]
    marketing_category: str | None
    application_number: str | None
    marketing_start_date: dt.date | None
    marketing_end_date: dt.date | None
    listing_expiration_date: dt.date | None
    product_type: str | None
    finished: bool | None
    dea_schedule: str | None
    pharm_class: list[str]
    spl_id: str | None
    openfda_manufacturer_name: list[str]
    openfda_rxcui: list[str]
    openfda_spl_set_id: list[str]
    openfda_is_original_packager: bool | None
    openfda_unii: list[str]


class NdcPackage(BaseModel):
    """One NDC package (product + package code)."""

    package_ndc: str
    product_ndc: str
    product_id: str
    description: str | None
    marketing_start_date: dt.date | None
    marketing_end_date: dt.date | None
    sample: bool | None


def ndc_rows(record: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Flatten one NDC product into a product row and its package rows."""
    openfda = record.get("openfda") or {}
    ingredients = record.get("active_ingredients") or []
    original = openfda.get("is_original_packager")
    product_ndc = clean_text(record.get("product_ndc"))
    product = {
        "product_ndc": product_ndc,
        "product_id": clean_text(record.get("product_id")),
        "labeler_name": clean_text(record.get("labeler_name")),
        "labeler_code": (product_ndc or "").split("-")[0] or None,
        "brand_name": clean_text(record.get("brand_name")),
        "generic_name": clean_text(record.get("generic_name")),
        "active_ingredient_names": [str(i.get("name", "")).strip() for i in ingredients],
        "active_ingredient_strengths": [str(i.get("strength", "")).strip() for i in ingredients],
        "dosage_form": clean_text(record.get("dosage_form")),
        "route": as_list(record.get("route")),
        "marketing_category": clean_text(record.get("marketing_category")),
        "application_number": clean_text(record.get("application_number")),
        "marketing_start_date": parse_yyyymmdd(record.get("marketing_start_date")),
        "marketing_end_date": parse_yyyymmdd(record.get("marketing_end_date")),
        "listing_expiration_date": parse_yyyymmdd(record.get("listing_expiration_date")),
        "product_type": clean_text(record.get("product_type")),
        "finished": record.get("finished"),
        "dea_schedule": clean_text(record.get("dea_schedule")),
        "pharm_class": as_list(record.get("pharm_class")),
        "spl_id": clean_text(record.get("spl_id")),
        "openfda_manufacturer_name": as_list(openfda.get("manufacturer_name")),
        "openfda_rxcui": as_list(openfda.get("rxcui")),
        "openfda_spl_set_id": as_list(openfda.get("spl_set_id")),
        "openfda_is_original_packager": original[0]
        if isinstance(original, list) and original
        else None,
        "openfda_unii": as_list(openfda.get("unii")),
    }
    packages = [
        {
            "package_ndc": clean_text(p.get("package_ndc")),
            "product_ndc": product_ndc,
            "product_id": product["product_id"],
            "description": clean_text(p.get("description")),
            "marketing_start_date": parse_yyyymmdd(p.get("marketing_start_date")),
            "marketing_end_date": parse_yyyymmdd(p.get("marketing_end_date")),
            "sample": p.get("sample"),
        }
        for p in record.get("packaging") or []
    ]
    return product, packages


def ingest_ndc(ctx: IngestContext) -> SourceRecord:
    """Download the NDC directory bulk file; stage and load products and packages."""
    source = "openfda_ndc"
    export_date, partitions = bulk_partitions(ctx, "ndc")
    paths = download_partitions(ctx, source, partitions)
    files = [
        file_record(p, source_url=str(part["file"]))
        for p, part in zip(paths, partitions, strict=True)
    ]
    products: list[dict[str, Any]] = []
    packages: list[dict[str, Any]] = []
    for path in paths:
        for record in read_results(path):
            product, product_packages = ndc_rows(record)
            products.append(product)
            packages.extend(product_packages)
    stages = [
        validate_and_stage(source, "ndc_products", NdcProduct, products),
        validate_and_stage(source, "ndc_packages", NdcPackage, packages),
    ]
    return finish(
        ctx,
        source,
        DATASET,
        files,
        stages,
        source_version=f"openFDA export {export_date}",
        notes=[
            "The NDC directory lists current listings only; delisted NDCs are recovered from "
            "RxNorm NDC history (source rxnorm)."
        ],
        descriptions={
            "ndc_products": "openFDA NDC directory products (current listings)",
            "ndc_packages": "openFDA NDC directory packages",
        },
    )
