"""FAERS counts from openFDA's quarterly bulk files, for series the API cannot answer (D-012).

Some unique-attribution queries are longer than the openFDA API accepts (HTTP 414, D-011): the
``AND NOT`` list of other manufacturers is too long for ingredients with hundreds of labelers.
For those series only, this module computes the same counts locally:

1. **Extract.** Every partition of openFDA's ``drug/event`` bulk download (FDA's FAERS data,
   one folder per quarter, with the same ``openfda`` harmonized fields the API searches) is
   streamed once. Its SHA-256 is recorded and only a compact record of each report that has a
   drug of a target ingredient is kept (gzip JSON lines). The zip is then deleted, as for SDUD
   (D-007): the full download is ~115 GB and does not fit on the build machine.
2. **Deduplicate.** One record per ``safetyreportid``: the highest ``safetyreportversion``.
3. **Count.** Each series is evaluated with the API's own semantics (``report_matches``): every
   clause is tested against the report as a whole, not per drug (D-006). For unique attribution,
   "names *F* and no other manufacturer of *I*" is the same as "the set of manufacturers of *I*
   named on the report is exactly {*F*}", which needs one pass over the reports.
4. **Validate.** Series the API *did* answer are recomputed the same way and compared with the
   API's counts (``validate``), against the tolerance fixed in D-012 before the comparison ran.

Only aggregate daily counts are loaded to BigQuery. No report-level data leaves the machine, and
reports do not establish causation.
"""

from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
import sys
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ijson
from pydantic import BaseModel

from switchback.ingest.bq import TableLayout
from switchback.ingest.common import IngestContext, finish, parse_yyyymmdd
from switchback.ingest.http import PoliteClient
from switchback.ingest.manifest import FileRecord, SourceRecord, load_manifest, relative_to_data
from switchback.ingest.paths import raw_dir
from switchback.ingest.sources.faers import (
    DATASET,
    EVENT_URL,
    QUALITY_PTS,
    VARIANT_CLAUSES,
    plan_series,
)
from switchback.ingest.sources.rxnorm import _read_staged
from switchback.ingest.validate import validate_and_stage
from switchback.provenance import REPO_ROOT

SOURCE = "openfda_faers_bulk"
QUALITY_SET = frozenset(QUALITY_PTS)
# openFDA matches ``reactionmeddrapt.exact`` ignoring case ("DRUG INEFFECTIVE" and
# "Drug ineffective" return the same count; D-013), while older bulk records use mixed spellings.
# Reaction terms are therefore compared case-folded and stored in their Appendix B spelling.
QUALITY_BY_FOLD = {term.casefold(): term for term in QUALITY_PTS}
# Part of every marker fingerprint: extracts written under an older format are redone.
EXTRACT_FORMAT = "d013-reactions-casefold"
DOWNLOAD_INDEX = "https://api.fda.gov/download.json"
# openFDA rejects request URLs longer than this (measured: every logged 414 is above it and
# every answered query is below it; see D-011).
API_MAX_URL_BYTES = 8192
DATE_FROM, DATE_TO = "20040101", "20251231"  # same range as the API series
# Parallel partition downloads. Lowered from 4 after download.open.fda.gov answered 429
# (failed-steps row 15); each worker's client also caps its total retry wait.
EXTRACT_WORKERS = 2
# Validation sample, fixed in D-012 before any comparison: the target ingredients' answered
# series, plus every series of the VALIDATION_EXTRA ingredients that have the longest queries
# the API still answered (closest to the failing case).
VALIDATION_EXTRA = 3
# Tolerance, fixed in D-012: a series agrees when, in every year, |local - API| <= max(2, 1%).
TOLERANCE_ABS = 2
TOLERANCE_REL = 0.01
REQUIRED_AGREEMENT = 0.99


# --- compact reports -----------------------------------------------------------------------


@dataclass(frozen=True)
class Drug:
    """The three fields of one drug entry that the series definitions use."""

    characterization: str | None
    substances: frozenset[str]
    manufacturers: frozenset[str]


