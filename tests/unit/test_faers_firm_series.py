"""Planning of the D-015 firm-level FAERS series (switchback.identity.faers_firm_series)."""

from __future__ import annotations

from switchback.identity.faers_firm_series import firm_query, plan_firm_series
from switchback.ingest.sources.faers import UNIQUE_VARIANTS, build_query

CHANGED = {"ingredient_rxcui": "1", "ingredient_name": "x", "substances": ["X"],
           "firm_id": "F1", "exact_names": ["NorthStar Rx LLC"],
           "variant_names": ["Northstar Rx LLC"], "other_exact_names": ["Acme Inc"],
           "other_variant_names": ["ACME INC"]}  # fmt: skip
UNCHANGED = {**CHANGED, "firm_id": "F2", "exact_names": ["Beta LLC"], "variant_names": [],
             "other_variant_names": []}  # fmt: skip


def test_firm_query_includes_all_spellings_and_excludes_other_firms() -> None:
    query = firm_query(CHANGED, "quality")
    assert query.startswith(build_query(["X"], "quality"))
    include, exclude = query.split(" AND NOT ")
    assert '"NorthStar Rx LLC" OR "Northstar Rx LLC"' in include
    assert '"Acme Inc" OR "ACME INC"' in exclude


def test_firm_query_equals_per_name_query_when_nothing_changes() -> None:
    per_name = build_query(["X"], "all", "Beta LLC", ["Acme Inc"])
    assert firm_query(UNCHANGED, "all") == per_name


def test_plan_reuses_name_series_only_when_unchanged() -> None:
    name_series = {("1", "Beta LLC", v): 100 + i for i, v in enumerate(UNIQUE_VARIANTS)}
    planned = plan_firm_series([CHANGED, UNCHANGED], name_series)
    assert [p["firm_series_id"] for p in planned] == list(range(1, 13))
    queried = [p for p in planned if p["firm_id"] == "F1"]
    reused = [p for p in planned if p["firm_id"] == "F2"]
    assert all(p["method"] == "api" and p["name_series_id"] is None for p in queried)
    assert [p["name_series_id"] for p in reused] == [100, 101, 102, 103, 104, 105]
    assert all(p["search"] is None for p in reused)
    assert queried[0]["n_other_names_excluded"] == 2


def test_agreement_compares_all_variant_totals_with_measurement() -> None:
    from switchback.identity.faers_firm_series import agreement_with_measurement

    series = [
        {"firm_series_id": 1, "ingredient_rxcui": "1", "firm_id": "F1", "variant": "all",
         "status": "ok"},
        {"firm_series_id": 2, "ingredient_rxcui": "1", "firm_id": "F1", "variant": "quality",
         "status": "ok"},
        {"firm_series_id": 3, "ingredient_rxcui": "1", "firm_id": "F3", "variant": "all",
         "status": "no_matches"},
    ]  # fmt: skip
    daily = [{"firm_series_id": 1, "reports": 4}, {"firm_series_id": 1, "reports": 6},
             {"firm_series_id": 2, "reports": 99}]  # fmt: skip
    measured = [
        {"ingredient_rxcui": "1", "firm_id": "F1", "firm_level_status": "ok", "firm_level": 10},
        {"ingredient_rxcui": "1", "firm_id": "F3", "firm_level_status": "ok", "firm_level": 1},
    ]
    result = agreement_with_measurement(series, daily, measured)
    assert (result["compared"], result["mismatched"]) == (2, 1)
    assert result["examples"][0]["firm_id"] == "F3"
