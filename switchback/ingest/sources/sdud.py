"""Medicaid State Drug Utilization Data (SDUD), filtered to the study ingredients before loading.

Each yearly SDUD file is close to 1 GB and the full 2012-2025 set would not fit on the build
machine's free disk, let alone in the BigQuery sandbox. So each file is **streamed once**:

* every line is hashed, so the manifest records the SHA-256 of the exact bytes CMS served;
* rows whose NDC is in the study NDC list (RxNorm ``ingredient_ndcs``) are kept, verbatim, in a
  gzip extract under ``data/raw/sdud/``;
* a small per-NDC yearly total is kept for **all** NDCs, so later phases can measure how much
  utilization the NDC list may have missed.

Terms: SDUD is public CMS data (https://data.medicaid.gov). Small cells (<11 prescriptions) are
suppressed by CMS and arrive with empty amounts; they are kept with ``suppression_used = true``.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
from collections import defaultdict
from collections.abc import Iterator
from typing import Any

from pydantic import BaseModel

from switchback.ingest.bq import TableLayout
from switchback.ingest.common import IngestContext, finish
from switchback.ingest.manifest import FileRecord, SourceRecord, file_record
from switchback.ingest.paths import raw_dir
from switchback.ingest.sources.rxnorm import _read_staged
from switchback.ingest.validate import validate_and_stage

DATASET = "raw_medicaid"
METASTORE = "https://data.medicaid.gov/api/1/metastore/schemas/dataset/items"
# Index period 2014-2024; quarter -8 of a 2014Q1 event is 2012Q1, and 2025 holds the
# post-period and lag window for late-2024 events.
YEARS = tuple(range(2012, 2026))
HEADER = (
    "Utilization Type,State,NDC,Labeler Code,Product Code,Package Size,Year,Quarter,"
    "Suppression Used,Product Name,Units Reimbursed,Number of Prescriptions,"
    "Total Amount Reimbursed,Medicaid Amount Reimbursed,Non Medicaid Amount Reimbursed"
)


class SdudRow(BaseModel):
    """One SDUD row (state x quarter x NDC x utilization type) for a study NDC.

    Product code and package size are the NDC's own segments, and the product
    name is in ``ndc_year_totals``; they are left out of this table to save sandbox storage
    (the verbatim extract on disk keeps every column).
    """

    year: int
    quarter: int
    state: str
    utilization_type: str
    ndc11: str
    labeler_code: str
    ingredient_rxcui: str | None  # from raw_nlm.ingredient_ndcs, for clustering and joins
    suppression_used: bool
    units_reimbursed: float | None
    number_of_prescriptions: int | None
    total_amount_reimbursed: float | None
    medicaid_amount_reimbursed: float | None


class SdudNdcYearTotal(BaseModel):
    """Yearly totals for every NDC in SDUD (state rows only, national 'XX' rows skipped)."""

    year: int
    ndc11: str
    labeler_code: str
    product_name: str | None
    in_study_list: bool
    rows: int
    suppressed_rows: int
    units_reimbursed: float
    number_of_prescriptions: int


def _number(text: str) -> float | None:
    text = text.strip()
    return float(text) if text else None


def _integer(text: str) -> int | None:
    value = _number(text)
    return int(value) if value is not None else None


def sdud_row(fields: list[str], ingredients: dict[str, str] | None = None) -> dict[str, Any]:
    """Map one CSV record (in ``HEADER`` order) to an ``SdudRow`` dict."""
    ndc11 = fields[2].strip().zfill(11)
    return {
        "labeler_code": fields[3].strip().zfill(5),
        "ingredient_rxcui": (ingredients or {}).get(ndc11),
        "utilization_type": fields[0].strip(),
        "state": fields[1].strip(),
        "ndc11": fields[2].strip().zfill(11),
        "year": int(fields[6]),
        "quarter": int(fields[7]),
        "suppression_used": fields[8].strip().lower() == "true",
        "units_reimbursed": _number(fields[10]),
        "number_of_prescriptions": _integer(fields[11]),
        "total_amount_reimbursed": _number(fields[12]),
        "medicaid_amount_reimbursed": _number(fields[13]),
    }


def year_urls(ctx: IngestContext) -> dict[int, tuple[str, str]]:
    """{year: (download URL, CMS 'modified' timestamp)} from the data.medicaid.gov metastore."""
    items = ctx.http.get(METASTORE, {"show-reference-ids": "false"}, use_cache=False).json()
    found: dict[int, tuple[str, str]] = {}
    for item in items:
        title = str(item.get("title", ""))
        if not title.startswith("State Drug Utilization Data "):
            continue
        year_text = title.rsplit(" ", 1)[-1]
        if not year_text.isdigit():
            continue
        for dist in item.get("distribution") or []:
            url = (dist.get("data") or {}).get("downloadURL") or dist.get("downloadURL")
            if url and str(url).endswith(".csv"):
                found[int(year_text)] = (str(url), str(item.get("modified", "")))
    return found


def filter_year(
    ctx: IngestContext, year: int, url: str, study_ndcs: set[str]
) -> tuple[FileRecord, FileRecord, dict[str, Any]]:
    """Stream one yearly file; write the filtered extract and all-NDC totals; return records."""
    folder = raw_dir("sdud")
    extract = folder / f"sdud_{year}_study_ndcs.csv.gz"
    totals_path = folder / f"sdud_{year}_ndc_totals.json.gz"
    marker = folder / f"sdud_{year}.complete.json"
    if marker.is_file() and extract.is_file() and totals_path.is_file():
        stats = json.loads(marker.read_text(encoding="utf-8"))
    else:
        digest = hashlib.sha256()
        totals: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"rows": 0, "suppressed_rows": 0, "units": 0.0, "rx": 0}
        )
        n_lines = n_kept = 0
        header_seen = None
        partial = extract.with_suffix(".part")
        with gzip.open(partial, "wt", encoding="utf-8", newline="") as out:
            writer = csv.writer(out)
            for line in ctx.http.stream_lines(url, digest):
                if not line:
                    continue
                if header_seen is None:
                    header_seen = line
                    writer.writerow(next(csv.reader([line])))
                    continue
                n_lines += 1
                fields = next(csv.reader([line]))
                if len(fields) < 15:
                    fields += [""] * (15 - len(fields))
                ndc11 = fields[2].strip().zfill(11)
                if fields[1].strip() != "XX":
                    total = totals[ndc11]
                    total["rows"] += 1
                    total["suppressed_rows"] += fields[8].strip().lower() == "true"
                    total["units"] += _number(fields[10]) or 0.0
                    total["rx"] += _integer(fields[11]) or 0
                    total["labeler_code"] = fields[3].strip()
                    total["product_name"] = fields[9].strip() or None
                if ndc11 in study_ndcs:
                    writer.writerow(fields)
                    n_kept += 1
                if n_lines % 1_000_000 == 0:
                    ctx.log(f"  {year}: {n_lines:,} rows read, {n_kept:,} kept")
        partial.replace(extract)
        with gzip.open(totals_path, "wt", encoding="utf-8") as handle:
            json.dump(totals, handle)
        stats = {
            "year": year,
            "url": url,
            "raw_sha256": digest.hexdigest(),
            "raw_rows": n_lines,
            "kept_rows": n_kept,
            "header": header_seen,
        }
        marker.write_text(json.dumps(stats, indent=2), encoding="utf-8")
    if stats.get("header") != HEADER:
        ctx.log(f"  WARNING {year}: header differs from the expected SDUD layout")
    raw = FileRecord(
        path=f"(streamed, not stored) {url.rsplit('/', 1)[-1]}",
        sha256=stats["raw_sha256"],
        bytes=0,
        source_url=url,
        note=f"{stats['raw_rows']} data rows streamed; {stats['kept_rows']} kept in extract",
    )
    return raw, file_record(extract, url, "rows for study NDCs, verbatim"), stats


def ingest_sdud(ctx: IngestContext) -> SourceRecord:
    """Filter every SDUD year to the study NDC list, then stage and load the extract."""
    source = "sdud"
    ingredient_rows = _read_staged("rxnorm", "ingredient_ndcs")
    study_ndcs = {r["ndc11"] for r in ingredient_rows}
    # Single-ingredient products only, so each NDC has one ingredient; the smallest RxCUI is
    # taken if RxNorm ever links an NDC to two (deterministic).
    ndc_ingredient: dict[str, str] = {}
    for row in sorted(ingredient_rows, key=lambda r: r["ingredient_rxcui"]):
        ndc_ingredient.setdefault(row["ndc11"], row["ingredient_rxcui"])
    ctx.log(f"  study NDC list: {len(study_ndcs):,} NDCs")
    urls = year_urls(ctx)
    files: list[FileRecord] = []
    totals_rows: list[dict[str, Any]] = []
    versions = []
    for year in YEARS:
        if year not in urls:
            raise RuntimeError(f"SDUD {year} not found in the data.medicaid.gov metastore")
        url, modified = urls[year]
        versions.append(f"{year}:{modified}")
        raw, extract, stats = filter_year(ctx, year, url, study_ndcs)
        files += [raw, extract]
        ctx.log(f"  {year}: {stats['raw_rows']:,} rows, {stats['kept_rows']:,} kept")
        totals_path = raw_dir("sdud") / f"sdud_{year}_ndc_totals.json.gz"
        with gzip.open(totals_path, "rt", encoding="utf-8") as handle:
            for ndc11, total in json.load(handle).items():
                totals_rows.append(
                    {
                        "year": year,
                        "ndc11": ndc11,
                        "labeler_code": total.get("labeler_code", ""),
                        "product_name": total.get("product_name"),
                        "in_study_list": ndc11 in study_ndcs,
                        "rows": total["rows"],
                        "suppressed_rows": total["suppressed_rows"],
                        "units_reimbursed": total["units"],
                        "number_of_prescriptions": total["rx"],
                    }
                )

    def extract_rows() -> Iterator[dict[str, Any]]:
        for year in YEARS:
            extract_path = raw_dir("sdud") / f"sdud_{year}_study_ndcs.csv.gz"
            with gzip.open(extract_path, "rt", encoding="utf-8", newline="") as handle:
                reader = csv.reader(handle)
                next(reader)
                for fields in reader:
                    yield sdud_row(fields, ndc_ingredient)

    stages = [
        validate_and_stage(source, "utilization", SdudRow, extract_rows()),
        validate_and_stage(source, "ndc_year_totals", SdudNdcYearTotal, totals_rows),
    ]
    return finish(
        ctx,
        source,
        DATASET,
        files,
        stages,
        source_version="; ".join(versions),
        notes=[
            "Raw yearly files are streamed and hashed, not stored (disk); the extract keeps "
            "every column of every row whose NDC is on the study list.",
            "State 'XX' rows are CMS national totals; they are kept in utilization but "
            "excluded from ndc_year_totals.",
        ],
        layouts={
            "utilization": TableLayout(
                range_field="year",
                range_start=2012,
                range_end=2026,
                clustering=("ingredient_rxcui", "labeler_code", "ndc11"),
            )
        },
        descriptions={
            "utilization": "Medicaid SDUD rows for study-ingredient NDCs, 2012-2025",
            "ndc_year_totals": "Yearly SDUD totals for every NDC (coverage checks)",
        },
    )
