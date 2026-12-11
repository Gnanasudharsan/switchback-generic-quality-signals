"""Why quotes failed the verbatim check on the dev set (R-033; dev letters only).

For every rejected dev letter, each attempt's cached response is found by recomputing its exact
request key; every quote that is not in the letter (after the extractor's normalization) is
shown next to the closest letter passage and tagged by fixed rules, checked in this order:

* ``hallucinated``: under 60% of the quote matches the closest passage.
* ``ellipsis``: the quote contains "..." or "…".
* ``space_before_punctuation``: matches once spaces before , . ; : ) ] and between ")" and "-"
  are removed on both sides (the letter text has such spaces after redaction marks "(b)(4) ,").
* ``unicode_quotes_dashes``: matches after NFKC and smart quotes/dashes to ASCII on both sides.
* ``hyphenated_line_break``: matches after rejoining "-" + line break on both sides.
* ``capitalization``: matches if only the first character's case is ignored.
* ``ending_edited``: the quote minus its final punctuation is in the letter (a period was added
  where the letter continues, e.g. before a "(21 CFR …)" citation).
* ``omitted_or_changed_words``: anything else.
"""

from __future__ import annotations

import difflib
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from switchback.extract.llm import LLM_CACHE_DIR, request_key
from switchback.extract.run import MODEL, ollama_client, output_paths
from switchback.extract.warning_letters import (
    RESPONSE_SCHEMA,
    Extraction,
    load_prompt,
    normalize,
    quote_in_letter,
    retry_note,
    wrap_letter,
)
from switchback.provenance import current_provenance, write_results

ROOT = Path(__file__).resolve().parents[2]
ASCII = str.maketrans(
    {chr(0x2018): "'", chr(0x2019): "'", chr(0x201C): '"', chr(0x201D): '"',
     chr(0x2013): "-", chr(0x2014): "-", chr(0x2212): "-"}
)  # fmt: skip


def _space_punct(s: str) -> str:
    s = re.sub(r"\s+([,.;:)\]])", r"\1", s)
    return re.sub(r"\)\s+-", ")-", s)


def classify(quote: str, letter: str) -> str:
    q, t = normalize(quote), normalize(letter)
    sm = difflib.SequenceMatcher(None, t, q, autojunk=False)
    block = max(sm.get_matching_blocks(), key=lambda b: b.size)
    start = max(0, block.a - block.b)
    similarity = difflib.SequenceMatcher(None, q, t[start : start + len(q)], autojunk=False).ratio()
    if similarity < 0.6:
        return "hallucinated"
    if "..." in q or "…" in q:
        return "ellipsis"
    if _space_punct(q) in _space_punct(t):
        return "space_before_punctuation"
    if unicodedata.normalize("NFKC", q).translate(ASCII) in unicodedata.normalize(
        "NFKC", t
    ).translate(ASCII):
        return "unicode_quotes_dashes"
    rejoin = lambda s: normalize(re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", s))  # noqa: E731
    if rejoin(quote) in rejoin(letter):
        return "hyphenated_line_break"
    if q[:1].swapcase() + q[1:] in t:
        return "capitalization"
    if q.rstrip(".,;:") in t:
        return "ending_edited"
    return "omitted_or_changed_words"


def retry_content(version: str, raw: str, data: dict[str, Any], issues: list[str]) -> str:
    """The second-attempt user turn exactly as the extractor built it for this prompt version."""
    if version == "v1":  # v1 ran before D-021 changed the retry note
        return (wrap_letter(raw) + "\n\nYour previous answer was rejected for these "
                "reasons; answer again and fix them (quotes must be copied exactly from "
                "the letter):\n- " + "\n- ".join(issues[:10]))  # fmt: skip
    try:
        extraction: Extraction | None = Extraction.model_validate(data)
    except ValueError:
        extraction = None
    return wrap_letter(raw) + "\n\n" + retry_note(extraction, issues, raw)


def main(version: str = "v1") -> None:
    client = ollama_client(print)
    prompt, _ = load_prompt(version)
    jsonl, _, _ = output_paths(version, "dev", MODEL)
    rows = [json.loads(x) for x in jsonl.read_text().splitlines() if x]
    texts = {r["letter_url"]: r["text"] for r in pq.read_table(
        ROOT / "data/staged/fda_warning_letters/letter_text.parquet",
        columns=["letter_url", "text"]).to_pylist()}  # fmt: skip
    failures: list[dict[str, Any]] = []
    for row in rows:
        if row["status"] != "rejected":
            continue
        raw = texts[row["letter_url"]]
        content = wrap_letter(raw)
        for attempt in row["attempts"]:
            key = request_key({"digest": client.digest,
                               **client._payload(prompt, content, RESPONSE_SCHEMA)})  # fmt: skip
            data = json.loads((LLM_CACHE_DIR / key[:2] / f"{key}.json").read_text())["data"]
            for item in data.get("evidence", []):
                quote = item.get("quote", "")
                if quote_in_letter(quote, normalize(raw)):
                    continue
                t, q = normalize(raw), normalize(quote)
                sm = difflib.SequenceMatcher(None, t, q, autojunk=False)
                block = max(sm.get_matching_blocks(), key=lambda b: b.size)
                start = max(0, block.a - block.b)
                failures.append({
                    "letter_url": row["letter_url"], "attempt": attempt["attempt"],
                    "category": item.get("category"), "quote": quote,
                    "closest_passage": t[start:start + len(q) + 20], "cause": classify(quote, raw),
                })  # fmt: skip
            content = retry_content(version, raw, data, attempt["problems"])
    causes: dict[str, int] = {}
    for f in failures:
        causes[f["cause"]] = causes.get(f["cause"], 0) + 1
    payload = {
        "scope": f"dev set only, prompt {version}, " + MODEL,
        "letters_done": len(rows),
        "letters_rejected": sum(r["status"] == "rejected" for r in rows),
        "failed_quotes": len(failures),
        "causes": dict(sorted(causes.items(), key=lambda kv: -kv[1])),
        "failures": failures,
    }
    suffix = "" if version == "v1" else f"_{version}"
    write_results(ROOT / "results" / f"warning_letter_dev_quote_failures{suffix}.json", payload,
                  current_provenance())  # fmt: skip
    print(json.dumps({k: v for k, v in payload.items() if k != "failures"}, indent=2))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "v1")
