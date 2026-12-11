"""Compare the dev prompt-iteration rounds under both matching rules (D-021, R-036).

Rounds 1-2 ran with matching v2 (exact after normalization) and round 3 with matching v3
(``quote_in_letter``: first-character case and one trailing . , ; : ignored). For a
like-for-like comparison, every round's FIRST-attempt cached response is re-checked under both
rules. Only cache reads: a missing cache entry raises instead of calling the model. Retries are
not re-simulated, because a retry's request depends on the rule that judged the first attempt.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq
from pydantic import ValidationError

from switchback.extract.evaluate import DEV_SCORING_EXCLUSIONS
from switchback.extract.llm import LLM_CACHE_DIR, request_key
from switchback.extract.run import MODEL, ollama_client, output_paths
from switchback.extract.warning_letters import (
    RESPONSE_SCHEMA,
    Extraction,
    load_prompt,
    normalize,
    quote_in_letter,
    wrap_letter,
)
from switchback.provenance import current_provenance, write_results

ROOT = Path(__file__).resolve().parents[2]
ROUNDS = {"round 1": "v2", "round 2": "v3", "round 3": "v4"}


def accepted(data: dict[str, Any], letter_text: str, rule: str) -> bool:
    """Whether a first-attempt response passes the schema, coverage and quote checks."""
    try:
        extraction = Extraction.model_validate(data)
    except ValidationError:
        return False
    letter = normalize(letter_text)
    for item in extraction.evidence:
        exact = normalize(item.quote) in letter
        if not (exact if rule == "v2" else quote_in_letter(item.quote, letter)):
            return False
    supported = {item.category for item in extraction.evidence}
    return set(extraction.categories) == supported


def main() -> None:
    client = ollama_client(print)
    texts = {r["letter_url"]: r["text"] for r in pq.read_table(
        ROOT / "data/staged/fda_warning_letters/letter_text.parquet",
        columns=["letter_url", "text"]).to_pylist()}  # fmt: skip
    rounds: dict[str, Any] = {}
    for name, version in ROUNDS.items():
        prompt, sha = load_prompt(version)
        jsonl, _, _ = output_paths(version, "dev", MODEL)
        rows = [json.loads(x) for x in jsonl.read_text().splitlines() if x]
        first_rejected = {"v2": [], "v3": []}
        for row in rows:
            raw = texts[row["letter_url"]]
            payload = client._payload(prompt, wrap_letter(raw), RESPONSE_SCHEMA)
            key = request_key({"digest": client.digest, **payload})
            data = json.loads((LLM_CACHE_DIR / key[:2] / f"{key}.json").read_text())["data"]
            for rule in ("v2", "v3"):
                if not accepted(data, raw, rule):
                    first_rejected[rule].append(row["letter_url"])
        excluded = set(DEV_SCORING_EXCLUSIONS)
        rounds[name] = {
            "prompt_version": version,
            "prompt_sha256": sha,
            "letters": len(rows),
            "as_run_rejected_after_retry": sum(r["status"] == "rejected" for r in rows),
            "as_run_matching_version": sorted({r["normalization_version"] for r in rows}),
            "first_attempt_rejected": {
                f"matching_{rule}": {
                    "all_letters": len(urls),
                    "without_excluded_letter": len([u for u in urls if u not in excluded]),
                }
                for rule, urls in first_rejected.items()
            },
            "letters_without_excluded": len([r for r in rows if r["letter_url"] not in excluded]),
        }
    payload_out = {"scope": "dev set only, first 15 letters, " + MODEL, "rounds": rounds}
    write_results(ROOT / "results" / "warning_letter_dev_round_comparison.json", payload_out,
                  current_provenance())  # fmt: skip
    print(json.dumps(rounds, indent=2))


if __name__ == "__main__":
    main()
