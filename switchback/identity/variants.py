"""R-016.2: how much manufacturer-name variant spellings change FAERS unique attribution.

For each scope ingredient *I* and each firm *F* that makes it (a firm owning at least one of
I's current NDC manufacturer names), compare two unique-attribution counts over the whole
study period (2004-2025, suspect drug, ``variant = all``):

* **current**: the Phase 2 series, one per exact name ``n`` of *F*: reports naming ``n`` and
  none of I's other current manufacturer names (summed over F's exact names);
* **firm-level**: reports naming any spelling of *F* (its exact names plus the variant
  spellings openFDA reports for I that resolve to *F*) and no spelling of any other maker firm
  of *I*.

Two parts of the difference are also counted:

* **variant_only**: reports naming *F* only through variant spellings (missed today);
* **not_excluded**: reports in the current count that also name another maker firm under a
  variant spelling (counted for *F* today, but not unique at firm level).

Only aggregate counts are requested (``limit=1``, read ``meta.results.total``). A query longer
than the API accepts is recorded as ``query_too_long``. Nothing here changes any series; the
owner decides with these numbers (R-016.2).
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from switchback.identity.faers_names import ingredient_search
from switchback.ingest.common import IngestContext
from switchback.ingest.sources.faers import EVENT_URL, any_of

MAKER_FIELD = "patient.drug.openfda.manufacturer_name.exact"


def total(ctx: IngestContext, search: str) -> tuple[str, int | None]:
    """(status, total reports) for one search; ``query_too_long`` and errors give None."""
    params: dict[str, Any] = {"search": search, "limit": 1}
    key = ctx.openfda_key()
    if key:
        params["api_key"] = key
    reply = ctx.http.get(EVENT_URL, params, ok_statuses=frozenset({200, 404, 414}))
    if reply.status == 404:
        return "ok", 0
    if reply.status == 414:
        return "query_too_long", None
    return "ok", int(reply.json()["meta"]["results"]["total"])


def plan(
    scope: list[dict[str, Any]],
    observed: list[dict[str, Any]],
    firm_of_name: dict[str, str],
) -> list[dict[str, Any]]:
    """Per (ingredient, maker firm): exact names, variant names and other firms' spellings.

    Spellings are pooled over every ingredient's observed names, not only the ingredient's
    own: the per-ingredient name lists stop at 1,000 names (co-medication makers fill them), so
    a rare spelling of a maker may appear only under another ingredient. Adding a spelling that
    never co-occurs with the ingredient changes no count.
    """
    pooled = {row["manufacturer_name"] for row in observed}
    jobs = []
    for ing in scope:
        rxcui = ing["ingredient_rxcui"]
        exact = sorted(ing["manufacturer_names"])
        if not exact or not ing["substance_names"]:
            continue
        maker_firms = {firm_of_name[n] for n in exact if n in firm_of_name}
        spellings: dict[str, set[str]] = defaultdict(set)
        for name in set(exact) | pooled:
            firm = firm_of_name.get(name)
            if firm in maker_firms:
                spellings[firm].add(name)
        for firm in sorted(maker_firms):
            exact_f = sorted(n for n in exact if firm_of_name.get(n) == firm)
            variants_f = sorted(spellings[firm] - set(exact))
            others_exact = sorted(n for n in exact if firm_of_name.get(n) != firm)
            others_variant = sorted(
                {n for f, names in spellings.items() if f != firm for n in names} - set(exact)
            )
            jobs.append(
                {
                    "ingredient_rxcui": rxcui,
                    "ingredient_name": ing["ingredient_name"],
                    "substances": sorted(ing["substance_names"]),
                    "firm_id": firm,
                    "exact_names": exact_f,
                    "variant_names": variants_f,
                    "other_exact_names": others_exact,
                    "other_variant_names": others_variant,
                }
            )
    return jobs


def changes(job: dict[str, Any]) -> bool:
    """Whether firm-level counting can differ from the current per-name series."""
    return bool(job["variant_names"] or job["other_variant_names"] or len(job["exact_names"]) > 1)


def measure(ctx: IngestContext, job: dict[str, Any]) -> dict[str, Any]:
    """Firm-level, variant-only and not-excluded counts for one (ingredient, firm)."""
    base = ingredient_search(job["substances"])
    names_f = job["exact_names"] + job["variant_names"]
    others = job["other_exact_names"] + job["other_variant_names"]
    firm_level = f"{base} AND {any_of(MAKER_FIELD, names_f)}"
    if others:
        firm_level += f" AND NOT {any_of(MAKER_FIELD, others)}"
    out: dict[str, Any] = {}
    out["firm_level_status"], out["firm_level"] = total(ctx, firm_level)
    if job["variant_names"]:
        q = f"{base} AND {any_of(MAKER_FIELD, job['variant_names'])}"
        q += f" AND NOT {any_of(MAKER_FIELD, job['exact_names'] + others)}"
        out["variant_only_status"], out["variant_only"] = total(ctx, q)
    else:
        out["variant_only_status"], out["variant_only"] = "ok", 0
    if job["other_variant_names"]:
        q = f"{base} AND {any_of(MAKER_FIELD, job['exact_names'])}"
        if job["other_exact_names"]:
            q += f" AND NOT {any_of(MAKER_FIELD, job['other_exact_names'])}"
        q += f" AND {any_of(MAKER_FIELD, job['other_variant_names'])}"
        out["not_excluded_status"], out["not_excluded"] = total(ctx, q)
    else:
        out["not_excluded_status"], out["not_excluded"] = "ok", 0
    return out


def current_totals() -> dict[tuple[str, str], int]:
    """Current unique ``all`` series totals per (ingredient, exact name), API or bulk (D-012)."""
    import pyarrow.parquet as pq

    from switchback.ingest.paths import STAGED_DIR

    series = pq.read_table(
        STAGED_DIR / "openfda_faers" / "faers_series.parquet",
        columns=["series_id", "ingredient_rxcui", "attribution", "variant", "manufacturer_name",
                 "status"],
    ).to_pylist()  # fmt: skip
    wanted = {
        s["series_id"]: (s["ingredient_rxcui"], s["manufacturer_name"], s["status"])
        for s in series
        if s["attribution"] == "unique" and s["variant"] == "all"
    }
    totals: dict[tuple[str, str], int] = defaultdict(int)
    api = pq.read_table(
        STAGED_DIR / "openfda_faers" / "faers_daily.parquet", columns=["series_id", "reports"]
    )
    for sid, reports in zip(
        api.column("series_id").to_pylist(), api.column("reports").to_pylist(), strict=True
    ):
        if sid in wanted and wanted[sid][2] == "ok":
            totals[wanted[sid][:2]] += reports
    bulk = pq.read_table(
        STAGED_DIR / "openfda_faers_bulk" / "faers_bulk_daily.parquet",
        columns=["series_id", "counting", "reports"],
    ).to_pylist()
    for row in bulk:
        sid = row["series_id"]
        if (
            sid in wanted
            and wanted[sid][2] == "query_too_long"
            and row["counting"] == "api_equivalent"
        ):
            totals[wanted[sid][:2]] += row["reports"]
    return totals


def run_measurement(ctx: IngestContext) -> dict[str, Any]:
    """Measure every (ingredient, maker firm) whose count can change; write results; load."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    from switchback.identity.pipeline import DATASET, OUT_DIR
    from switchback.ingest import bq
    from switchback.ingest.sources.rxnorm import _read_staged
    from switchback.provenance import REPO_ROOT, current_provenance, write_results

    mentions = pq.read_table(OUT_DIR / "firm_mentions.parquet").to_pylist()
    firm_of_name = {
        m["raw_name"]: m["firm_id"] for m in mentions if m["source"] == "faers_manufacturer"
    }
    observed = pq.read_table(OUT_DIR / "faers_observed_names.parquet").to_pylist()
    scope = _read_staged("rxnorm", "scope_ingredients")
    jobs = plan(scope, observed, firm_of_name)
    current = current_totals()
    to_query = [j for j in jobs if changes(j)]
    ctx.log(f"  {len(jobs)} (ingredient, firm) pairs; {len(to_query)} can change; querying")
    rows = []
    for position, job in enumerate(jobs, start=1):
        cur = sum(current.get((job["ingredient_rxcui"], n), 0) for n in job["exact_names"])
        row = {
            "ingredient_rxcui": job["ingredient_rxcui"],
            "ingredient_name": job["ingredient_name"],
            "firm_id": job["firm_id"],
            "n_exact_names": len(job["exact_names"]),
            "n_variant_names": len(job["variant_names"]),
            "n_other_variant_names": len(job["other_variant_names"]),
            "variant_names": job["variant_names"],
            "current": cur,
        }
        if changes(job):
            row.update(measure(ctx, job))
        else:
            row.update({"firm_level_status": "unchanged", "firm_level": cur,
                        "variant_only_status": "ok", "variant_only": 0,
                        "not_excluded_status": "ok", "not_excluded": 0})  # fmt: skip
        rows.append(row)
        if position % 250 == 0:
            ctx.log(f"  variants: {position}/{len(jobs)}")
    summary = summarize(rows)
    write_results(REPO_ROOT / "results" / "faers_name_variants.json",
                  {"method": "R-016.2 (switchback/identity/variants.py)", **summary},
                  current_provenance())  # fmt: skip
    path = OUT_DIR / "faers_variant_impact.parquet"
    pq.write_table(pa.Table.from_pylist(rows), path)
    if ctx.load:
        loaded = bq.load_parquet(ctx.bigquery(), path, DATASET, "faers_variant_impact",
                                 "R-016.2: firm-level vs per-name FAERS unique counts")  # fmt: skip
        ctx.log(f"  loaded {loaded['table_id']}: {loaded['rows']} rows")
    return summary


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Totals and the distribution of change, over pairs measured without a too-long query."""
    measured = [r for r in rows if r["firm_level"] is not None]
    too_long = [r for r in rows if r["firm_level"] is None]
    changed = [r for r in measured if r["firm_level"] != r["current"]]

    def rel(r: dict[str, Any]) -> float:
        change = float(r["firm_level"] - r["current"])
        return change / max(float(r["current"]), 1.0)

    big = [r for r in changed if abs(rel(r)) >= 0.10 and max(r["current"], r["firm_level"]) >= 5]
    top = sorted(changed, key=lambda r: -abs(r["firm_level"] - r["current"]))[:30]
    return {
        "pairs": len(rows),
        "pairs_with_variant_names": sum(1 for r in rows if r["n_variant_names"]),
        "pairs_measured": len(measured),
        "pairs_query_too_long": len(too_long),
        "pairs_changed": len(changed),
        "pairs_changed_10pct_and_5_reports": len(big),
        "reports_current": sum(r["current"] for r in measured),
        "reports_firm_level": sum(r["firm_level"] for r in measured),
        "reports_variant_only": sum(r["variant_only"] or 0 for r in measured),
        "reports_not_excluded": sum(r["not_excluded"] or 0 for r in measured),
        "ingredients_query_too_long": sorted({r["ingredient_name"] for r in too_long}),
        "largest_changes": [
            {
                k: r[k]
                for k in (
                    "ingredient_name",
                    "firm_id",
                    "current",
                    "firm_level",
                    "variant_only",
                    "not_excluded",
                    "variant_names",
                )
            }
            for r in top
        ],
    }