@dataclass(frozen=True)
class Report:
    """The fields of one FAERS report that the series definitions use."""

    safetyreportid: str
    version: int
    receivedate: str
    serious: str | None
    qualification: str | None
    reactions: frozenset[str]
    drugs: tuple[Drug, ...]


def compact(
    raw: dict[str, Any], substances: frozenset[str], makers: frozenset[str]
) -> dict[str, Any]:
    """The JSON-able subset of a bulk-file report that the series definitions can see.

    Only target substances, target manufacturers and Appendix B terms are kept: every series
    clause intersects with one of those sets, so dropping other values changes no count.
    """
    patient = raw.get("patient") or {}
    drugs = []
    for drug in patient.get("drug") or []:
        openfda = drug.get("openfda") or {}
        drugs.append(
            [
                drug.get("drugcharacterization"),
                sorted(substances.intersection(openfda.get("substance_name") or [])),
                sorted(makers.intersection(openfda.get("manufacturer_name") or [])),
            ]
        )
    reactions: set[str] = set()
    for reaction in patient.get("reaction") or []:
        term = reaction.get("reactionmeddrapt")
        if isinstance(term, str) and term.casefold() in QUALITY_BY_FOLD:
            reactions.add(QUALITY_BY_FOLD[term.casefold()])
    return {
        "id": raw.get("safetyreportid"),
        "v": raw.get("safetyreportversion"),
        "d": raw.get("receivedate"),
        "s": raw.get("serious"),
        "q": (raw.get("primarysource") or {}).get("qualification"),
        "r": sorted(reactions),
        "g": drugs,
    }


def to_report(row: dict[str, Any]) -> Report:
    """Rebuild a ``Report`` from a compact JSON line."""
    try:
        version = int(row.get("v") or 0)
    except ValueError:
        version = 0
    return Report(
        safetyreportid=str(row["id"]),
        version=version,
        receivedate=str(row.get("d") or ""),
        serious=None if row.get("s") is None else str(row["s"]),
        qualification=None if row.get("q") is None else str(row["q"]),
        reactions=frozenset(sys.intern(r) for r in row.get("r") or [] if r),
        drugs=tuple(
            Drug(
                None if c is None else sys.intern(str(c)),
                frozenset(sys.intern(x) for x in subs or []),
                frozenset(sys.intern(x) for x in makers or []),
            )
            for c, subs, makers in row.get("g") or []
        ),
    )


def has_substance(raw: dict[str, Any], substances: frozenset[str]) -> bool:
    """True if any drug on the raw report has one of ``substances`` (openFDA names)."""
    for drug in (raw.get("patient") or {}).get("drug") or []:
        names = (drug.get("openfda") or {}).get("substance_name") or []
        if substances.intersection(names):
            return True
    return False


def latest_versions(
    reports: Iterable[Report], max_version: dict[str, int] | None = None
) -> dict[str, Report]:
    """One report per ``safetyreportid``: the highest version (ties: the one seen last).

    ``max_version`` is the highest version of each id across ALL reports in the bulk files,
    including versions that no longer mention a target ingredient. A kept report older than
    that is dropped: its latest version does not belong to the series.
    """
    latest: dict[str, Report] = {}
    for report in reports:
        current = latest.get(report.safetyreportid)
        if current is None or report.version >= current.version:
            latest[report.safetyreportid] = report
    if max_version is not None:
        latest = {
            rid: r for rid, r in latest.items() if r.version >= max_version.get(rid, r.version)
        }
    return latest


# --- series semantics (mirrors faers.build_query) ------------------------------------------


def base_match(report: Report, substances: frozenset[str]) -> bool:
    """Substance, suspect and date clauses, each tested on the whole report (D-006)."""
    return (
        any(drug.substances & substances for drug in report.drugs)
        and any(drug.characterization == "1" for drug in report.drugs)
        and DATE_FROM <= report.receivedate <= DATE_TO
    )


