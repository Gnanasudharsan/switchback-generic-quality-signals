"""R-017.1: historical NDC properties from RxNav, to recover generic (ANDA) status of recalls.

Many recall records cite NDCs that the current openFDA NDC directory no longer lists, so
protocol step 2 cannot tell whether the product was generic. RxNav (already a pipeline source)
keeps FDA SPL properties for inactive NDCs: ``ndcproperties.json?ndcstatus=ALL`` returns the
marketing category (``ANDA``, ``NDA``, ...) and the application number per NDC.

Steps (``switchback ndc-history``):

1. Collect every NDC cited by a Class I/II drug recall initiated in the index period
   (11-digit NDCs, and product-level NDCs as cited; RxNav expands those to their packages).
2. Fetch ``ndcproperties`` for each (polite client, disk cache).
3. **Validate** on NDCs that the current directory also lists: agreement between the
   directory's application type and RxNav's marketing category on "is ANDA". The owner's rule
   (R-017.1): the recovered records are used only if agreement is >= 98%.
4. Write ``results/ndc_history_validation.json``; load ``raw_nlm.ndc_properties``.

No free text is parsed and no new source is added.
"""

from __future__ import annotations

import datetime as dt
from collections import Counter
from typing import Any

from switchback.ingest.common import IngestContext

PROPERTIES_URL = "https://rxnav.nlm.nih.gov/REST/ndcproperties.json"
AGREEMENT_THRESHOLD = 0.98
INDEX_START = dt.date(2014, 1, 1)
INDEX_END = dt.date(2024, 12, 31)
APPLICATION_PROPS = ("ANDA", "NDA", "BLA", "NDA AUTHORIZED GENERIC")


def cited_queries(recalls: list[dict[str, Any]]) -> list[str]:
    """RxNav ids for every NDC an index-period Class I/II drug recall cites.

    An NDC that normalizes to 11 digits is queried as such; a product-level NDC (two segments)
    is queried hyphenated, which RxNav expands to all of the product's packages.
    """
    from switchback.ingest.sources.rxnorm import normalize_ndc11

    queries: set[str] = set()
    for record in recalls:
        started = record.get("recall_initiation_date")
        if not (
            record.get("product_type") == "Drugs"
            and record.get("classification") in {"Class I", "Class II"}
            and started is not None
            and INDEX_START <= started <= INDEX_END
        ):
            continue
        cited = set(record.get("ndcs_in_text") or []) | set(record.get("openfda_package_ndc") or [])
        cited |= set(record.get("openfda_product_ndc") or [])
        for ndc in cited:
            ndc = ndc.strip()
            ndc11 = normalize_ndc11(ndc)
            if ndc11:
                queries.add(ndc11)
            elif len(ndc.split("-")) == 2 and all(p.isdigit() for p in ndc.split("-")):
                queries.add(ndc)
    return sorted(queries)


def _first(props: dict[str, list[str]], name: str) -> str | None:
    values = props.get(name) or []
    return values[0] if values else None


def property_rows(query: str, payload: dict[str, Any]) -> list[dict[str, Any]]:
    """One row per ``ndcProperty`` entry (an NDC can have several, e.g. per SPL version)."""
    entries = (payload.get("ndcPropertyList") or {}).get("ndcProperty") or []
    rows = []
    for entry in entries:
        props: dict[str, list[str]] = {}
        for concept in (entry.get("propertyConceptList") or {}).get("propertyConcept") or []:
            props.setdefault(concept.get("propName") or "", []).append(
                concept.get("propValue") or ""
            )
        applications = sorted({v for name in APPLICATION_PROPS for v in props.get(name, [])})
        rows.append(
            {
                "query": query,
                "ndc11": entry.get("ndcItem") or None,
                "ndc10": entry.get("ndc10") or None,
                "product_ndc": entry.get("ndc9") or None,
                "rxcui": entry.get("rxcui") or None,
                "spl_set_id": entry.get("splSetIdItem") or None,
                "source": entry.get("source") or None,
                "marketing_category": _first(props, "MARKETING_CATEGORY"),
                "application_numbers": applications,
                "labeler": _first(props, "LABELER"),
                "label_type": _first(props, "LABEL_TYPE"),
                "marketing_status": _first(props, "MARKETING_STATUS"),
                "marketing_start": _first(props, "MARKETING_EFFECTIVE_TIME_LOW"),
                "marketing_end": _first(props, "MARKETING_EFFECTIVE_TIME_HIGH"),
            }
        )
    return rows


