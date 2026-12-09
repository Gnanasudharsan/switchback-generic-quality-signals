"""Progress of long ingest runs, measured from files on disk (not from logs).

A request counts as done when its response is in the HTTP cache, so these numbers are exact
even while a run is in progress, and they survive restarts.
"""

from __future__ import annotations

from typing import Any

from switchback.ingest.http import cache_key
from switchback.ingest.manifest import load_manifest
from switchback.ingest.paths import CACHE_DIR, STAGED_DIR


def _cached(url: str, params: dict[str, str] | None = None) -> bool:
    key = cache_key(url, params)
    return (CACHE_DIR / key[:2] / f"{key}.meta.json").is_file()


def _read(source: str, table: str) -> list[dict[str, Any]]:
    import pyarrow.parquet as pq

    path = STAGED_DIR / source / f"{table}.parquet"
    rows: list[dict[str, Any]] = pq.read_table(path).to_pylist() if path.is_file() else []
    return rows


def faers_progress() -> dict[str, int]:
    """Planned FAERS count queries (rebuilt from the scope) and how many are cached."""
    from switchback.ingest.sources import faers

    planned = done = 0
    for ingredient in _read("rxnorm", "scope_ingredients"):
        substances = ingredient["substance_names"]
        if not substances:
            continue
        searches = [faers.build_query(substances, v) for v in faers.INGREDIENT_VARIANTS]
        makers = ingredient["manufacturer_names"]
        for maker in makers:
            others = [m for m in makers if m != maker]
            searches += [
                faers.build_query(substances, v, maker, others) for v in faers.UNIQUE_VARIANTS
            ]
        for search in searches:
            planned += 1
            done += _cached(faers.EVENT_URL, {"search": search, "count": "receivedate"})
    return {"planned": planned, "cached": done}


def letters_progress() -> dict[str, int]:
    """Drug-quality warning letters to fetch and how many are cached."""
    targets = [
        r["letter_url"]
        for r in _read("fda_warning_letters", "listing")
        if r["drug_quality"] and r["letter_url"]
    ]
    if not targets:
        # The listing is staged only when the run finishes; rebuild it from the cache.
        from switchback.ingest.sources import fda_web

        rows: list[dict[str, Any]] = []
        start = 0
        while True:
            params = fda_web._ajax_params(start)
            key = cache_key(fda_web.WL_AJAX, params)
            meta = CACHE_DIR / key[:2] / f"{key}.meta.json"
            if not meta.is_file():
                break
            import gzip
            import json

            body = (CACHE_DIR / key[:2] / f"{key}.body.gz").read_bytes()
            page = json.loads(gzip.decompress(body))
            rows += [fda_web.listing_row(cells) for cells in page["data"]]
            start += fda_web.WL_PAGE_SIZE
            if start >= int(page["recordsTotal"]):
                break
        targets = [r["letter_url"] for r in rows if r["drug_quality"] and r["letter_url"]]
    return {"planned": len(targets), "cached": sum(_cached(url) for url in targets)}


def status() -> dict[str, Any]:
    """Completed sources from the manifest plus cache-based progress of the long fetches."""
    manifest = load_manifest()
    return {
        "complete_sources": sorted(n for n, r in manifest.sources.items() if r.complete),
        "openfda_faers_queries": faers_progress(),
        "warning_letter_texts": letters_progress(),
    }
