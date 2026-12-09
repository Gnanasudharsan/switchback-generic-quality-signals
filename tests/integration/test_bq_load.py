"""Load a fixture into a scratch BigQuery dataset, check it, and drop the dataset.

Run with ``uv run pytest -m integration``. Uses the sandbox project from the keys file and
Application Default Credentials. The scratch dataset name is random and is always deleted,
including on failure; nothing else in the project is touched.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest

from switchback.config import load_settings
from switchback.ingest import bq
from switchback.ingest.sources.openfda_bulk import RecallRecord, recall_row
from switchback.ingest.validate import validate_and_stage

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


@pytest.mark.integration
def test_fixture_round_trip_through_scratch_dataset(tmp_path: Path) -> None:
    settings = load_settings()
    if settings.gcp_project_id is None:
        pytest.skip("GCP_PROJECT_ID not set")
    records = json.loads((FIXTURES / "openfda_enforcement_sample.json").read_text())["results"]
    stage = validate_and_stage(
        "it", "enforcement", RecallRecord, [recall_row(r) for r in records], tmp_path, tmp_path
    )
    client = bq.client_for(settings)
    dataset = f"sb_it_{uuid.uuid4().hex[:10]}"
    try:
        bq.ensure_dataset(client, dataset, "Switchback integration test (deleted after run)")
        result = bq.load_parquet(client, stage.staged_path, dataset, "enforcement")
        assert result["rows"] == 2
        table = client.get_table(result["table_id"])
        modes = {field.name: field.mode for field in table.schema}
        assert modes["reason_categories"] == "REPEATED"
        assert {f.name: f.field_type for f in table.schema}["recall_initiation_date"] == "DATE"
    finally:
        client.delete_dataset(dataset, delete_contents=True, not_found_ok=True)
    assert dataset not in {d.dataset_id for d in client.list_datasets()}
