"""D-015: firm-level unique-attribution FAERS daily series (primary for S1-S3).

Protocol Section 6 counts a report for (firm *F*, ingredient *I*) when the manufacturer names on
it resolve to exactly one firm. Phase 2 approximated this with one series per exact NDC-directory
name; R-016.2 showed that variant spellings break that approximation (D-015). Here, for every
(ingredient, maker firm) pair planned by ``variants.plan`` and every variant, one
``count=receivedate`` query asks for reports that

* have a suspect drug with the ingredient's substance, in the study period (same clauses as
  Phase 2, D-006 semantics), plus the variant's clauses, and
* name any spelling of *F* (its current names plus observed spellings resolved to *F*), and
* name no spelling of any other maker firm of *I*.

A pair whose firm-level query is the same as its per-name query (``variants.changes`` is
false: one current name and no variant spellings anywhere) is not queried again; it points at
the Phase 2 series (``method = same_as_name_series``), whose daily rows the models reuse.

A query whose URL is longer than openFDA accepts (D-011) is recorded as ``query_too_long``
without sending it; under D-015 such series are not assessable for S1-S3 in the primary
analysis. Only aggregate counts are requested. Reports do not establish causation.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from pydantic import BaseModel

from switchback.identity.variants import MAKER_FIELD, changes, plan
from switchback.ingest.bq import TableLayout
from switchback.ingest.common import IngestContext, finish, parse_yyyymmdd
from switchback.ingest.manifest import SourceRecord
from switchback.ingest.sources.faers import (
    DATASET,
    UNIQUE_VARIANTS,
    any_of,
    build_query,
    fetch_series,
)
from switchback.ingest.validate import validate_and_stage

SOURCE = "openfda_faers_firm"
# The FAERS release the Phase 2 series came from (D-012). Mixing releases would make the
# firm-level series and the per-name series (SA12) count different report sets.
PHASE2_LAST_UPDATED = "2026-10-28"


def api_last_updated(ctx: IngestContext) -> str:
    """openFDA's ``meta.last_updated`` for drug/event, fetched fresh (not from the cache)."""
    from switchback.ingest.sources.faers import EVENT_URL

    params: dict[str, Any] = {"limit": 1}
    key = ctx.openfda_key()
    if key:
        params["api_key"] = key
    reply = ctx.http.get(EVENT_URL, params, use_cache=False)
    return str(reply.json()["meta"]["last_updated"])


class FaersFirmSeries(BaseModel):
    """One firm-level series: what was asked and where its daily counts come from."""

    firm_series_id: int
    ingredient_rxcui: str
    ingredient_name: str
    firm_id: str
    variant: str
    method: str  # api | same_as_name_series
    name_series_id: int | None  # the Phase 2 series reused when method = same_as_name_series
    n_firm_names: int
    n_variant_names: int
    n_other_names_excluded: int
    search: str | None
    status: str  # ok | no_matches | query_too_long | error | same_as_name_series
    n_days: int


class FaersFirmDaily(BaseModel):
    """Reports received on one day for one queried firm-level series (zero days are absent)."""

    firm_series_id: int
    ingredient_rxcui: str
    receive_year: int
    receive_date: dt.date
    reports: int


def firm_query(job: dict[str, Any], variant: str) -> str:
    """openFDA search for one (ingredient, firm, variant) firm-level series."""
    query = build_query(job["substances"], variant)
    query += " AND " + any_of(MAKER_FIELD, job["exact_names"] + job["variant_names"])
    others = job["other_exact_names"] + job["other_variant_names"]
    if others:
        query += " AND NOT " + any_of(MAKER_FIELD, others)
    return query


