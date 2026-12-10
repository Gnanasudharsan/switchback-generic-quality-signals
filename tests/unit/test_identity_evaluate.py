"""Evaluation metrics (switchback.identity.evaluate) on hand-checked toy clusterings."""

from __future__ import annotations

import random

import pytest

from switchback.identity.evaluate import (
    bootstrap_ci,
    join_same_characters,
    metrics,
    per_firm_terms,
    same_characters,
)


def test_pairwise_and_bcubed_by_hand() -> None:
    # Truth: {a,b,c} {d}. Prediction: {a,b} {c,d}.
    truth = [0, 0, 0, 1]
    pred = ["x", "x", "y", "y"]
    m = metrics(per_firm_terms(truth, pred))
    # True pairs ab ac bc = 3; predicted pairs ab cd = 2; TP = ab = 1.
    assert m["pairwise_precision"] == pytest.approx(1 / 2)
    assert m["pairwise_recall"] == pytest.approx(1 / 3)
    # B-cubed precision: a 2/2, b 2/2, c 1/2, d 1/2 -> 3/4. Recall: a 2/3, b 2/3, c 1/3, d 1.
    assert m["bcubed_precision"] == pytest.approx(3 / 4)
    assert m["bcubed_recall"] == pytest.approx((2 / 3 + 2 / 3 + 1 / 3 + 1) / 4)


def test_perfect_prediction_has_tight_interval() -> None:
    truth = [i // 3 for i in range(30)]
    pred = [str(t) for t in truth]
    ci = bootstrap_ci(per_firm_terms(truth, pred), random.Random(1))
    assert ci["pairwise_precision"] == [1.0, 1.0]
    assert ci["bcubed_recall"] == [1.0, 1.0]


def test_same_characters_keeps_legal_forms() -> None:
    assert same_characters("Air Products & Chemicals, Inc.") == same_characters(
        "AIR PRODUCTS AND CHEMICALS INC"
    )
    assert same_characters("Avanthi, Inc.") != same_characters("Avanthi, LLC")


def test_join_same_characters() -> None:
    names = ["Acme, Inc.", "ACME INC", "Beta LLC"]
    joined = join_same_characters(names, [0, 1, 2])
    assert joined[0] == joined[1] != joined[2]
