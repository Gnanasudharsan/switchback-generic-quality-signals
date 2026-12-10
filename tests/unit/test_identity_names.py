"""Firm-name normalization rules (switchback.identity.names)."""

from __future__ import annotations

import pytest

from switchback.identity.names import block_key, compact_key, name_key


@pytest.mark.parametrize(
    ("raw", "key"),
    [
        ("NorthStar Rx LLC", "NORTHSTAR RX"),
        ("Northstar Rx LLC", "NORTHSTAR RX"),
        ("NORTHSTAR RX LLC", "NORTHSTAR RX"),
        ("Dr. Reddy's Laboratories Inc.", "DR REDDYS LABORATORIES"),
        ("Dr. Reddys Laboratories Inc", "DR REDDYS LABORATORIES"),
        ("Exelan Pharmaceuticals, Inc.", "EXELAN PHARMACEUTICALS"),
        ("Chartwell RX, LLC.", "CHARTWELL RX"),
        ("Johnson & Johnson", "JOHNSON AND JOHNSON"),
        ("The Harvard Drug Group, L.L.C.", "HARVARD DRUG GROUP"),
        ("Laboratorios Example, S.A. de C.V.", "LABORATORIOS EXAMPLE"),
        ("Zydus Pharmaceuticals (USA) Inc.", "ZYDUS PHARMACEUTICALS USA"),
        ("Aurobindo Pharma Limited", "AUROBINDO PHARMA"),
        ("Cipla USA Inc.,", "CIPLA USA"),
        ("INC", "INC"),  # a name is never reduced to nothing
        ("", ""),
        (None, ""),
    ],
)
def test_name_key(raw: str | None, key: str) -> None:
    assert name_key(raw) == key


def test_compact_key_ignores_spacing() -> None:
    assert compact_key("North Star Rx LLC") == compact_key("NorthStar Rx LLC") == "NORTHSTARRX"
    assert compact_key("NorthStar RxLLC") == "NORTHSTARRXLLC"  # glued suffix is left to fuzzy


def test_usa_is_kept_to_separate_parent_and_subsidiary() -> None:
    assert name_key("Teva Pharmaceuticals USA, Inc.") != name_key("Teva Pharmaceuticals Ltd.")


def test_block_key_is_first_word() -> None:
    assert block_key(name_key("Walgreens Co.")) == "WALGREENS"
    assert block_key("") == ""