def history_status(rows: list[dict[str, Any]]) -> str:
    """``anda``, ``not_anda``, ``conflict`` (entries disagree) or ``unknown`` for one NDC."""
    categories = {r["marketing_category"] for r in rows if r["marketing_category"]}
    if not categories:
        return "unknown"
    if categories == {"ANDA"}:
        return "anda"
    if "ANDA" in categories:
        return "conflict"
    return "not_anda"


def validate(rows: list[dict[str, Any]], directory_type: dict[str, str]) -> dict[str, Any]:
    """Agreement on "is ANDA" between RxNav history and the current directory, per 11-digit NDC.

    ``directory_type`` maps 11-digit NDC -> application type (ANDA, NDA, BLA, OTHER) of the
    current directory's primary listing.
    """
    by_ndc: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if row["ndc11"]:
            by_ndc.setdefault(row["ndc11"], []).append(row)
    statuses = {ndc: history_status(r) for ndc, r in by_ndc.items()}
    both = [ndc for ndc in statuses if ndc in directory_type]
    known = [ndc for ndc in both if statuses[ndc] in ("anda", "not_anda")]
    agree = [ndc for ndc in known if (statuses[ndc] == "anda") == (directory_type[ndc] == "ANDA")]

    def cell(ndc: str) -> str:
        current = "anda" if directory_type[ndc] == "ANDA" else "not_anda"
        return f"history_{statuses[ndc]}__directory_{current}"

    confusion = Counter(cell(ndc) for ndc in known)
    disagreements = sorted(set(known) - set(agree))
    agreement = len(agree) / len(known) if known else None
    return {
        "ndcs_with_history": len(statuses),
        "history_status_counts": dict(Counter(statuses.values())),
        "ndcs_in_both": len(both),
        "ndcs_in_both_with_known_history": len(known),
        "agreeing": len(agree),
        "agreement": agreement,
        "threshold": AGREEMENT_THRESHOLD,
        "passes": agreement is not None and agreement >= AGREEMENT_THRESHOLD,
        "confusion": dict(sorted(confusion.items())),
        "disagreement_examples": disagreements[:20],
    }


def run(ctx: IngestContext) -> dict[str, Any]:
    """Fetch, validate, write results, load ``raw_nlm.ndc_properties``."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    from switchback.ingest import bq
    from switchback.ingest.paths import STAGED_DIR
    from switchback.ingest.sources.rxnorm import RXNAV_WORKERS, _read_staged, normalize_ndc11
    from switchback.provenance import REPO_ROOT, current_provenance, write_results

    queries = cited_queries(_read_staged("openfda_enforcement", "enforcement"))
    ctx.log(f"  fetching RxNav NDC properties for {len(queries)} cited NDCs")

    def one(query: str) -> list[dict[str, Any]]:
        reply = ctx.http.get(PROPERTIES_URL, {"id": query, "ndcstatus": "ALL"})
        return property_rows(query, reply.json())

    rows = [row for batch in ctx.http.map(one, queries, workers=RXNAV_WORKERS) for row in batch]

    products = {
        p["product_ndc"]: p
        for p in _read_staged("openfda_ndc", "ndc_products")
        if p.get("finished") is not False
    }
    directory_type: dict[str, str] = {}
    for package in _read_staged("openfda_ndc", "ndc_packages"):
        ndc11 = normalize_ndc11(package["package_ndc"] or "")
        product = products.get(package["product_ndc"])
        if ndc11 and product:
            number = product.get("application_number") or ""
            prefix = next((p for p in ("ANDA", "NDA", "BLA") if number.startswith(p)), "OTHER")
            directory_type[ndc11] = prefix
    summary = {
        "method": "R-017.1: RxNav ndcproperties (ndcstatus=ALL) vs current NDC directory",
        "queries": len(queries),
        "queries_with_properties": len({r["query"] for r in rows}),
        "property_rows": len(rows),
        "validation": validate(rows, directory_type),
    }
    write_results(REPO_ROOT / "results" / "ndc_history_validation.json", summary,
                  current_provenance())  # fmt: skip
    out = STAGED_DIR / "rxnorm" / "ndc_properties.parquet"
    pq.write_table(pa.Table.from_pylist(rows), out)
    if ctx.load:
        description = "RxNav NDC properties (incl. inactive NDCs) for recall NDCs"
        loaded = bq.load_parquet(ctx.bigquery(), out, "raw_nlm", "ndc_properties", description)
        ctx.log(f"  loaded {loaded['table_id']}: {loaded['rows']} rows")
    return summary
