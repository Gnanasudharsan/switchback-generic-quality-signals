"""FAERS unique attribution when the query is too long (D-011).

Unique attribution counts reports that name firm F and NO other manufacturer of the ingredient:
``X AND NOT (M1 OR ... OR Mk)``. When that URL is too long, openFDA answers HTTP 414. These tests
pin down two facts behind the decision in D-011:

1. Splitting the ``NOT`` list into chunks and summing per-chunk counts is wrong, because a report
   that names manufacturers from two chunks is counted in neither or twice, depending on how the
   chunks are combined. The exact chunked form needs every earlier chunk's NOT list, so it is as
   long as the original query.
2. A 414 is recorded as ``query_too_long`` with no counts, never as partial or summed counts.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx

from switchback.ingest.common import IngestContext
from switchback.ingest.http import HostPolicy, PoliteClient
from switchback.ingest.sources.faers import fetch_series

# Toy reports: the set of manufacturer names each report lists for the suspect ingredient.
FIRM = "Firm F"
OTHERS = ["M1", "M2", "M3", "M4"]
CHUNKS = [["M1", "M2"], ["M3", "M4"]]
REPORTS = [
    {FIRM},  # unique to F
    {FIRM, "M1"},  # also names a manufacturer in chunk 1
    {FIRM, "M1", "M3"},  # names manufacturers in BOTH chunks
    {FIRM, "M4"},  # also names a manufacturer in chunk 2
    {"M2"},  # does not name F
]


def count(predicate: Any) -> int:
    return sum(1 for names in REPORTS if predicate(names))


def names_firm(names: set[str]) -> bool:
    return FIRM in names


def test_exact_unique_attribution_on_toy_reports() -> None:
    exact = count(lambda n: names_firm(n) and not (n & set(OTHERS)))
    assert exact == 1


def test_summing_chunk_counts_double_counts_a_report_matching_two_chunks() -> None:
    """Inclusion-exclusion done chunk by chunk: N(X) - sum_j N(X AND chunk_j).

    The report naming M1 and M3 is subtracted twice, so the sum is too low by one. It is the
    same overlap that makes any per-chunk sum wrong unless the chunks are mutually exclusive.
    """
    n_x = count(names_firm)
    per_chunk = [count(lambda n, c=set(c): names_firm(n) and bool(n & c)) for c in CHUNKS]
    naive = n_x - sum(per_chunk)
    exact = count(lambda n: names_firm(n) and not (n & set(OTHERS)))
    assert naive == exact - 1


def test_mutually_exclusive_chunks_need_every_earlier_not_list() -> None:
    """Making chunk j exclusive adds NOT(chunk_1 .. chunk_{j-1}); the last term lists all others.

    The result is correct, but the clauses for the last chunk name every other manufacturer,
    so its query is as long as the one that returned 414. Splitting cannot shorten it.
    """
    n_x = count(names_firm)
    exclusive_terms = []
    longest_clause = 0
    for j, chunk in enumerate(CHUNKS):
        earlier = {m for c in CHUNKS[:j] for m in c}
        exclusive_terms.append(
            count(lambda n, c=set(chunk), e=earlier: names_firm(n) and bool(n & c) and not (n & e))
        )
        longest_clause = max(longest_clause, len(chunk) + len(earlier))
    exact = count(lambda n: names_firm(n) and not (n & set(OTHERS)))
    assert n_x - sum(exclusive_terms) == exact
    assert longest_clause == len(OTHERS)


def test_http_414_is_recorded_as_not_computable(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(414, text="URI Too Long")

    client = PoliteClient(
        cache_dir=tmp_path / "cache",
        policies={"api.fda.gov": HostPolicy(min_interval_s=0.0)},
        sleep=lambda _s: None,
        transport=httpx.MockTransport(handler),
    )
    settings: Any = SimpleNamespace(openfda_api_key=None)
    ctx = IngestContext(settings=settings, http=client, load=False, log=lambda _m: None)
    status, results = fetch_series(ctx, "patient.drug.drugcharacterization:1")
    assert status == "query_too_long"
    assert results == []
