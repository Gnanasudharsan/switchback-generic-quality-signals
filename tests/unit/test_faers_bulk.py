"""Local FAERS counts from bulk files (D-012): semantics must match the API query exactly."""

from __future__ import annotations

import random
from collections import Counter
from typing import Any

from switchback.ingest.sources.faers import INGREDIENT_VARIANTS, QUALITY_PTS, UNIQUE_VARIANTS
from switchback.ingest.sources.faers_bulk import (
    Drug,
    Report,
    compact,
    daily_counts,
    has_substance,
    latest_versions,
    report_matches,
    series_agrees,
    to_report,
    validate,
)

SUBS = frozenset({"ACETAMINOPHEN"})
MAKERS = frozenset({"Firm A", "Firm B", "Firm C"})


def jobs_for(makers: frozenset[str]) -> list[dict[str, Any]]:
    jobs: list[dict[str, Any]] = []
    for variant in INGREDIENT_VARIANTS:
        jobs.append(
            {
                "series_id": len(jobs) + 1,
                "attribution": "ingredient",
                "variant": variant,
                "manufacturer_name": None,
            }
        )
    for maker in sorted(makers):
        for variant in UNIQUE_VARIANTS:
            jobs.append(
                {
                    "series_id": len(jobs) + 1,
                    "attribution": "unique",
                    "variant": variant,
                    "manufacturer_name": maker,
                }
            )
    return jobs


def random_report(rng: random.Random, n: int) -> Report:
    drugs = []
    for _ in range(rng.randint(1, 3)):
        drugs.append(
            Drug(
                characterization=rng.choice(["1", "2", "3", None]),
                substances=frozenset(
                    rng.sample(["ACETAMINOPHEN", "IBUPROFEN", "CAFFEINE"], rng.randint(0, 2))
                ),
                manufacturers=frozenset(
                    rng.sample(["Firm A", "Firm B", "Firm C", "Other Co"], rng.randint(0, 2))
                ),
            )
        )
    return Report(
        safetyreportid=str(n),
        version=1,
        receivedate=rng.choice(["20031231", "20100105", "20200301", "20251231", "20260101"]),
        serious=rng.choice(["1", "2", None]),
        qualification=rng.choice(["1", "3", "5", None]),
        reactions=frozenset(
            rng.sample([*QUALITY_PTS[:3], "Nausea", "Headache"], rng.randint(0, 2))
        ),
        drugs=tuple(drugs),
    )


def test_one_pass_counts_equal_the_clause_by_clause_reference() -> None:
    rng = random.Random(20261208)
    reports = [random_report(rng, n) for n in range(3000)]
    jobs = jobs_for(MAKERS)
    fast = daily_counts(reports, jobs, SUBS, MAKERS)
    for job in jobs:
        maker = job["manufacturer_name"]
        others = MAKERS - {maker} if job["attribution"] == "unique" else frozenset()
        slow: Counter[str] = Counter(
            r.receivedate
            for r in reports
            if report_matches(r, SUBS, job["variant"], maker, frozenset(others))
        )
        assert fast[job["series_id"]] == slow, job


def test_report_naming_two_firms_counts_for_neither_unique_series() -> None:
    both = Report(
        "1",
        1,
        "20200101",
        "1",
        "5",
        frozenset(),
        (
            Drug("1", SUBS, frozenset({"Firm A"})),
            Drug("2", frozenset(), frozenset({"Firm B"})),
        ),
    )
    counts = daily_counts([both], jobs_for(MAKERS), SUBS, MAKERS)
    by_id = {j["series_id"]: j for j in jobs_for(MAKERS)}
    unique_totals = sum(
        sum(c.values()) for sid, c in counts.items() if by_id[sid]["attribution"] == "unique"
    )
    assert unique_totals == 0
    assert sum(counts[1].values()) == 1  # still counted once at ingredient level


def test_latest_version_wins_even_when_it_drops_the_ingredient() -> None:
    old = Report("9", 1, "20200101", None, None, frozenset(), (Drug("1", SUBS, frozenset()),))
    newer_same = Report(
        "9", 2, "20200101", None, None, frozenset(), (Drug("1", SUBS, frozenset()),)
    )
    assert latest_versions([old, newer_same])["9"].version == 2
    # version 3 exists in the bulk files but no longer mentions the ingredient (not extracted)
    assert latest_versions([old, newer_same], {"9": 3}) == {}


def test_compact_keeps_every_value_a_series_can_see() -> None:
    raw = {
        "safetyreportid": "77",
        "safetyreportversion": "2",
        "receivedate": "20200101",
        "serious": "1",
        "primarysource": {"qualification": "5"},
        "patient": {
            "reaction": [{"reactionmeddrapt": "Drug ineffective"}, {"reactionmeddrapt": "Nausea"}],
            "drug": [
                {
                    "drugcharacterization": "1",
                    "openfda": {
                        "substance_name": ["ACETAMINOPHEN"],
                        "manufacturer_name": ["Firm A", "Unrelated Inc"],
                    },
                },
                {"drugcharacterization": "2", "openfda": {"substance_name": ["WARFARIN"]}},
            ],
        },
    }
    assert has_substance(raw, SUBS)
    report = to_report(compact(raw, SUBS, MAKERS))
    assert report.version == 2
    assert report.reactions == {"Drug ineffective"}
    assert report.drugs[0].manufacturers == {"Firm A"}
    for variant in UNIQUE_VARIANTS:
        assert report_matches(report, SUBS, variant, "Firm A", MAKERS - {"Firm A"})


def test_tolerance_is_per_year() -> None:
    api = Counter({"20200101": 300, "20210101": 5})
    assert series_agrees(Counter({"20200101": 303, "20210101": 4}), api)
    assert not series_agrees(Counter({"20200101": 300, "20210101": 8}), api)
    result = validate({1: api}, {1: api})
    assert result["passed"] and result["series_identical_daily"] == 1


def test_release_check_compares_record_totals(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from types import SimpleNamespace

    import httpx

    from switchback.ingest.common import IngestContext
    from switchback.ingest.http import HostPolicy, PoliteClient
    from switchback.ingest.sources.faers_bulk import release_check

    def handler(request: httpx.Request) -> httpx.Response:
        meta = {"last_updated": "2026-10-28", "results": {"total": 30}}
        return httpx.Response(200, json={"meta": meta, "results": []})

    client = PoliteClient(
        cache_dir=tmp_path / "cache",
        policies={"api.fda.gov": HostPolicy(min_interval_s=0.0)},
        sleep=lambda _s: None,
        transport=httpx.MockTransport(handler),
    )
    settings: Any = SimpleNamespace(openfda_api_key=None)
    ctx = IngestContext(settings=settings, http=client, load=False, log=lambda _m: None)
    assert release_check(ctx, [{"records": 10}, {"records": 20}])["aligned"]
    assert not release_check(ctx, [{"records": 10}])["aligned"]
