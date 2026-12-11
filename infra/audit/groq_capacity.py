"""Groq free-tier capacity check for the Phase 4 extraction (R-027.1a).

Reads the rate-limit headers of the single probe request (``data/logs/groq_probe.log``), adds the
tokens-per-day figure published on https://console.groq.com/docs/rate-limits (not sent in headers),
and estimates the tokens needed for every in-scope letter. Token counts are estimated from
characters, with the characters-per-token ratio observed on the 22 Gemini dev requests; gpt-oss
uses a different tokenizer, so the estimate is approximate (order of magnitude is what matters).
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

import pyarrow.parquet as pq

from switchback.provenance import current_provenance, write_results

ROOT = Path(__file__).resolve().parents[2]
PROBE_LOG = ROOT / "data" / "logs" / "groq_probe.log"
OUTPUT_TOKENS_PER_REQUEST = 400  # assumed: Gemini averaged 353 output + thinking tokens
PUBLISHED_TOKENS_PER_DAY = 200_000  # docs table row for openai/gpt-oss-120b, fetched 2026-12-11


def main() -> None:
    headers = {}
    for line in PROBE_LOG.read_text().splitlines():
        name, _, value = line.partition(" ")
        if name.startswith("x-ratelimit-limit") or name in ("status", "model", "probe_utc"):
            headers[name] = value
    split = json.loads((ROOT / "results" / "warning_letter_split.json").read_text())["assignment"]
    table = pq.read_table(ROOT / "data" / "staged" / "fda_warning_letters" / "letter_text.parquet",
                          columns=["letter_url", "text"]).to_pylist()  # fmt: skip
    text = {r["letter_url"]: r["text"] for r in table}
    prompt = (ROOT / "prompts" / "warning_letter_v1.md").read_text()
    dev_lines = (ROOT / "data/staged/extract/v1/dev.jsonl").read_text().splitlines()
    dev_rows = [json.loads(x) for x in dev_lines if x]
    chars = statistics.mean(len(prompt) + len(text[r["letter_url"]]) for r in dev_rows)
    tokens = statistics.mean(r["attempts"][0]["usage"]["promptTokenCount"] for r in dev_rows)
    ratio = chars / tokens
    tpm = int(headers["x-ratelimit-limit-tokens"])
    sets = {}
    for name in ("dev", "test"):
        est = [(len(prompt) + len(text[u])) / ratio for u, s in split.items() if s == name]
        total = sum(e + OUTPUT_TOKENS_PER_REQUEST for e in est)
        sets[name] = {
            "letters": len(est),
            "estimated_tokens": round(total),
            "max_request_tokens": round(max(est) + OUTPUT_TOKENS_PER_REQUEST),
            "requests_over_tokens_per_minute": sum(
                e + OUTPUT_TOKENS_PER_REQUEST > tpm for e in est
            ),
            "days_at_published_tokens_per_day": round(total / PUBLISHED_TOKENS_PER_DAY, 1),
        }
    all_tokens = sum(s["estimated_tokens"] for s in sets.values())
    payload = {
        "probe": headers,
        "header_meaning": "x-ratelimit-limit-requests = requests per day; "
        "x-ratelimit-limit-tokens = tokens per minute (Groq docs)",
        "published_tokens_per_day": PUBLISHED_TOKENS_PER_DAY,
        "published_note": "Docs table row 'openai/gpt-oss-120b | 30 | 1K | 8K | 200K'; the page "
        "does not make clear whether the table is the Free or Developer plan",
        "chars_per_token_ratio_from_gemini": round(ratio, 2),
        "assumed_output_tokens_per_request": OUTPUT_TOKENS_PER_REQUEST,
        "sets": sets,
        "all_letters_estimated_tokens": all_tokens,
        "all_letters_days_at_published_tokens_per_day": round(
            all_tokens / PUBLISHED_TOKENS_PER_DAY, 1
        ),
        "decision_rule": "R-027.1b: over about 2 days -> stop and propose a local Ollama model",
    }
    write_results(ROOT / "results" / "groq_capacity.json", payload, current_provenance())
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