def variant_match(report: Report, variant: str) -> bool:
    """The extra clauses of a variant (``VARIANT_CLAUSES``)."""
    for clause in VARIANT_CLAUSES[variant]:
        if clause == "QUALITY":
            if not report.reactions.intersection(QUALITY_PTS):
                return False
        elif clause == "serious:1":
            if report.serious != "1":
                return False
        elif clause == "primarysource.qualification:5":
            if report.qualification != "5":
                return False
        else:
            raise ValueError(f"unknown variant clause {clause!r}")
    return True


def named_makers(report: Report, makers: frozenset[str]) -> frozenset[str]:
    """The manufacturers of the ingredient named anywhere on the report."""
    named: set[str] = set()
    for drug in report.drugs:
        named |= drug.manufacturers & makers
    return frozenset(named)


def report_matches(
    report: Report,
    substances: frozenset[str],
    variant: str,
    manufacturer: str | None = None,
    others: frozenset[str] = frozenset(),
) -> bool:
    """Reference evaluator of one series on one report, clause for clause like the API query."""
    if not (base_match(report, substances) and variant_match(report, variant)):
        return False
    if manufacturer is not None and not any(
        manufacturer in drug.manufacturers for drug in report.drugs
    ):
        return False
    return not any(drug.manufacturers & others for drug in report.drugs)


def daily_counts(
    reports: Iterable[Report],
    jobs: list[dict[str, Any]],
    substances: frozenset[str],
    makers: frozenset[str],
) -> dict[int, Counter[str]]:
    """Daily counts for the given series of ONE ingredient, in one pass over its reports.

    A unique series for firm F counts a report when the manufacturers of the ingredient named
    on it are exactly {F}; that equals "names F AND NOT any other manufacturer" (tested against
    ``report_matches`` in the unit tests).
    """
    by_key: dict[tuple[str, str, str | None], int] = {}
    for job in jobs:
        by_key[(job["attribution"], job["variant"], job["manufacturer_name"])] = job["series_id"]
    variants = sorted({job["variant"] for job in jobs})
    counts: dict[int, Counter[str]] = {job["series_id"]: Counter() for job in jobs}
    for report in reports:
        if not base_match(report, substances):
            continue
        matched = [v for v in variants if variant_match(report, v)]
        if not matched:
            continue
        named = named_makers(report, makers)
        unique_firm = next(iter(named)) if len(named) == 1 else None
        for variant in matched:
            ingredient_id = by_key.get(("ingredient", variant, None))
            if ingredient_id is not None:
                counts[ingredient_id][report.receivedate] += 1
            if unique_firm is not None:
                unique_id = by_key.get(("unique", variant, unique_firm))
                if unique_id is not None:
                    counts[unique_id][report.receivedate] += 1
    return counts


# --- extraction ----------------------------------------------------------------------------


def extract_dir() -> Path:
    return raw_dir(SOURCE) / "extract"


def _extract_paths(file_url: str) -> tuple[Path, Path, Path]:
    quarter, name = file_url.rstrip("/").split("/")[-2:]
    stem = name.removesuffix(".json.zip")
    folder = extract_dir() / quarter
    return (
        folder / f"{stem}.jsonl.gz",
        folder / f"{stem}.ids.tsv.gz",
        folder / f"{stem}.complete.json",
    )


def targets_fingerprint(substances: list[str], makers: list[str]) -> str:
    """SHA-256 of the target lists and extract format, stored in each marker.

    A marker whose fingerprint differs (other targets, or an older ``EXTRACT_FORMAT``) is
    never reused: that partition is downloaded and extracted again.
    """
    text = json.dumps([sorted(substances), sorted(makers), EXTRACT_FORMAT])
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _version(value: Any) -> int:
    try:
        return int(value or 0)
    except ValueError:
        return 0


