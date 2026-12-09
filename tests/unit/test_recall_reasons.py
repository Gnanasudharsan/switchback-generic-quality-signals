"""Appendix A recall-reason rules (protocol-v1), one case per category plus edge cases."""

from __future__ import annotations

import pytest

from switchback.ingest.recall_reasons import (
    CATEGORY_ORDER,
    LABELING,
    categorize,
    labeling_only,
    primary_category,
)


@pytest.mark.parametrize(
    ("reason", "category"),
    [
        ("CGMP Deviations: presence of N-nitrosodimethylamine (NDMA)", "nitrosamine impurity"),
        ("Failed impurities/degradation specifications", "other impurity / degradant"),
        ("Unknown peak observed during stability testing", "other impurity / degradant"),
        ("Failed Dissolution Specifications", "dissolution"),
        ("Subpotent drug", "potency"),
        ("Out of specification result for assay", "potency"),
        ("Failed tablet/capsule specifications: content uniformity", "content uniformity"),
        ("Presence of Foreign Tablets/Capsules", "contamination"),
        ("Microbial contamination of non-sterile products", "contamination"),
        ("Chipped and broken tablets", "physical defect"),
        ("Tablet thickness out of specification", "physical defect"),
        ("cGMP deviations", "CGMP / manufacturing"),
        ("Product mix-up: wrong tablet in bottle", "mix-up / wrong product"),
        ("Product mixup", "mix-up / wrong product"),
        ("Labeling: Incorrect expiration date", LABELING),
    ],
)
def test_each_category_matches(reason: str, category: str) -> None:
    assert category in categorize(reason)


def test_case_insensitive() -> None:
    assert categorize("FAILED DISSOLUTION") == ["dissolution"]


def test_no_match_is_other() -> None:
    assert categorize("Lack of Assurance of Sterility") == ["other"]
    assert categorize(None) == ["other"]


def test_primary_is_first_in_table_order() -> None:
    categories = categorize("Labeling mix-up; NDMA impurity above limits")
    assert categories[0] == "nitrosamine impurity"
    assert primary_category(categories) == "nitrosamine impurity"
    assert categories == sorted(categories, key=CATEGORY_ORDER.index)


def test_labeling_only_exclusion() -> None:
    assert labeling_only(categorize("Labeling: Missing lot number"))
    assert not labeling_only(categorize("Mislabeled: foreign tablet found"))
