"""Check that a prompt's worked example appears in no warning letter, dev or test (R-035.3).

Every probe (the example sentence and each fragment the prompt quotes from it) is normalized
like a quote and searched case-insensitively in all letters of the dev/test split. The prompt
may be frozen only if every probe has zero hits.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pyarrow.parquet as pq

from switchback.extract.warning_letters import load_prompt, normalize
from switchback.provenance import current_provenance, write_results

ROOT = Path(__file__).resolve().parents[2]

PROBES = {
    "v4": [
        "Your firm did not verify that the (b)(4) mixing tank in Building 7 was cleaned between "
        "batches of different lotions (21 CFR 211.67(a)).",
        "did not verify that the (b)(4) mixing tank in Building 7 was cleaned",
        "did not verify that the mixing tank was cleaned",
        "mixing tank in Building 7",
        "between batches of different lotions",
    ],
}


def main(version: str) -> None:
    _, sha = load_prompt(version)
    split = json.loads((ROOT / "results" / "warning_letter_split.json").read_text())["assignment"]
    table = pq.read_table(
        ROOT / "data/staged/fda_warning_letters/letter_text.parquet", columns=["letter_url", "text"]
    ).to_pylist()
    texts = {
        row["letter_url"]: normalize(row["text"]).lower()
        for row in table
        if row["letter_url"] in split
    }
    probes = []
    for probe in PROBES[version]:
        hits = sorted(url for url, text in texts.items() if normalize(probe).lower() in text)
        probes.append({"probe": probe, "hits": len(hits), "letters": hits})
    payload = {
        "prompt_version": version,
        "prompt_sha256": sha,
        "letters_checked": len(texts),
        "letters_checked_by_set": {
            name: sum(1 for url in texts if split[url] == name) for name in ("dev", "test")
        },
        "probes": probes,
        "example_absent_from_all_letters": all(p["hits"] == 0 for p in probes),
    }
    write_results(ROOT / "results" / f"warning_letter_prompt_example_check_{version}.json", payload,
                  current_provenance())  # fmt: skip
    print(json.dumps({k: v for k, v in payload.items() if k != "probes"}, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
