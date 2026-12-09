"""NLM RxNorm via the RxNav REST API: NDC status/history, concept details, ingredient NDC lists.

RxNav is free to use without a license for RxNorm content; NLM asks clients to stay under 20
requests per second (we use 10). Terms: https://lhncbc.nlm.nih.gov/RxNav/TermsofService.html.

Three tables, each restricted to what Switchback needs:

* ``ndc_status``: every NDC cited by an in-scope recall, mapped to its RxCUI with history, so
  delisted products still resolve (``/ndcstatus``).
* ``concepts``: every RxCUI reached that way, with ingredients, dose form and dose-form group,
  including obsolete or remapped concepts (``/rxcui/{id}/historystatus``).
* ``ingredient_ndcs``: for each study ingredient, every NDC RxNorm has ever linked to its
  clinical or branded drugs (``/rxcui/{id}/related`` then ``/allhistoricalndcs``). This is the
  NDC list used to filter Medicaid SDUD before loading.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from pydantic import BaseModel

from switchback.ingest.common import IngestContext
from switchback.ingest.http import FetchError

BASE = "https://rxnav.nlm.nih.gov/REST"
DATASET = "raw_nlm"
# RxNav replies take ~3 s; 12 workers overlap that latency while the client still caps
# requests to rxnav.nlm.nih.gov at 10 per second (NLM allows 20).
RXNAV_WORKERS = 12


def normalize_ndc11(ndc: str) -> str | None:
    """Convert a hyphenated 10-digit package NDC (4-4-2, 5-3-2, 5-4-1) to 11 digits (5-4-2).

    Returns ``None`` for product-level NDCs (two segments) and anything malformed; those are
    resolved through the NDC directory's package list instead.
    """
    parts = ndc.strip().split("-")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        if re.fullmatch(r"\d{11}", ndc.strip()):
            return ndc.strip()
        return None
    labeler, product, package = parts
    if (len(labeler), len(product), len(package)) not in {
        (4, 4, 2),
        (5, 3, 2),
        (5, 4, 1),
        (5, 4, 2),
    }:
        return None
    return labeler.zfill(5) + product.zfill(4) + package.zfill(2)


class NdcStatus(BaseModel):
    """RxNav ``ndcstatus`` for one NDC."""

    ndc11: str
    status: str | None
    rxcui: str | None
    concept_name: str | None
    concept_status: str | None
    history_active_rxcuis: list[str]
    history_original_rxcuis: list[str]
    history_start_yyyymm: list[str]
    history_end_yyyymm: list[str]


class Concept(BaseModel):
    """RxNav ``historystatus`` for one RxCUI (active, obsolete or remapped)."""

    rxcui: str
    name: str | None
    tty: str | None
    status: str | None
    is_multiple_ingredient: bool | None
    is_branded: bool | None
    ingredient_rxcuis: list[str]
    ingredient_names: list[str]
    active_ingredient_rxcuis: list[str]
    active_ingredient_names: list[str]
    dose_form_names: list[str]
    dose_form_group_names: list[str]
    remapped_to_rxcuis: list[str]


class IngredientNdc(BaseModel):
    """One NDC RxNorm has linked (at any time) to a drug containing a study ingredient."""

    ingredient_rxcui: str
    product_rxcui: str
    product_tty: str
    product_name: str | None
    ndc11: str
    start_yyyymm: str | None
    end_yyyymm: str | None


def _get(ctx: IngestContext, path: str, params: dict[str, str] | None = None) -> Any:
    return ctx.http.get(f"{BASE}/{path}", params).json()


def fetch_ndc_status(ctx: IngestContext, ndc11s: Iterable[str]) -> list[dict[str, Any]]:
    """``ndcstatus`` rows for each 11-digit NDC (unknown NDCs are kept with null RxCUI)."""

    def one(ndc11: str) -> dict[str, Any]:
        status = _get(ctx, "ndcstatus.json", {"ndc": ndc11}).get("ndcStatus") or {}
        history = status.get("ndcHistory") or []
        return {
            "ndc11": ndc11,
            "status": status.get("status") or None,
            "rxcui": status.get("rxcui") or None,
            "concept_name": status.get("conceptName") or None,
            "concept_status": status.get("conceptStatus") or None,
            "history_active_rxcuis": [h.get("activeRxcui") or "" for h in history],
            "history_original_rxcuis": [h.get("originalRxcui") or "" for h in history],
            "history_start_yyyymm": [h.get("startDate") or "" for h in history],
            "history_end_yyyymm": [h.get("endDate") or "" for h in history],
        }

    rows: list[dict[str, Any]] = ctx.http.map(one, sorted(set(ndc11s)), workers=RXNAV_WORKERS)
    return rows


def _yes(value: Any) -> bool | None:
    if value in ("YES", "NO"):
        return bool(value == "YES")
    return None


def concept_row(rxcui: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Flatten one ``historystatus`` payload."""
    history = payload.get("rxcuiStatusHistory") or {}
    meta = history.get("metaData") or {}
    attributes = history.get("attributes") or {}
    features = history.get("definitionalFeatures") or {}
    derived = history.get("derivedConcepts") or {}
    strengths = features.get("ingredientAndStrength") or []
    remapped = derived.get("remappedConcept") or []
    ingredients = derived.get("ingredientConcept") or []
    return {
        "rxcui": rxcui,
        "name": attributes.get("name") or None,
        "tty": attributes.get("tty") or None,
        "status": meta.get("status") or None,
        "is_multiple_ingredient": _yes(attributes.get("isMultipleIngredient")),
        "is_branded": _yes(attributes.get("isBranded")),
        "ingredient_rxcuis": [i.get("ingredientRxcui", "") for i in ingredients]
        or [s.get("baseRxcui", "") for s in strengths],
        "ingredient_names": [i.get("ingredientName", "") for i in ingredients]
        or [s.get("baseName", "") for s in strengths],
        "active_ingredient_rxcuis": [s.get("activeIngredientRxcui", "") for s in strengths],
        "active_ingredient_names": [s.get("activeIngredientName", "") for s in strengths],
        "dose_form_names": [
            d.get("doseFormName", "") for d in features.get("doseFormConcept") or []
        ],
        "dose_form_group_names": [
            g.get("doseFormGroupName", "") for g in features.get("doseFormGroupConcept") or []
        ],
        "remapped_to_rxcuis": [r.get("remappedRxCui", "") for r in remapped],
    }


