"""openFDA drug adverse events (FAERS): daily report counts by aggregation queries only.

No individual reports are downloaded. For each candidate study ingredient (fetch scope) this
module runs ``count=receivedate`` queries, each returning a full daily series in one request:

* ``ingredient_all`` / ``ingredient_quality``: reports with a *suspect* drug whose openFDA
  substance is the ingredient; ``quality`` adds "any Appendix B preferred term".
* per manufacturer M of the ingredient, **unique attribution** (protocol Section 6): the report
  names M and names *no other* manufacturer of the ingredient (``AND NOT``), in variants
  ``all``, ``quality``, ``serious`` (SA7), ``consumer`` (SA7), and quality x serious/consumer;
* per manufacturer, **listed attribution** was planned as input for SA6 and dropped (D-009):
  count queries cannot give the number of firms on each report, so SA6's fractional weights
  cannot be computed, and the series would have added ~100 million daily rows.

openFDA evaluates each clause against the report as a whole (nested drug fields are not
correlated), so "suspect", "substance" and "manufacturer" may come from different drugs on the
same report. This is logged as deviation D-006. Reports do not establish causation.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable
from typing import Any

from pydantic import BaseModel

from switchback.ingest.bq import TableLayout
from switchback.ingest.common import IngestContext, finish, parse_yyyymmdd
from switchback.ingest.http import FetchError
from switchback.ingest.manifest import SourceRecord
from switchback.ingest.sources.rxnorm import _read_staged
from switchback.ingest.validate import validate_and_stage

DATASET = "raw_openfda"
EVENT_URL = "https://api.fda.gov/drug/event.json"
# 2004 is where openFDA FAERS starts; early years support the SA9 sham index dates, which need
# a further 104-week baseline before a placebo date at least 104 weeks before the recall.
DATE_RANGE = "[20040101 TO 20251231]"

# Protocol-v1 Appendix B, verbatim. Existence of each is checked by ``check_preferred_terms``.
QUALITY_PTS: tuple[str, ...] = (
    "Drug ineffective",
    "Drug effect decreased",
    "Therapeutic product effect decreased",
    "Therapeutic response decreased",
    "Drug effect less than expected",
    "Product quality issue",
    "Product substitution issue",
    "Product contamination",
    "Product odour abnormal",
    "Product colour issue",
    "Product physical issue",
    "Drug level decreased",
    "Drug level increased",
)

VARIANT_CLAUSES: dict[str, tuple[str, ...]] = {
    "all": (),
    "quality": ("QUALITY",),
    "serious": ("serious:1",),
    "consumer": ("primarysource.qualification:5",),
    "quality_serious": ("QUALITY", "serious:1"),
    "quality_consumer": ("QUALITY", "primarysource.qualification:5"),
}
UNIQUE_VARIANTS = tuple(VARIANT_CLAUSES)
LISTED_VARIANTS: tuple[str, ...] = ()  # dropped before any outcome data was seen (D-009)
INGREDIENT_VARIANTS = ("all", "quality")


def _quote(value: str) -> str:
    """Quote a value for an openFDA exact-match clause."""
    return '"' + value.replace('"', "") + '"'


def any_of(field: str, values: Iterable[str]) -> str:
    """``field:("a" OR "b")`` for exact-match fields."""
    return f"{field}:(" + " OR ".join(_quote(v) for v in values) + ")"


def build_query(
    substances: list[str],
    variant: str,
    manufacturer: str | None = None,
    others: list[str] | None = None,
) -> str:
    """openFDA ``search`` expression for one series."""
    clauses = [
        any_of("patient.drug.openfda.substance_name.exact", substances),
        "patient.drug.drugcharacterization:1",
        f"receivedate:{DATE_RANGE}",
    ]
    for extra in VARIANT_CLAUSES[variant]:
        clauses.append(
            any_of("patient.reaction.reactionmeddrapt.exact", QUALITY_PTS)
            if extra == "QUALITY"
            else extra
        )
    if manufacturer is not None:
        clauses.append(any_of("patient.drug.openfda.manufacturer_name.exact", [manufacturer]))
    query = " AND ".join(clauses)
    if others:
        query += " AND NOT " + any_of("patient.drug.openfda.manufacturer_name.exact", others)
    return query


class FaersSeries(BaseModel):
    """One count series: what was asked, and how many report-days came back."""

    series_id: int
    ingredient_rxcui: str
    ingredient_name: str
    attribution: str  # ingredient | unique | listed
    variant: str
    manufacturer_name: str | None
    n_other_manufacturers_excluded: int
    search: str
    status: str  # ok | no_matches | query_too_long | error
    n_days: int


class FaersDaily(BaseModel):
    """Reports received on one day for one series (zero days are absent)."""

    series_id: int
    ingredient_rxcui: str  # repeated from faers_series, for clustering
    receive_year: int  # integer partition key (date partitions would expire, D-010)
    receive_date: dt.date
    reports: int


def fetch_series(ctx: IngestContext, search: str) -> tuple[str, list[dict[str, Any]]]:
    """Run one ``count=receivedate`` query.

    openFDA's 404 means "no matching reports". A 414 means the search string is longer than
    the API accepts: this happens for unique-attribution queries on ingredients with hundreds
    of labelers (each other labeler is an ``AND NOT`` clause). That answer is final, so it is
    cached like a 404 and the series is recorded as ``query_too_long`` (not computable).
    """
    params = {"search": search, "count": "receivedate"}
    key = ctx.openfda_key()
    if key:
        params["api_key"] = key
    try:
        response = ctx.http.get(EVENT_URL, params, ok_statuses=frozenset({200, 404, 414}))
    except FetchError as exc:
        ctx.log(f"  error: {exc}")
        return "error", []
    if response.status == 404:
        return "no_matches", []
    if response.status == 414:
        return "query_too_long", []
    return "ok", list(response.json().get("results") or [])


def check_preferred_terms(ctx: IngestContext) -> dict[str, bool]:
    """Existence check for each Appendix B term (exact name; counts are not recorded)."""
    found: dict[str, bool] = {}
    for term in QUALITY_PTS:
        params = {"search": any_of("patient.reaction.reactionmeddrapt.exact", [term]), "limit": "1"}
        key = ctx.openfda_key()
        if key:
            params["api_key"] = key
        response = ctx.http.get(EVENT_URL, params, ok_statuses=frozenset({200, 404}))
        found[term] = response.status == 200
    return found


def latest_receivedate(ctx: IngestContext) -> str | None:
    """Most recent ``receivedate`` present in openFDA (publication-lag check only)."""
    params = {"search": "receivedate:[20250101 TO 20301231]", "count": "receivedate"}
    key = ctx.openfda_key()
    if key:
        params["api_key"] = key
    results = ctx.http.get(EVENT_URL, params, use_cache=False).json().get("results") or []
    return max((r["time"] for r in results), default=None)


def plan_series(scope: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every planned count series, in a fixed order; ``series_id`` is the 1-based position.

    The bulk-file method (``faers_bulk``) calls this too, so a series has the same id and the
    same definition whichever method produced its counts.
    """
    jobs: list[dict[str, Any]] = []
    for ingredient in scope:
        if not ingredient["substance_names"]:
            continue
        plan: list[tuple[str, str, str | None]] = [
            ("ingredient", variant, None) for variant in INGREDIENT_VARIANTS
        ]
        for maker in ingredient["manufacturer_names"]:
            plan += [("unique", variant, maker) for variant in UNIQUE_VARIANTS]
            plan += [("listed", variant, maker) for variant in LISTED_VARIANTS]  # empty
        for attribution, variant, maker in plan:
            others = (
                [m for m in ingredient["manufacturer_names"] if m != maker]
                if attribution == "unique"
                else []
            )
            jobs.append(
                {
                    "series_id": len(jobs) + 1,
                    "ingredient_rxcui": ingredient["ingredient_rxcui"],
                    "ingredient_name": ingredient["ingredient_name"],
                    "attribution": attribution,
                    "variant": variant,
                    "manufacturer_name": maker,
                    "n_other_manufacturers_excluded": len(others),
                    "search": build_query(ingredient["substance_names"], variant, maker, others),
                }
            )
    return jobs


