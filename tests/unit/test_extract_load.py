"""Rows for the Phase 4 BigQuery tables (switchback.extract.load)."""

from __future__ import annotations

import pyarrow as pa

from switchback.extract.load import extraction_rows, schemas, truth_rows


def test_rows_fit_explicit_schemas_including_rejected_and_empty() -> None:
    lines = [
        {"letter_url": "a", "letter_issue_date": "2024-01-02", "set": "dev",
         "prompt_version": "v1", "prompt_sha256": "h", "model": "m", "status": "ok",
         "extraction": {"categories": ["other"], "product_types": [], "severity_cues": [],
                        "evidence": [{"category": "other", "quote": "some quoted text"}]},
         "attempts": [{"model_version": "m", "response_id": "r"}]},
        {"letter_url": "b", "letter_issue_date": "2024-01-03", "set": "test",
         "prompt_version": "v1", "prompt_sha256": "h", "model": "m", "status": "rejected",
         "extraction": None, "attempts": [{"model_version": "m", "response_id": "r1"},
                                          {"model_version": "m", "response_id": "r2"}]},
    ]  # fmt: skip
    rows = extraction_rows(lines)
    table = pa.Table.from_pylist(rows, schema=schemas()["letter_extractions"])
    assert table.num_rows == 2
    assert rows[1]["categories"] == [] and rows[1]["n_attempts"] == 2
    assert rows[1]["response_id"] == "r2"


def test_truth_rows() -> None:
    rows = truth_rows([{"letter_url": "x", "text": "failed (21 CFR 211.192)."},
                       {"letter_url": "y", "text": "no citation"}])  # fmt: skip
    table = pa.Table.from_pylist(rows, schema=schemas()["letter_cfr_truth"])
    assert table.column("has_ground_truth").to_pylist() == [True, False]
    assert rows[0]["categories"] == ["quality_unit_oversight"]