def extract_partition(
    file_url: str, expected_records: int, substances: list[str], makers: list[str]
) -> dict[str, Any]:
    """Download one partition, keep compact target-ingredient reports, delete the zip.

    Runs in a worker process with its own polite client. Writes the extract, then a
    completion marker last, so an interrupted partition is redone from scratch.
    """
    out_path, ids_path, marker = _extract_paths(file_url)
    fingerprint = targets_fingerprint(substances, makers)
    if marker.is_file():
        done: dict[str, Any] = json.loads(marker.read_text(encoding="utf-8"))
        if done.get("targets") == fingerprint:
            return done
        marker.unlink()  # extracted for a different target list: redo
    out_path.parent.mkdir(parents=True, exist_ok=True)
    zip_path = out_path.with_suffix(".zip.download")
    targets = frozenset(substances)
    target_makers = frozenset(makers)
    client = PoliteClient()
    try:
        sha256, size = client.stream_to_file(file_url, zip_path)
    finally:
        client.close()
    seen = kept = 0
    partial = out_path.with_suffix(".part")
    ids_partial = ids_path.with_suffix(".part")
    with (
        zipfile.ZipFile(zip_path) as archive,
        gzip.open(partial, "wt", encoding="utf-8") as sink,
        gzip.open(ids_partial, "wt", encoding="utf-8") as ids,
    ):
        for member in archive.namelist():
            with archive.open(member) as handle:
                for raw in ijson.items(handle, "results.item"):
                    seen += 1
                    ids.write(
                        f"{raw.get('safetyreportid')}\t{_version(raw.get('safetyreportversion'))}\n"
                    )
                    if has_substance(raw, targets):
                        row = compact(raw, targets, target_makers)
                        sink.write(json.dumps(row, separators=(",", ":")) + "\n")
                        kept += 1
    zip_path.unlink()
    if seen != expected_records:
        partial.unlink()
        ids_partial.unlink()
        raise ValueError(f"{file_url}: {seen} records, index says {expected_records}")
    partial.rename(out_path)
    ids_partial.rename(ids_path)
    record = {
        "file_url": file_url,
        "sha256": sha256,
        "bytes": size,
        "records": seen,
        "kept": kept,
        "extract": str(out_path.relative_to(REPO_ROOT)),
        "ids": str(ids_path.relative_to(REPO_ROOT)),
        "targets": fingerprint,
    }
    marker.write_text(json.dumps(record) + "\n", encoding="utf-8")
    return record


def bulk_partitions(ctx: IngestContext) -> tuple[str, list[dict[str, Any]]]:
    """The export date and partition list of openFDA's ``drug/event`` bulk download."""
    index = ctx.http.get(DOWNLOAD_INDEX).json()
    event = index["results"]["drug"]["event"]
    return str(event.get("export_date")), list(event["partitions"])


def url_bytes(search: str, key_length: int) -> int:
    """Length of the API request URL for a search (the key is counted by length only)."""
    import httpx

    params = {"search": search, "count": "receivedate", "api_key": "k" * key_length}
    return len(str(httpx.URL(EVENT_URL, params=params)))


def target_ingredients(ctx: IngestContext, scope: list[dict[str, Any]]) -> dict[str, Any]:
    """Ingredients with series the API cannot answer, and the validation-only ingredients."""
    key = ctx.openfda_key()
    key_length = len(key) if key else 0
    longest: dict[str, int] = defaultdict(int)
    for job in plan_series(scope):
        length = url_bytes(job["search"], key_length)
        longest[job["ingredient_rxcui"]] = max(longest[job["ingredient_rxcui"]], length)
    affected = sorted(r for r, n in longest.items() if n > API_MAX_URL_BYTES)
    answered = sorted(
        (r for r, n in longest.items() if n <= API_MAX_URL_BYTES), key=lambda r: -longest[r]
    )
    return {
        "affected": affected,
        "validation_extra": answered[:VALIDATION_EXTRA],
        "longest_url_bytes": dict(longest),
    }


def run_extract(
    ctx: IngestContext, substances: list[str], makers: list[str]
) -> tuple[str, list[dict[str, Any]]]:
    """Extract every partition (resumable: finished partitions have a marker)."""
    export_date, partitions = bulk_partitions(ctx)
    ctx.log(f"  bulk export {export_date}: {len(partitions)} partitions; extracting {substances}")
    records: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=EXTRACT_WORKERS) as pool:
        futures = [
            pool.submit(extract_partition, p["file"], int(p["records"]), substances, makers)
            for p in partitions
        ]
        for n, future in enumerate(as_completed(futures), start=1):
            records.append(future.result())
            if n % 50 == 0 or n == len(futures):
                ctx.log(f"  extracted {n}/{len(futures)} partitions")
    return export_date, sorted(records, key=lambda r: r["file_url"])


