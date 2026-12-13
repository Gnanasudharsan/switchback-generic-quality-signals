"""Tests for the site JSON export (public aggregates and synthetic demo data only)."""

from __future__ import annotations

import json

import pytest

from switchback.exports import site_data


def test_backtest_export_reads_results_files() -> None:
    payload = site_data.backtest_export()
    primary = json.loads((site_data.RESULTS / "backtest" / "primary.json").read_text())["primary"]
    assert payload["headline"]["decision"] == primary["decision"]
    assert payload["headline"]["composite"]["delta"] == primary["signals"]["Any"]["delta"]
    assert payload["kind"] == "public-data aggregates"
    assert any("not evidence of a quality defect" in c for c in payload["caveats"])
    assert "Post hoc" in payload["posthoc"]["label"]


def test_backtest_export_has_no_firm_level_rows() -> None:
    text = json.dumps(site_data.backtest_export()).lower()
    assert "firm_id" not in text and "firm_name" not in text


def test_signal_lab_export_is_synthetic_and_fictional() -> None:
    payload = site_data.simulation_export("v1")
    site_data.check_export("signal_lab.json", payload)
    assert set(payload["manufacturers"]) <= set(site_data.MANUFACTURERS)
    assert payload["plan_version"] == "v1"


def test_check_export_rejects_a_real_name_in_synthetic_data() -> None:
    payload = site_data.simulation_export("v1")
    payload["manufacturers"] = [*payload["manufacturers"], "Some Real Pharma Inc."]
    with pytest.raises(ValueError, match="non-fictional"):
        site_data.check_export("signal_lab.json", payload)


def test_check_export_requires_caveats() -> None:
    with pytest.raises(ValueError, match="no caveats"):
        site_data.check_export("x.json", {"kind": "public-data aggregates"})


def test_recall_export_alternatives_are_fictional() -> None:
    payload = site_data.recall_export()
    site_data.check_export("recall_demo.json", payload)
    assert payload["outreach"]["status"] == ["pending_human_approval"]


def test_pharmacists_export_cards_come_from_the_service_and_are_labelled() -> None:
    payload = site_data.pharmacists_export()
    site_data.check_export("pharmacists.json", payload)
    assert payload["discovery"]["services"][0]["hook"] == "order-select"
    cards = [card for example in payload["examples"] for card in example["cards"]]
    assert len(cards) == 3
    assert all("synthetic demo" in card["summary"].lower() for card in cards)
    assert all("uuid" not in card for card in cards)
    assert any("not evidence of a quality defect" in card["detail"] for card in cards)
    assert isinstance(payload["sandbox_check"]["pass"], bool)
