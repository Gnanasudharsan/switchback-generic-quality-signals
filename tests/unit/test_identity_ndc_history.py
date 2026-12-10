"""RxNav NDC history parsing and validation (switchback.identity.ndc_history)."""

from __future__ import annotations

import datetime as dt

from switchback.identity.ndc_history import cited_queries, history_status, property_rows, validate


def _payload(*entries: tuple[str, str, str]) -> dict:
    return {"ndcPropertyList": {"ndcProperty": [
        {"ndcItem": ndc, "ndc9": ndc[:9], "rxcui": "1", "source": "FDA",
         "propertyConceptList": {"propertyConcept": [
             {"propName": "MARKETING_CATEGORY", "propValue": category},
             {"propName": category.split()[0], "propValue": app},
         ]}}
        for ndc, category, app in entries
    ]}}  # fmt: skip


def test_property_rows_read_category_and_application() -> None:
    rows = property_rows("00093777205", _payload(("00093777205", "ANDA", "ANDA074949")))
    assert rows[0]["marketing_category"] == "ANDA"
    assert rows[0]["application_numbers"] == ["ANDA074949"]
    assert property_rows("x", {}) == []


def test_history_status_flags_conflicts() -> None:
    anda = {"marketing_category": "ANDA"}
    nda = {"marketing_category": "NDA"}
    assert history_status([anda, anda]) == "anda"
    assert history_status([nda]) == "not_anda"
    assert history_status([anda, nda]) == "conflict"
    assert history_status([{"marketing_category": None}]) == "unknown"


def test_validate_counts_agreement_on_ndcs_in_both() -> None:
    entries = [("1", "ANDA", "ANDA1"), ("2", "NDA", "NDA2"), ("3", "ANDA", "ANDA3"),
               ("4", "ANDA", "ANDA4")]  # fmt: skip
    rows = property_rows("q", _payload(*entries))
    result = validate(rows, {"1": "ANDA", "2": "NDA", "3": "NDA"})  # 4 not in directory
    assert result["ndcs_in_both_with_known_history"] == 3
    assert result["agreeing"] == 2
    assert result["passes"] is False


def test_cited_queries_keep_index_period_class_i_ii_drugs() -> None:
    base = {"product_type": "Drugs", "classification": "Class II",
            "recall_initiation_date": dt.date(2016, 5, 1), "openfda_package_ndc": [],
            "openfda_product_ndc": []}  # fmt: skip
    records = [
        {**base, "ndcs_in_text": ["0093-7772-05", "0093-7772"]},
        {**base, "ndcs_in_text": ["1111-2222-33"], "classification": "Class III"},
        {**base, "ndcs_in_text": ["5555-6666-77"], "recall_initiation_date": dt.date(2013, 1, 1)},
    ]
    assert cited_queries(records) == ["00093777205", "0093-7772"]
