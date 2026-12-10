"""Planning of the R-016.2 variant measurement (switchback.identity.variants)."""

from __future__ import annotations

from switchback.identity.variants import changes, plan, summarize


def test_plan_groups_spellings_by_firm() -> None:
    scope = [{"ingredient_rxcui": "1", "ingredient_name": "x", "substance_names": ["X"],
              "manufacturer_names": ["NorthStar Rx LLC", "Acme Inc", "Beta LLC"]}]  # fmt: skip
    observed = [
        {"ingredient_rxcui": "1", "manufacturer_name": "Northstar Rx LLC"},  # variant of F1
        {"ingredient_rxcui": "1", "manufacturer_name": "Gamma Co"},  # maker of another drug
        {"ingredient_rxcui": "2", "manufacturer_name": "ACME INC"},  # seen only under drug 2
    ]
    firm_of = {"NorthStar Rx LLC": "F1", "Northstar Rx LLC": "F1", "Acme Inc": "F2",
               "ACME INC": "F2", "Beta LLC": "F3", "Gamma Co": "F9"}  # fmt: skip
    jobs = {j["firm_id"]: j for j in plan(scope, observed, firm_of)}
    assert set(jobs) == {"F1", "F2", "F3"}  # Gamma makes no current product of x
    assert jobs["F1"]["variant_names"] == ["Northstar Rx LLC"]
    assert jobs["F2"]["variant_names"] == ["ACME INC"]  # pooled across ingredients
    assert jobs["F2"]["other_variant_names"] == ["Northstar Rx LLC"]
    assert jobs["F2"]["other_exact_names"] == ["Beta LLC", "NorthStar Rx LLC"]
    assert all(changes(j) for j in jobs.values())


def test_single_name_firm_without_variants_is_unchanged() -> None:
    job = {"exact_names": ["A"], "variant_names": [], "other_variant_names": []}
    assert not changes(job)
    assert changes({**job, "exact_names": ["A", "A2"]})


def test_summary_counts_changes_and_too_long() -> None:
    base = {"ingredient_name": "x", "firm_id": "F", "variant_names": [], "n_variant_names": 0,
            "variant_only": 0, "not_excluded": 0}  # fmt: skip
    rows = [
        {**base, "current": 100, "firm_level": 100},
        {**base, "current": 100, "firm_level": 130, "variant_only": 30},
        {**base, "current": 2, "firm_level": 3},
        {**base, "current": 50, "firm_level": None},
    ]
    s = summarize(rows)
    assert s["pairs_measured"] == 3 and s["pairs_query_too_long"] == 1
    assert s["pairs_changed"] == 2 and s["pairs_changed_10pct_and_5_reports"] == 1