def plan_firm_series(
    jobs: list[dict[str, Any]], name_series: dict[tuple[str, str, str], int]
) -> list[dict[str, Any]]:
    """Every firm-level series in a fixed order; ``firm_series_id`` is the 1-based position.

    ``name_series`` maps (ingredient_rxcui, manufacturer_name, variant) to the Phase 2 unique
    series id, used for pairs whose firm-level query equals the per-name query.
    """
    planned: list[dict[str, Any]] = []
    for job in jobs:
        reuse = not changes(job)
        for variant in UNIQUE_VARIANTS:
            row = {
                "firm_series_id": len(planned) + 1,
                "ingredient_rxcui": job["ingredient_rxcui"],
                "ingredient_name": job["ingredient_name"],
                "firm_id": job["firm_id"],
                "variant": variant,
                "n_firm_names": len(job["exact_names"]) + len(job["variant_names"]),
                "n_variant_names": len(job["variant_names"]),
                "n_other_names_excluded": len(job["other_exact_names"])
                + len(job["other_variant_names"]),
            }
            if reuse:
                key = (job["ingredient_rxcui"], job["exact_names"][0], variant)
                row.update(method="same_as_name_series", name_series_id=name_series[key],
                           search=None)  # fmt: skip
            else:
                row.update(method="api", name_series_id=None, search=firm_query(job, variant))
            planned.append(row)
    return planned


