"""Why evidence quotes failed verification: fixed audit rules over cached responses (D-021).

For every letter with a failed quote on any attempt, each attempt's cached response is found by
recomputing its exact request key (cache reads only; a missing entry raises, the model is never
called). Each failed quote is shown next to the closest letter passage and tagged by fixed rules,
checked in this order:

* ``hallucinated``: under 60% of the quote matches the closest passage.
* ``ellipsis``: the quote contains "..." or "…".
* ``space_before_punctuation``: matches once spaces before , . ; : ) ] and between ")" and "-"
  are removed on both sides (redaction marks leave "(b)(4) ," in the page text).
* ``unicode_quotes_dashes``: matches after NFKC and smart quotes/dashes to ASCII on both sides.
* ``hyphenated_line_break``: matches after rejoining "-" + line break on both sides.
* ``capitalization``: matches if only the first character's case is ignored.
* ``ending_edited``: the quote minus its final punctuation is in the letter.
* ``omitted_or_changed_words``: anything else.

Under normalization v2 and matching v3 the middle five rules can no longer cause a rejection on
their own; they stay so that earlier prompt versions are classified the same way.
"""

from __future__ import annotations

import difflib
import json
import re
import unicodedata
from collections import Counter
from typing import Any

from pydantic import ValidationError

from switchback.extract.llm import LLM_CACHE_DIR, OllamaClient, request_key
from switchback.extract.warning_letters import (
    RESPONSE_SCHEMA,
    Extraction,
    load_prompt,
    normalize,
    quote_in_letter,
    retry_note,
    wrap_letter,
)

ASCII = str.maketrans(
    {chr(0x2018): "'", chr(0x2019): "'", chr(0x201C): '"', chr(0x201D): '"',
     chr(0x2013): "-", chr(0x2014): "-", chr(0x2212): "-"}
)  # fmt: skip


def _space_punct(s: str) -> str:
    s = re.sub(r"\s+([,.;:)\]])", r"\1", s)
    return re.sub(r"\)\s+-", ")-", s)


def _rejoin(s: str) -> str:
    return normalize(re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", s))


def closest_passage(quote: str, letter: str) -> tuple[str, float]:
    """(closest passage of the normalized letter, similarity ratio to the normalized quote)."""
    q, t = normalize(quote), normalize(letter)
    matcher = difflib.SequenceMatcher(None, t, q, autojunk=False)
    block = max(matcher.get_matching_blocks(), key=lambda b: b.size)
    start = max(0, block.a - block.b)
    passage = t[start : start + len(q)]
    return passage, difflib.SequenceMatcher(None, q, passage, autojunk=False).ratio()


def classify(quote: str, letter: str) -> str:
    """The failure type of one quote that is not in the letter (fixed rules, see module doc)."""
    q, t = normalize(quote), normalize(letter)
    if closest_passage(quote, letter)[1] < 0.6:
        return "hallucinated"
    if "..." in q or "…" in q:
        return "ellipsis"
    if _space_punct(q) in _space_punct(t):
        return "space_before_punctuation"
    nfkc = unicodedata.normalize("NFKC", q).translate(ASCII)
    if nfkc in unicodedata.normalize("NFKC", t).translate(ASCII):
        return "unicode_quotes_dashes"
    if _rejoin(quote) in _rejoin(letter):
        return "hyphenated_line_break"
    if q[:1].swapcase() + q[1:] in t:
        return "capitalization"
    if q.rstrip(".,;:") in t:
        return "ending_edited"
    return "omitted_or_changed_words"


def quote_passes(quote: str, letter: str, matching_version: int) -> bool:
    """Whether a quote passed the rule its run used (2: exact after normalize; 3: plus ends)."""
    if matching_version >= 3:
        return quote_in_letter(quote, normalize(letter))
    return normalize(quote) in normalize(letter)


def retry_content(version: str, raw: str, data: Any, issues: list[str]) -> str:
    """The second-attempt user turn exactly as the extractor built it for this prompt version."""
    if version == "v1":  # v1 ran before D-021 changed the retry note
        return (wrap_letter(raw) + "\n\nYour previous answer was rejected for these "
                "reasons; answer again and fix them (quotes must be copied exactly from "
                "the letter):\n- " + "\n- ".join(issues[:10]))  # fmt: skip
    try:
        extraction: Extraction | None = Extraction.model_validate(data)
    except ValidationError:
        extraction = None
    return wrap_letter(raw) + "\n\n" + retry_note(extraction, issues, raw)


def find_failures(
    rows: list[dict[str, Any]], version: str, texts: dict[str, str], client: OllamaClient
) -> list[dict[str, Any]]:
    """Every failed quote on every attempt of the given extraction records, classified."""
    prompt, _ = load_prompt(version)
    failures: list[dict[str, Any]] = []
    for row in rows:
        if not any("is not verbatim" in p for a in row["attempts"] for p in a["problems"]):
            continue
        raw = texts[row["letter_url"]]
        content = wrap_letter(raw)
        for attempt in row["attempts"]:
            if any(p.startswith("output cut:") for p in attempt["problems"]):
                # A cut-off answer raises before anything is cached; rebuild the retry
                # prompt exactly as extract_letter does (ADR 0006 invalid-output rule).
                content = wrap_letter(raw) + "\n\n" + retry_note(None, attempt["problems"], raw)
                continue
            key = request_key(
                {"digest": client.digest, **client._payload(prompt, content, RESPONSE_SCHEMA)}
            )
            path = LLM_CACHE_DIR / key[:2] / f"{key}.json"
            if not path.exists():
                where = f"{row['letter_url']} attempt {attempt['attempt']}"
                raise FileNotFoundError(f"no cached response for {where}; the audit never calls "
                                        "the model")  # fmt: skip
            data = json.loads(path.read_text())["data"]
            items = data.get("evidence", []) if isinstance(data, dict) else []
            for item in items:
                quote = str(item.get("quote", ""))
                if quote_passes(quote, raw, row.get("normalization_version", 2)):
                    continue
                failures.append({
                    "letter_url": row["letter_url"], "attempt": attempt["attempt"],
                    "final_status": row["status"], "category": item.get("category"),
                    "quote": quote, "closest_passage": closest_passage(quote, raw)[0],
                    "cause": classify(quote, raw),
                })  # fmt: skip
            content = retry_content(version, raw, data, attempt["problems"])
    return failures


def summarize_failures(failures: list[dict[str, Any]]) -> dict[str, Any]:
    """Failed quotes by type, and letters by type (a letter counts once per type it shows)."""
    by_quote = Counter(f["cause"] for f in failures)
    by_letter = Counter(cause for _, cause in {(f["letter_url"], f["cause"]) for f in failures})
    return {
        "failed_quotes": len(failures),
        "failed_quotes_by_type": dict(by_quote.most_common()),
        "letters_by_type": dict(by_letter.most_common()),
    }