def read_extracts(records: list[dict[str, Any]]) -> Iterator[Report]:
    for record in records:
        with gzip.open(REPO_ROOT / record["extract"], "rt", encoding="utf-8") as handle:
            for line in handle:
                yield to_report(json.loads(line))


def max_versions(records: list[dict[str, Any]], wanted: set[str]) -> dict[str, int]:
    """Highest version of each wanted id across every report in the bulk files."""
    best: dict[str, int] = {}
    for record in records:
        with gzip.open(REPO_ROOT / record["ids"], "rt", encoding="utf-8") as handle:
            for line in handle:
                rid, version = line.rstrip("\n").split("\t")
                if rid in wanted:
                    best[rid] = max(best.get(rid, 0), int(version))
    return best


# --- validation ----------------------------------------------------------------------------


def yearly(counts: Counter[str]) -> Counter[str]:
    out: Counter[str] = Counter()
    for day, n in counts.items():
        out[day[:4]] += n
    return out


def series_agrees(local: Counter[str], api: Counter[str]) -> bool:
    """D-012 tolerance: in every year, |local - API| <= max(TOLERANCE_ABS, TOLERANCE_REL * API)."""
    local_y, api_y = yearly(local), yearly(api)
    for year in set(local_y) | set(api_y):
        allowed = max(TOLERANCE_ABS, TOLERANCE_REL * api_y[year])
        if abs(local_y[year] - api_y[year]) > allowed:
            return False
    return True


def validate(
    local: dict[int, Counter[str]],
    api: dict[int, Counter[str]],
    variant_of: dict[int, str],
) -> dict[str, Any]:
    """Agreement between local and API counts for every series both have.

    Passing needs ``REQUIRED_AGREEMENT`` overall AND within every variant (D-013), so a
    systematic miss in one variant cannot hide inside the overall share.
    """
    ids = sorted(set(local) & set(api))
    agree = [sid for sid in ids if series_agrees(local[sid], api[sid])]
    agree_set = set(agree)
    by_variant: dict[str, dict[str, Any]] = {}
    for variant in sorted({variant_of[sid] for sid in ids}):
        members = [sid for sid in ids if variant_of[sid] == variant]
        within = sum(1 for sid in members if sid in agree_set)
        by_variant[variant] = {
            "series_compared": len(members),
            "series_within_tolerance": within,
            "share_within_tolerance": within / len(members),
            "passed": within / len(members) >= REQUIRED_AGREEMENT,
        }
    exact_days = sum(1 for sid in ids if local[sid] == api[sid])
    total_local = sum(sum(local[sid].values()) for sid in ids)
    total_api = sum(sum(api[sid].values()) for sid in ids)
    worst = sorted(
        ids,
        key=lambda sid: -abs(sum(local[sid].values()) - sum(api[sid].values())),
    )[:10]
    share = len(agree) / len(ids) if ids else 0.0
    return {
        "series_compared": len(ids),
        "series_within_tolerance": len(agree),
        "share_within_tolerance": share,
        "required_share": REQUIRED_AGREEMENT,
        "passed": bool(ids)
        and share >= REQUIRED_AGREEMENT
        and all(v["passed"] for v in by_variant.values()),
        "by_variant": by_variant,
        "series_outside_tolerance": [sid for sid in ids if sid not in agree_set],
        "series_identical_daily": exact_days,
        "reports_local": total_local,
        "reports_api": total_api,
        "largest_total_differences": [
            {
                "series_id": sid,
                "local": sum(local[sid].values()),
                "api": sum(api[sid].values()),
            }
            for sid in worst
        ],
        "tolerance": (
            f"every year |local - API| <= max({TOLERANCE_ABS}, {TOLERANCE_REL:.0%} of API)"
        ),
    }


# --- source --------------------------------------------------------------------------------