def agreement_with_measurement(
    series: list[dict[str, Any]],
    daily: list[dict[str, Any]],
    measured: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compare each queried ``all`` series total with the R-016.2 firm-level total.

    Both ask the same question (R-016.2 read ``meta.results.total``, here the daily counts are
    summed), so they should agree exactly; a difference would mean the query was built wrongly.
    """
    totals: dict[int, int] = {}
    for row in daily:
        totals[row["firm_series_id"]] = totals.get(row["firm_series_id"], 0) + row["reports"]
    expected = {
        (m["ingredient_rxcui"], m["firm_id"]): m["firm_level"]
        for m in measured
        if m["firm_level_status"] == "ok" and m["firm_level"] is not None
    }
    compared = mismatched = 0
    examples: list[dict[str, Any]] = []
    for row in series:
        key = (row["ingredient_rxcui"], row["firm_id"])
        if row["variant"] != "all" or row["status"] not in ("ok", "no_matches"):
            continue
        if key not in expected:
            continue
        compared += 1
        got = totals.get(row["firm_series_id"], 0)
        if got != expected[key]:
            mismatched += 1
            if len(examples) < 20:
                examples.append({"ingredient_rxcui": key[0], "firm_id": key[1],
                                 "daily_sum": got, "measured_total": expected[key]})  # fmt: skip
    return {"compared": compared, "mismatched": mismatched, "examples": examples}


def write_summary(series: list[dict[str, Any]], daily: list[dict[str, Any]], release: str) -> None:
    """``results/faers_firm_series.json``: status counts, too-long scope, R-016.2 agreement."""
    import pyarrow.parquet as pq

    from switchback.identity.pipeline import OUT_DIR
    from switchback.provenance import REPO_ROOT, current_provenance, write_results

    by_variant: dict[str, dict[str, int]] = {}
    for row in series:
        counts = by_variant.setdefault(row["variant"], {})
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    too_long = [r for r in series if r["status"] == "query_too_long"]
    measured = pq.read_table(OUT_DIR / "faers_variant_impact.parquet").to_pylist()
    summary = {
        "method": "D-015 (switchback/identity/faers_firm_series.py)",
        "openfda_last_updated": release,
        "series": len(series),
        "series_by_variant_and_status": by_variant,
        "daily_rows": len(daily),
        "too_long_pairs_by_variant": {
            v: len({(r["ingredient_rxcui"], r["firm_id"]) for r in too_long if r["variant"] == v})
            for v in sorted({r["variant"] for r in series})
        },
        "too_long_ingredients": sorted({r["ingredient_name"] for r in too_long}),
        "agreement_with_r016_measurement": agreement_with_measurement(series, daily, measured),
    }
    write_results(REPO_ROOT / "results" / "faers_firm_series.json", summary, current_provenance())


def run(ctx: IngestContext) -> SourceRecord:
    """Query every firm-level series that differs from its per-name series; stage and load."""
    import pyarrow.parquet as pq

    from switchback.identity.pipeline import OUT_DIR
    from switchback.ingest.paths import STAGED_DIR
    from switchback.ingest.sources.faers_bulk import API_MAX_URL_BYTES, url_bytes
    from switchback.ingest.sources.rxnorm import _read_staged

    release = api_last_updated(ctx)
    if release != PHASE2_LAST_UPDATED:
        raise RuntimeError(
            f"openFDA release changed ({release}, Phase 2 used {PHASE2_LAST_UPDATED}); "
            "firm-level and per-name series would count different report sets"
        )
    mentions = pq.read_table(OUT_DIR / "firm_mentions.parquet").to_pylist()
    firm_of_name = {
        m["raw_name"]: m["firm_id"] for m in mentions if m["source"] == "faers_manufacturer"
    }
    observed = pq.read_table(OUT_DIR / "faers_observed_names.parquet").to_pylist()
    scope = _read_staged("rxnorm", "scope_ingredients")
    phase2 = pq.read_table(
        STAGED_DIR / "openfda_faers" / "faers_series.parquet",
        columns=["series_id", "ingredient_rxcui", "attribution", "variant", "manufacturer_name"],
    ).to_pylist()
    name_series = {
        (s["ingredient_rxcui"], s["manufacturer_name"], s["variant"]): s["series_id"]
        for s in phase2
        if s["attribution"] == "unique"
    }
    planned = plan_firm_series(plan(scope, observed, firm_of_name), name_series)
    key_length = len(ctx.openfda_key() or "")
    to_query = [p for p in planned if p["method"] == "api"]
    ctx.log(f"  {len(planned)} firm-level series; {len(to_query)} need a query")

    done = 0

    def one(row: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
        nonlocal done
        done += 1
        if done % 1000 == 0:
            ctx.log(f"  firm series: {done}/{len(to_query)} queries")
        if url_bytes(row["search"], key_length) > API_MAX_URL_BYTES:
            return "query_too_long", []
        return fetch_series(ctx, row["search"])

    answers = dict(
        zip(
            (p["firm_series_id"] for p in to_query),
            ctx.http.map(one, to_query, workers=4),
            strict=True,
        )
    )
    series: list[dict[str, Any]] = []
    daily: list[dict[str, Any]] = []
    for row in planned:
        if row["method"] != "api":
            series.append({**row, "status": "same_as_name_series", "n_days": 0})
            continue
        status, results = answers[row["firm_series_id"]]
        series.append({**row, "status": status, "n_days": len(results)})
        daily.extend(
            {
                "firm_series_id": row["firm_series_id"],
                "ingredient_rxcui": row["ingredient_rxcui"],
                "receive_year": int(str(item.get("time"))[:4]),
                "receive_date": parse_yyyymmdd(item.get("time")),
                "reports": item.get("count"),
            }
            for item in results
        )
    counts = {s: sum(r["status"] == s for r in series) for s in {r["status"] for r in series}}
    ctx.log(f"  firm series by status: {counts}")
    if counts.get("error"):
        raise RuntimeError(f"{counts['error']} firm-level queries failed; rerun (answers cached)")
    write_summary(series, daily, release)
    stages = [
        validate_and_stage(SOURCE, "faers_firm_series", FaersFirmSeries, series),
        validate_and_stage(SOURCE, "faers_firm_daily", FaersFirmDaily, daily),
    ]
    return finish(
        ctx,
        SOURCE,
        DATASET,
        [],
        stages,
        source_version=f"openFDA drug/event, last_updated {release} (same as Phase 2)",
        notes=[
            f"series by status: {counts}",
            "D-015 firm-level unique attribution; per-name series kept as SA12.",
            "Counts only; no individual reports were downloaded. Reports do not establish "
            "causation.",
        ],
        layouts={
            "faers_firm_daily": TableLayout(
                range_field="receive_year",
                range_start=2004,
                range_end=2027,
                clustering=("ingredient_rxcui", "firm_series_id"),
            )
        },
        descriptions={
            "faers_firm_series": "FAERS firm-level unique-attribution series (D-015)",
            "faers_firm_daily": "FAERS reports per receive date per firm-level series (D-015)",
        },
    )