def fetch_concepts(ctx: IngestContext, rxcuis: Iterable[str]) -> list[dict[str, Any]]:
    """Concept details for each RxCUI, following remaps so obsolete codes resolve."""

    def one(rxcui: str) -> dict[str, Any] | None:
        try:
            return concept_row(rxcui, _get(ctx, f"rxcui/{rxcui}/historystatus.json"))
        except FetchError as exc:
            ctx.log(f"  historystatus {rxcui}: {exc}")
            return None

    rows: dict[str, dict[str, Any]] = {}
    pending = sorted({r for r in rxcuis if r})
    while pending:
        for row in ctx.http.map(one, pending, workers=RXNAV_WORKERS):
            if row is not None:
                rows[row["rxcui"]] = row
        pending = sorted(
            {r for row in rows.values() for r in row["remapped_to_rxcuis"] if r and r not in rows}
        )
    return [rows[k] for k in sorted(rows)]


def fetch_ingredient_ndcs(
    ctx: IngestContext,
    ingredient_rxcuis: Iterable[str],
    keep_product: Any = None,
) -> list[dict[str, Any]]:
    """Every NDC ever linked to the SCD/SBD concepts of each ingredient (current concepts).

    ``keep_product(name)`` filters concepts by name before their NDC history is fetched.
    """

    def related(ingredient: str) -> list[tuple[str, dict[str, Any], str]]:
        payload = _get(ctx, f"rxcui/{ingredient}/related.json", {"tty": "SCD SBD"})
        groups = (payload.get("relatedGroup") or {}).get("conceptGroup") or []
        return [
            (ingredient, concept, str(group.get("tty") or ""))
            for group in groups
            for concept in group.get("conceptProperties") or []
            if concept.get("rxcui")
        ]

    def history(item: tuple[str, dict[str, Any], str]) -> list[dict[str, Any]]:
        ingredient, concept, group_tty = item
        product = str(concept["rxcui"])
        payload = _get(ctx, f"rxcui/{product}/allhistoricalndcs.json", {"history": "1"})
        out = []
        times = (payload.get("historicalNdcConcept") or {}).get("historicalNdcTime") or []
        for time_group in times:
            for ndc in time_group.get("ndcTime") or []:
                for ndc11 in ndc.get("ndc") or []:
                    out.append(
                        {
                            "ingredient_rxcui": ingredient,
                            "product_rxcui": product,
                            "product_tty": concept.get("tty") or group_tty,
                            "product_name": concept.get("name"),
                            "ndc11": ndc11,
                            "start_yyyymm": ndc.get("startDate"),
                            "end_yyyymm": ndc.get("endDate"),
                        }
                    )
        return out

    products = [
        p
        for batch in ctx.http.map(related, sorted(set(ingredient_rxcuis)), workers=RXNAV_WORKERS)
        for p in batch
        if keep_product is None or keep_product(str(p[1].get("name") or ""))
    ]
    return [
        row for batch in ctx.http.map(history, products, workers=RXNAV_WORKERS) for row in batch
    ]


