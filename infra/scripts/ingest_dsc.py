"""Ingest FDA Drug Safety Communications and match their titles to scope ingredients.

Usage: ``uv run python infra/scripts/ingest_dsc.py``

Writes
* ``data/raw/fda_dsc/dsc.jsonl`` (gitignored): one DSC per line (title, date, url, source_page).
* ``results/dsc_coverage.json``: records per year, pages fetched and failed.
* ``results/dsc_ingredient_matches.json``: matched scope ingredients per DSC (rule in
  ``switchback/backtest/dsc_match.py``) and DSCs with at least one match per year.

The only BigQuery table read is ``sb_staging.stg_scope_ingredients`` (names of the scope
ingredients); no recall, event or outcome table is queried. Exits non-zero if any listing page
failed, so an incomplete run is never mistaken for a complete one.
"""

from __future__ import annotations

import collections
import sys
from datetime import UTC, datetime
from typing import Any

from google.cloud import bigquery

from switchback.backtest.dsc_match import match_titles
from switchback.config import load_settings
from switchback.ingest.http import PoliteClient
from switchback.ingest.paths import raw_dir
from switchback.ingest.sources.dsc import (
    FIRST_YEAR,
    LAST_YEAR,
    SOURCE,
    coverage_by_year,
    ingest_dsc,
)
from switchback.provenance import REPO_ROOT, current_provenance, write_results

COVERAGE_PATH = REPO_ROOT / "results" / "dsc_coverage.json"
MATCHES_PATH = REPO_ROOT / "results" / "dsc_ingredient_matches.json"
SCOPE_QUERY = (
    "SELECT ingredient_rxcui, ingredient_name FROM sb_staging.stg_scope_ingredients "
    "ORDER BY ingredient_rxcui"
)


def scope_ingredients() -> list[tuple[str, str]]:
    """(ingredient_rxcui, ingredient_name) pairs from the scope table."""
    settings = load_settings()
    client = bigquery.Client(project=settings.gcp_project_id, location=settings.bq_location)
    rows = client.query(SCOPE_QUERY).result()
    return [(str(row["ingredient_rxcui"]), str(row["ingredient_name"])) for row in rows]


def main() -> int:
    """Run the ingestion and the matching; return a process exit code."""
    fetched_at = datetime.now(UTC).isoformat(timespec="seconds")
    client = PoliteClient()
    try:
        result = ingest_dsc(client)
    finally:
        client.close()

    records = result.records
    year_mismatches = [
        {"date": str(r.date), "title": r.title, "url": r.url, "source_page": r.source_page}
        for r in records
        if f"/{r.date.year}-drug-safety-communications" not in r.source_page
        and "web.archive.org" in r.source_page
    ]
    coverage: dict[str, Any] = {
        "description": (
            "FDA Drug Safety Communications listed on the live DSC index and on the archived "
            "per-year DSC pages FDA links to; deduplicated by URL and by (date, title)."
        ),
        "fetched_at_utc": fetched_at,
        "output_file": str((raw_dir(SOURCE) / "dsc.jsonl").relative_to(REPO_ROOT)),
        "total_records": len(records),
        "range": [f"{FIRST_YEAR}-01-01", f"{LAST_YEAR}-12-31"],
        **coverage_by_year(records),
        "records_dated_outside_their_year_page": year_mismatches,
        "year_pages_expected": result.year_pages_expected,
        "year_pages_missing_from_archive": result.year_pages_missing_from_archive,
        "pages_fetched": result.pages.fetched,
        "pages_failed": result.pages.failed,
        "complete": not result.pages.failed and not result.year_pages_missing_from_archive,
    }
    snapshot = fetched_at[:10]
    sources = {"fda_dsc": "live index + Wayback snapshots of FDA per-year DSC pages"}
    write_results(COVERAGE_PATH, coverage, current_provenance(snapshot, sources))

    ingredients = scope_ingredients()
    in_range = [r for r in records if FIRST_YEAR <= r.date.year <= LAST_YEAR]
    matches = match_titles(
        (r.model_dump(mode="json") for r in sorted(in_range, key=lambda r: (r.date, r.url))),
        ingredients,
    )
    per_year = {str(year): 0 for year in range(FIRST_YEAR, LAST_YEAR + 1)}
    for entry in matches:
        if entry["matched_rxcuis"]:
            per_year[entry["date"][:4]] += 1
    rxcui_counts = collections.Counter(rx for entry in matches for rx in entry["matched_rxcuis"])
    names = dict(ingredients)
    payload = {
        "rule": "switchback/backtest/dsc_match.py (docs/dsc-matching-rule.md)",
        "n_scope_ingredients": len(ingredients),
        "n_dscs_in_range": len(matches),
        "n_dscs_with_match": sum(1 for entry in matches if entry["matched_rxcuis"]),
        "dscs_with_match_per_year": per_year,
        "ingredients_matched": [
            {"rxcui": rxcui, "name": names[rxcui], "n_dscs": count}
            for rxcui, count in sorted(rxcui_counts.items(), key=lambda kv: names[kv[0]])
        ],
        "dscs": matches,
    }
    write_results(MATCHES_PATH, payload, current_provenance(snapshot, sources))

    print(f"DSC records: {len(records)}; failed pages: {len(result.pages.failed)}")
    print(
        f"DSCs {FIRST_YEAR}-{LAST_YEAR} with >=1 scope ingredient: {payload['n_dscs_with_match']}"
    )
    return 0 if coverage["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
