"""Load warning-letter extractions and their CFR ground truth to BigQuery (Phase 4).

Two tables in ``raw_fda``, each replaced in full by a batch load job (sandbox rules: no DML):

* ``letter_extractions``: one row per letter of the frozen prompt version (dev and test sets):
  status, model and version, prompt hash, categories, product types, severity cues, and the
  evidence quotes as a repeated record.
* ``letter_cfr_truth``: one row per in-scope letter: charge citations and ground-truth
  categories from ``switchback/extract/cfr.py`` (no model involved).

Only the frozen prompt's output is loaded, so the warehouse never mixes prompt versions.
"""

from __future__ import annotations

import json
from typing import Any

from switchback.extract.cfr import letter_truth
from switchback.extract.run import FREEZE_FILE, output_paths
from switchback.ingest.common import IngestContext
from switchback.ingest.paths import STAGED_DIR

DATASET = "raw_fda"


def extraction_rows(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flat rows for ``letter_extractions`` from runner output lines."""
    rows = []
    for line in lines:
        extraction = line.get("extraction") or {}
        last = line["attempts"][-1] if line["attempts"] else {}
        rows.append(
            {
                "letter_url": line["letter_url"],
                "letter_issue_date": line["letter_issue_date"],
                "split_set": line["set"],
                "prompt_version": line["prompt_version"],
                "prompt_sha256": line["prompt_sha256"],
                "model": line["model"],
                "model_version": last.get("model_version"),
                "response_id": last.get("response_id"),
                "n_attempts": len(line["attempts"]),
                "status": line["status"],
                "categories": sorted(extraction.get("categories") or []),
                "product_types": sorted(extraction.get("product_types") or []),
                "severity_cues": sorted(extraction.get("severity_cues") or []),
                "evidence": [
                    {"category": e["category"], "quote": e["quote"]}
                    for e in extraction.get("evidence") or []
                ],
            }
        )
    return rows


def truth_rows(letters: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rows for ``letter_cfr_truth``: charge citations and categories per letter."""
    rows = []
    for letter in letters:
        truth = letter_truth(letter["text"])
        rows.append(
            {
                "letter_url": letter["letter_url"],
                "charge_sections": list(truth.charge_sections),
                "categories": sorted(truth.categories),
                "ambiguous_only_categories": sorted(truth.ambiguous_only),
                "alternative_categories": sorted(truth.alternatives),
                "has_ground_truth": bool(truth.categories),
            }
        )
    return rows


def schemas() -> dict[str, Any]:
    """Explicit Parquet schemas (empty lists would otherwise have no element type)."""
    import pyarrow as pa

    strings = pa.list_(pa.string())
    evidence = pa.list_(pa.struct([("category", pa.string()), ("quote", pa.string())]))
    return {
        "letter_extractions": pa.schema(
            [
                ("letter_url", pa.string()),
                ("letter_issue_date", pa.string()),
                ("split_set", pa.string()),
                ("prompt_version", pa.string()),
                ("prompt_sha256", pa.string()),
                ("model", pa.string()),
                ("model_version", pa.string()),
                ("response_id", pa.string()),
                ("n_attempts", pa.int64()),
                ("status", pa.string()),
                ("categories", strings),
                ("product_types", strings),
                ("severity_cues", strings),
                ("evidence", evidence),
            ]
        ),
        "letter_cfr_truth": pa.schema(
            [
                ("letter_url", pa.string()),
                ("charge_sections", strings),
                ("categories", strings),
                ("ambiguous_only_categories", strings),
                ("alternative_categories", strings),
                ("has_ground_truth", pa.bool_()),
            ]
        ),
    }


def load(ctx: IngestContext) -> dict[str, int]:
    """Write both tables as Parquet under ``data/staged/extract`` and batch-load them."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    from switchback.ingest import bq

    version = json.loads(FREEZE_FILE.read_text())["prompt_version"]
    lines: list[dict[str, Any]] = []
    for set_name in ("dev", "test"):
        jsonl, _, _ = output_paths(version, set_name)
        if jsonl.exists():
            lines += [json.loads(x) for x in jsonl.read_text().splitlines() if x]
    letters = pq.read_table(STAGED_DIR / "fda_warning_letters" / "letter_text.parquet",
                            columns=["letter_url", "text"]).to_pylist()  # fmt: skip
    tables = {
        "letter_extractions": (extraction_rows(lines),
                               "Phase 4 LLM extractions (frozen prompt), ADR 0006"),
        "letter_cfr_truth": (truth_rows(letters),
                             "Phase 4 ground truth: charge citations and categories"),
    }  # fmt: skip
    loaded: dict[str, int] = {}
    for name, (rows, description) in tables.items():
        path = STAGED_DIR / "extract" / f"{name}.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.Table.from_pylist(rows, schema=schemas()[name]), path)
        if ctx.load:
            result = bq.load_parquet(ctx.bigquery(), path, DATASET, name, description)
            ctx.log(f"  loaded {result['table_id']}: {result['rows']} rows")
        loaded[name] = len(rows)
    return loaded
