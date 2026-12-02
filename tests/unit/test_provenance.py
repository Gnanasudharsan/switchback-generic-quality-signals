"""Results files carry provenance."""

import json
from pathlib import Path

from switchback.provenance import current_provenance, write_results


def test_write_results_includes_provenance(tmp_path: Path) -> None:
    out = tmp_path / "nested" / "result.json"
    write_results(out, {"value": 1}, current_provenance(seeds={"main": 7}))
    document = json.loads(out.read_text())
    assert document["value"] == 1
    assert document["provenance"]["seeds"] == {"main": 7}
    assert "generated_at_utc" in document["provenance"]
