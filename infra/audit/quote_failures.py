"""Why quotes failed the verbatim check on the dev set (R-033; dev letters only).

Thin wrapper over ``switchback.extract.quote_audit`` (fixed audit rules, cached responses only).
Usage: ``uv run python infra/audit/quote_failures.py v4``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pyarrow.parquet as pq

from switchback.extract.quote_audit import find_failures, summarize_failures
from switchback.extract.run import MODEL, ollama_client, output_paths
from switchback.provenance import current_provenance, write_results

ROOT = Path(__file__).resolve().parents[2]


def main(version: str = "v1") -> None:
    client = ollama_client(print)
    jsonl, _, _ = output_paths(version, "dev", MODEL)
    rows = [json.loads(x) for x in jsonl.read_text().splitlines() if x]
    texts = {r["letter_url"]: r["text"] for r in pq.read_table(
        ROOT / "data/staged/fda_warning_letters/letter_text.parquet",
        columns=["letter_url", "text"]).to_pylist()}  # fmt: skip
    rejected = [r for r in rows if r["status"] == "rejected"]
    failures = find_failures(rejected, version, texts, client)
    summary = summarize_failures(failures)
    payload = {
        "scope": f"dev set only, prompt {version}, " + MODEL,
        "letters_done": len(rows),
        "letters_rejected": len(rejected),
        "failed_quotes": summary["failed_quotes"],
        "causes": summary["failed_quotes_by_type"],
        "failures": failures,
    }
    suffix = "" if version == "v1" else f"_{version}"
    write_results(ROOT / "results" / f"warning_letter_dev_quote_failures{suffix}.json", payload,
                  current_provenance())  # fmt: skip
    print(json.dumps({k: v for k, v in payload.items() if k != "failures"}, indent=2))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "v1")