class ScopeIngredient(BaseModel):
    """One candidate study ingredient and the names other sources use for it."""

    ingredient_rxcui: str
    ingredient_name: str
    substance_names: list[str]  # uppercase salt names as openFDA writes them
    manufacturer_names: list[str]  # openFDA manufacturer names on its tablet/capsule products
    n_recall_records: int
    n_products: int
    n_ndcs: int


class ScopeDecision(BaseModel):
    """Why each in-period recall record is or is not in the fetch scope."""

    recall_number: str
    decision: str
    rxcuis: list[str]
    ingredient_rxcuis: list[str]


def _read_staged(source: str, table: str) -> list[dict[str, Any]]:
    import pyarrow.parquet as pq

    from switchback.ingest.paths import STAGED_DIR

    path = STAGED_DIR / source / f"{table}.parquet"
    if not path.is_file():
        raise FileNotFoundError(f"{path} missing: run `switchback ingest --source {source}` first")
    rows: list[dict[str, Any]] = pq.read_table(path).to_pylist()
    return rows


def ingest_rxnorm(ctx: IngestContext) -> Any:
    """Resolve recall NDCs, derive the fetch scope, and list every NDC of each scope ingredient."""
    from switchback.ingest.common import finish
    from switchback.ingest.scope import ORAL_SOLID, record_in_period, scope_ingredients
    from switchback.ingest.validate import validate_and_stage

    source = "rxnorm"
    recalls = _read_staged("openfda_enforcement", "enforcement")
    products = _read_staged("openfda_ndc", "ndc_products")
    packages = _read_staged("openfda_ndc", "ndc_packages")

    product_to_ndc11s: dict[str, set[str]] = {}
    for package in packages:
        ndc11 = normalize_ndc11(package["package_ndc"] or "")
        if ndc11:
            product_to_ndc11s.setdefault(package["product_ndc"], set()).add(ndc11)

    in_period = [r for r in recalls if record_in_period(r)]
    wanted: set[str] = set()
    for record in in_period:
        cited = set(record["ndcs_in_text"]) | set(record["openfda_package_ndc"])
        cited |= set(record["openfda_product_ndc"])
        for ndc in cited:
            ndc11 = normalize_ndc11(ndc)
            wanted |= {ndc11} if ndc11 else product_to_ndc11s.get(ndc, set())
    ctx.log(f"  {len(in_period)} in-period recall records cite {len(wanted)} distinct NDCs")
    status_rows = fetch_ndc_status(ctx, wanted)

    ndc_to_rxcuis: dict[str, set[str]] = {}
    for row in status_rows:
        found = {row["rxcui"], *row["history_active_rxcuis"], *row["history_original_rxcuis"]}
        ndc_to_rxcuis[row["ndc11"]] = {r for r in found if r}
    all_rxcuis = set().union(*ndc_to_rxcuis.values()) if ndc_to_rxcuis else set()
    all_rxcuis |= {r for record in in_period for r in record["openfda_rxcui"]}
    ctx.log(f"  fetching details for {len(all_rxcuis)} RxCUIs")
    concept_rows = fetch_concepts(ctx, all_rxcuis)
    concepts = {c["rxcui"]: c for c in concept_rows}
    # A remapped (obsolete) concept inherits the details of the concept it was remapped to.
    for concept in concept_rows:
        if not concept["ingredient_rxcuis"]:
            for target in concept["remapped_to_rxcuis"]:
                if target in concepts and concepts[target]["ingredient_rxcuis"]:
                    merged = dict(concepts[target])
                    merged["rxcui"] = concept["rxcui"]
                    concepts[concept["rxcui"]] = merged
                    break

    ingredients, decisions = scope_ingredients(
        in_period, ndc_to_rxcuis, product_to_ndc11s, concepts
    )
    ctx.log(f"  fetch scope: {len(ingredients)} candidate ingredients")

    def single_oral_solid(name: str) -> bool:
        return bool(ORAL_SOLID.search(name)) and " / " not in name

    ndc_rows = fetch_ingredient_ndcs(ctx, ingredients, single_oral_solid)

    # Names openFDA uses for each ingredient: salts and manufacturers on its products.
    product_rxcuis: dict[str, set[str]] = {}
    for row in ndc_rows:
        product_rxcuis.setdefault(row["ingredient_rxcui"], set()).add(row["product_rxcui"])
    scope_rows = []
    for ingredient, name in ingredients.items():
        mine = product_rxcuis.get(ingredient, set())
        matched = [
            p
            for p in products
            if len(p["active_ingredient_names"]) == 1 and mine.intersection(p["openfda_rxcui"])
        ]
        substances = {p["active_ingredient_names"][0].upper() for p in matched}
        substances |= {
            c["active_ingredient_names"][0].upper()
            for c in concepts.values()
            if c["ingredient_rxcuis"] == [ingredient] and c["active_ingredient_names"]
        }
        manufacturers = {m for p in matched for m in p["openfda_manufacturer_name"]}
        scope_rows.append(
            {
                "ingredient_rxcui": ingredient,
                "ingredient_name": name,
                "substance_names": sorted(s for s in substances if s),
                "manufacturer_names": sorted(manufacturers),
                "n_recall_records": sum(ingredient in d["ingredient_rxcuis"] for d in decisions),
                "n_products": len(mine),
                "n_ndcs": len(
                    {r["ndc11"] for r in ndc_rows if r["ingredient_rxcui"] == ingredient}
                ),
            }
        )
    stages = [
        validate_and_stage(source, "ndc_status", NdcStatus, status_rows),
        validate_and_stage(source, "concepts", Concept, list(concepts.values())),
        validate_and_stage(source, "scope_decisions", ScopeDecision, decisions),
        validate_and_stage(source, "scope_ingredients", ScopeIngredient, scope_rows),
        validate_and_stage(source, "ingredient_ndcs", IngredientNdc, ndc_rows),
    ]
    from collections import Counter

    counts = Counter(d["decision"] for d in decisions)
    return finish(
        ctx,
        source,
        DATASET,
        [],
        stages,
        source_version="RxNav REST (live), see retrieved_at_utc",
        notes=[f"scope decisions: {dict(sorted(counts.items()))}"],
        descriptions={
            "ndc_status": "RxNav ndcstatus for NDCs cited by in-period recalls",
            "concepts": "RxNav historystatus for RxCUIs reached from recall NDCs",
            "scope_decisions": "Fetch-scope decision per in-period recall record",
            "scope_ingredients": "Candidate study ingredients (fetch scope for FAERS/SDUD)",
            "ingredient_ndcs": "All NDCs RxNorm links to single-ingredient tablet/capsule "
            "drugs of each scope ingredient",
        },
    )