def ingest_faers(ctx: IngestContext) -> SourceRecord:
    """Daily FAERS count series for every scope ingredient and its manufacturers."""
    source = "openfda_faers"
    terms = check_preferred_terms(ctx)
    missing = [t for t, ok in terms.items() if not ok]
    ctx.log(f"  Appendix B terms found: {sum(terms.values())}/{len(terms)}; missing: {missing}")
    scope = _read_staged("rxnorm", "scope_ingredients")
    for ingredient in scope:
        if not ingredient["substance_names"]:
            ctx.log(f"  skip {ingredient['ingredient_name']}: no openFDA substance name")
    jobs = plan_series(scope)
    ctx.log(f"  {len(scope)} ingredients, {len(jobs)} count queries")

    done = 0

    def one(job: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
        nonlocal done
        result = fetch_series(ctx, job["search"])
        done += 1
        if done % 1000 == 0:
            ctx.log(f"  {done}/{len(jobs)} queries")
        return result

    series: list[dict[str, Any]] = []
    daily: list[dict[str, Any]] = []
    for job, (status, results) in zip(jobs, ctx.http.map(one, jobs, workers=4), strict=True):
        series.append({**job, "status": status, "n_days": len(results)})
        daily.extend(
            {
                "series_id": job["series_id"],
                "ingredient_rxcui": job["ingredient_rxcui"],
                "receive_year": int(str(item.get("time"))[:4]),
                "receive_date": parse_yyyymmdd(item.get("time")),
                "reports": item.get("count"),
            }
            for item in results
        )

    latest = latest_receivedate(ctx)
    errors = sum(s["status"] == "error" for s in series)
    too_long = sum(s["status"] == "query_too_long" for s in series)
    stages = [
        validate_and_stage(source, "faers_series", FaersSeries, series),
        validate_and_stage(source, "faers_daily", FaersDaily, daily),
    ]
    return finish(
        ctx,
        source,
        DATASET,
        [],
        stages,
        source_version=f"openFDA drug/event, latest receivedate {latest}",
        notes=[
            f"Appendix B existence check: {terms}",
            f"series with errors: {errors}",
            f"series not computable (query longer than openFDA accepts, HTTP 414): {too_long}",
            "Counts only; no individual reports were downloaded. Reports do not establish "
            "causation.",
        ],
        layouts={
            "faers_daily": TableLayout(
                range_field="receive_year",
                range_start=2004,
                range_end=2027,
                clustering=("ingredient_rxcui", "series_id"),
            )
        },
        descriptions={
            "faers_series": "FAERS count series definitions (one openFDA query each)",
            "faers_daily": "FAERS reports per receive date per series (nonzero days)",
        },
    )