class FaersBulkSeries(BaseModel):
    series_id: int
    ingredient_rxcui: str
    ingredient_name: str
    attribution: str
    variant: str
    manufacturer_name: str | None = None
    n_other_manufacturers_excluded: int
    api_status: str
    method: str  # openfda_bulk_local
    bulk_export_date: str
    n_days: int


class FaersBulkDaily(BaseModel):
    """Like ``FaersDaily``, plus ``counting``: ``api_equivalent`` or ``latest_version_dedup``."""

    series_id: int
    ingredient_rxcui: str
    counting: str
    receive_year: int
    receive_date: dt.date
    reports: int


def release_check(ctx: IngestContext, extracts: list[dict[str, Any]]) -> dict[str, Any]:
    """Is the API serving the same FAERS release as the bulk files? (D-012)

    openFDA's ``meta.last_updated`` and the bulk index's ``export_date`` are different kinds of
    date, so the test is the record count: the API's total must equal the number of records
    streamed from the bulk files.
    """
    params = {"limit": "1"}
    key = ctx.openfda_key()
    if key:
        params["api_key"] = key
    meta = ctx.http.get(EVENT_URL, params, use_cache=False).json()["meta"]
    bulk_total = sum(int(r["records"]) for r in extracts)
    api_total = int(meta["results"]["total"])
    return {
        "api_last_updated": meta.get("last_updated"),
        "api_total_records": api_total,
        "bulk_total_records": bulk_total,
        "aligned": api_total == bulk_total,
    }


def _api_series() -> tuple[dict[int, str], dict[int, Counter[str]]]:
    """API status and daily counts of every series, from the staged ``openfda_faers`` tables."""
    statuses = {
        row["series_id"]: row["status"] for row in _read_staged("openfda_faers", "faers_series")
    }
    daily: dict[int, Counter[str]] = defaultdict(Counter)
    for row in _read_staged("openfda_faers", "faers_daily"):
        daily[row["series_id"]][row["receive_date"].strftime("%Y%m%d")] += row["reports"]
    return statuses, daily


