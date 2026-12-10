"""Manufacturer names that openFDA reports on FAERS reports for each scope ingredient.

One aggregation query per ingredient (``count=patient.drug.openfda.manufacturer_name.exact``,
the same substance, suspect and date clauses as the count series). The API returns at most
1,000 names per query; an ingredient that reaches the cap is flagged ``truncated``.

These names include spellings that differ from today's NDC directory (openFDA attached them
when the report was processed) and names of firms that make *other* drugs on the same report.
Resolution decides which firm each name belongs to.
"""

from __future__ import annotations

from typing import Any

from switchback.ingest.common import IngestContext
from switchback.ingest.sources.faers import DATE_RANGE, EVENT_URL, any_of

NAME_FIELD = "patient.drug.openfda.manufacturer_name.exact"
COUNT_LIMIT = 1000


def ingredient_search(substances: list[str]) -> str:
    """Substance, suspect and date clauses shared with the count series (D-006)."""
    return " AND ".join(
        [
            any_of("patient.drug.openfda.substance_name.exact", substances),
            "patient.drug.drugcharacterization:1",
            f"receivedate:{DATE_RANGE}",
        ]
    )


def observed_names(ctx: IngestContext, scope: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rows of (ingredient, manufacturer name, reports naming it, truncated flag)."""
    rows: list[dict[str, Any]] = []
    for position, ingredient in enumerate(scope, start=1):
        substances = sorted(ingredient["substance_names"])
        if not substances:
            continue
        params: dict[str, Any] = {
            "search": ingredient_search(substances),
            "count": NAME_FIELD,
            "limit": COUNT_LIMIT,
        }
        key = ctx.openfda_key()
        if key:
            params["api_key"] = key
        reply = ctx.http.get(EVENT_URL, params, ok_statuses=frozenset({200, 404}))
        results = [] if reply.status == 404 else reply.json().get("results") or []
        truncated = len(results) >= COUNT_LIMIT
        for item in results:
            rows.append(
                {
                    "ingredient_rxcui": ingredient["ingredient_rxcui"],
                    "manufacturer_name": item["term"],
                    "reports": int(item["count"]),
                    "truncated": truncated,
                }
            )
        if position % 50 == 0:
            ctx.log(f"  FAERS names: {position}/{len(scope)} ingredients")
    return rows