def ingest_faers_bulk(ctx: IngestContext) -> SourceRecord:
    """Local counts for the API's ``query_too_long`` series, validated on answered series."""
    from switchback.provenance import current_provenance, write_results

    manifest = load_manifest()
    api_source = manifest.sources.get("openfda_faers")
    if api_source is None or not api_source.complete:
        raise RuntimeError("run `switchback ingest --source openfda_faers` to completion first")
    scope = _read_staged("rxnorm", "scope_ingredients")
    by_rxcui = {row["ingredient_rxcui"]: row for row in scope}
    targets = target_ingredients(ctx, scope)
    wanted = targets["affected"] + targets["validation_extra"]
    substances = sorted({s for r in wanted for s in by_rxcui[r]["substance_names"]})
    makers = sorted({m for r in wanted for m in by_rxcui[r]["manufacturer_names"]})
    export_date, extracts = run_extract(ctx, substances, makers)

    statuses, api_daily = _api_series()
    jobs = plan_series(scope)
    too_long = {j["series_id"] for j in jobs if statuses.get(j["series_id"]) == "query_too_long"}
    outside = {j["ingredient_rxcui"] for j in jobs if j["series_id"] in too_long} - set(wanted)
    if outside:
        raise RuntimeError(f"query_too_long series for ingredients not extracted: {outside}")

    release = release_check(ctx, extracts)
    ctx.log(f"  release: {release}")

    kept = list(read_extracts(extracts))
    latest_all = latest_versions(kept, max_versions(extracts, {r.safetyreportid for r in kept}))
    ctx.log(f"  {len(kept)} kept records, {len(latest_all)} after keeping one per report id")
    counted = {
        # Every record, as the API counts them (it keeps legacy duplicate records, D-012).
        "api_equivalent": kept,
        # One record per safetyreportid, the highest version in the whole export.
        "latest_version_dedup": list(latest_all.values()),
    }
    local: dict[str, dict[int, Counter[str]]] = {name: {} for name in counted}
    for rxcui in wanted:
        ingredient = by_rxcui[rxcui]
        subs = frozenset(ingredient["substance_names"])
        makers_i = frozenset(ingredient["manufacturer_names"])
        ingredient_jobs = [j for j in jobs if j["ingredient_rxcui"] == rxcui]
        for name, records in counted.items():
            local[name].update(daily_counts(records, ingredient_jobs, subs, makers_i))

    answered = {sid for sid in local["api_equivalent"] if statuses.get(sid) in ("ok", "no_matches")}
    api_answered = {sid: api_daily.get(sid, Counter()) for sid in answered}
    variant_of = {j["series_id"]: j["variant"] for j in jobs}
    checks = {
        name: validate({sid: local[name][sid] for sid in answered}, api_answered, variant_of)
        for name in counted
    }
    check = checks["api_equivalent"]  # the method check (D-012); dedup is reported beside it
    write_results(
        REPO_ROOT / "results" / "faers_bulk_validation.json",
        {
            "method": "D-012, D-013",
            "bulk_export_date": export_date,
            "release": release,
            "targets": {k: v for k, v in targets.items() if k != "longest_url_bytes"},
            "partitions": len(extracts),
            "reports_seen": sum(r["records"] for r in extracts),
            "reports_kept": len(kept),
            "reports_kept_after_dedup": len(latest_all),
            "query_too_long_series": len(too_long),
            "validation": checks,
        },
        current_provenance(source_versions={"openfda drug/event bulk export": export_date}),
    )
    for name, result in checks.items():
        ctx.log(
            f"  validation [{name}]: {result['series_within_tolerance']}/"
            f"{result['series_compared']} series within tolerance; passed={result['passed']}"
        )
    if not (release["aligned"] and check["passed"]):
        raise RuntimeError(
            "bulk counts did not reproduce the API within the D-012 tolerance (or the releases "
            "differ). Nothing was loaded. Diagnose before deciding: release, versions, "
            "attribution or a bug (results/faers_bulk_validation.json)"
        )

    by_id = {j["series_id"]: j for j in jobs}
    series_rows = []
    daily_rows = []
    for sid in sorted(too_long):
        job = by_id[sid]
        series_rows.append(
            {
                **{k: job[k] for k in FaersBulkSeries.model_fields if k in job},
                "api_status": "query_too_long",
                "method": "openfda_bulk_local",
                "bulk_export_date": export_date,
                "n_days": len(local["api_equivalent"][sid]),
            }
        )
        for name in counted:
            for day, n in sorted(local[name][sid].items()):
                daily_rows.append(
                    {
                        "series_id": sid,
                        "ingredient_rxcui": job["ingredient_rxcui"],
                        "counting": name,
                        "receive_year": int(day[:4]),
                        "receive_date": parse_yyyymmdd(day),
                        "reports": n,
                    }
                )
    stages = [
        validate_and_stage(SOURCE, "faers_bulk_series", FaersBulkSeries, series_rows),
        validate_and_stage(SOURCE, "faers_bulk_daily", FaersBulkDaily, daily_rows),
    ]
    files = [
        FileRecord(
            path=relative_to_data(REPO_ROOT / r["extract"]),
            sha256=r["sha256"],
            bytes=r["bytes"],
            source_url=r["file_url"],
            note=f"SHA-256 and size of the full zip; {r['kept']} of {r['records']} reports kept",
        )
        for r in extracts
    ]
    return finish(
        ctx,
        SOURCE,
        DATASET,
        files,
        stages,
        source_version=f"openFDA drug/event bulk export {export_date}",
        notes=[
            f"computed {len(too_long)} query_too_long series locally (D-012)",
            f"validation passed: {check['series_within_tolerance']}/{check['series_compared']}",
            "Aggregate daily counts only. Reports do not establish causation.",
        ],
        layouts={
            "faers_bulk_daily": TableLayout(
                range_field="receive_year",
                range_start=2004,
                range_end=2027,
                clustering=("ingredient_rxcui", "series_id"),
            )
        },
        descriptions={
            "faers_bulk_series": "FAERS series computed from openFDA bulk files (D-012)",
            "faers_bulk_daily": "Daily FAERS report counts from openFDA bulk files (D-012)",
        },
    )
