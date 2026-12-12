"""Provider-agnostic structured-output LLM client: Gemini (exploratory) and local Ollama.

Rules this module enforces (Phase 4, owner R-024):

* **Pinned model, no silent fallback.** The request names one model, and the response's
  ``modelVersion`` must equal it. The Gemini API serves some older names with a newer model
  (measured 2026-12-11: ``gemini-3.7-flash`` was answered by ``gemini-3.8-flash`` and
  ``gemini-3.5-flash`` by ``gemini-3.6-flash``); such a response raises ``ModelMismatchError`` and
  is not used or cached.
* **Deterministic settings.** Temperature 0, JSON output against a response schema.
* **Rate limits.** At least ``min_interval_s`` between requests (the free tier allows 5 requests
  per minute per model). A 429 or 503 is retried after the server's ``RetryInfo`` delay or
  ``Retry-After`` header when given, else exponential backoff; every retry is logged. A 429 on
  a *per-day* quota raises ``QuotaExhaustedError`` so the caller can stop and resume later.
* **Disk cache.** Each successful response is cached under ``data/cache/llm/`` keyed by the
  SHA-256 of the full request (model, instructions, content, schema, settings), with the model
  version and response id. A cached answer is reused without a request.
* **Secrets.** The key is sent in a header and never logged; error text is redacted.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import httpx

from switchback.ingest.paths import CACHE_DIR

LLM_CACHE_DIR = CACHE_DIR.parent / "llm"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
OLLAMA_URL = "http://127.0.0.1:11434"
OLLAMA_USAGE_KEYS = (
    "prompt_eval_count",
    "eval_count",
    "total_duration",
    "load_duration",
    "prompt_eval_duration",
    "eval_duration",
)


class ModelMismatchError(RuntimeError):
    """The response came from a different model than the pinned one."""


class QuotaExhaustedError(RuntimeError):
    """A per-day quota is used up; resume after it resets."""


class LLMError(RuntimeError):
    """A request failed after all retries."""


class OutputCutError(LLMError):
    """The answer hit the output-token cap (``done_reason`` "length"): invalid, unfinished output.

    The extractor handles it like any invalid output (ADR 0006: one retry, then ``rejected``);
    every other ``LLMError`` still stops the run.
    """

    def __init__(self, message: str, usage: dict[str, Any]) -> None:
        super().__init__(message)
        self.usage = usage


@dataclass(frozen=True)
class LLMResponse:
    """Parsed JSON output plus what produced it."""

    data: Any
    model_version: str
    response_id: str | None
    usage: dict[str, Any]
    from_cache: bool
    cache_key: str


class StructuredLLM(Protocol):
    """What the extractor needs from any provider."""

    model: str

    def generate_json(
        self, instructions: str, content: str, schema: dict[str, Any]
    ) -> LLMResponse: ...


def request_key(payload: dict[str, Any]) -> str:
    """SHA-256 of a request payload in canonical JSON form."""
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def retry_delay(status: int, headers: dict[str, str], body: dict[str, Any]) -> float | None:
    """Server-suggested wait in seconds: ``RetryInfo.retryDelay`` or ``Retry-After``."""
    for detail in (body.get("error") or {}).get("details") or []:
        if str(detail.get("@type", "")).endswith("RetryInfo"):
            match = re.fullmatch(r"([\d.]+)s", str(detail.get("retryDelay", "")))
            if match:
                return float(match.group(1))
    after = headers.get("retry-after")
    if after and after.replace(".", "", 1).isdigit():
        return float(after)
    return None


def is_daily_quota(body: dict[str, Any]) -> bool:
    """Whether a 429 names a per-day quota (``...PerDay...`` quota id)."""
    for detail in (body.get("error") or {}).get("details") or []:
        for violation in detail.get("violations") or []:
            if "PerDay" in str(violation.get("quotaId", "")):
                return True
    return False


def quota_violations(body: dict[str, Any]) -> list[dict[str, str]]:
    """Quota ids and values named in an error body (for the progress log)."""
    found = []
    for detail in (body.get("error") or {}).get("details") or []:
        for violation in detail.get("violations") or []:
            quota_id = str(violation.get("quotaId"))
            found.append({"quota_id": quota_id, "value": str(violation.get("quotaValue"))})
    return found


class GeminiClient:
    """Gemini ``generateContent`` with JSON schema output, pinned model, cache and backoff."""

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        min_interval_s: float = 13.0,
        max_retries: int = 6,
        thinking_level: str = "low",
        cache_dir: Path = LLM_CACHE_DIR,
        log: Callable[[str], None] = print,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.model = model
        self._key = api_key
        self.min_interval_s = min_interval_s
        self.max_retries = max_retries
        self.thinking_level = thinking_level
        self.cache_dir = cache_dir
        self.log = log
        self._last_request = 0.0
        self._http = httpx.Client(timeout=180, transport=transport)

    def close(self) -> None:
        self._http.close()

    def _payload(self, instructions: str, content: str, schema: dict[str, Any]) -> dict[str, Any]:
        return {
            "systemInstruction": {"parts": [{"text": instructions}]},
            "contents": [{"role": "user", "parts": [{"text": content}]}],
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json",
                "responseSchema": schema,
                "thinkingConfig": {"thinkingLevel": self.thinking_level},
            },
        }

    def _cache_path(self, key: str) -> Path:
        return self.cache_dir / key[:2] / f"{key}.json"

    def _wait_turn(self) -> None:
        gap = self.min_interval_s - (time.monotonic() - self._last_request)
        if gap > 0:
            time.sleep(gap)
        self._last_request = time.monotonic()

    def generate_json(self, instructions: str, content: str, schema: dict[str, Any]) -> LLMResponse:
        payload = self._payload(instructions, content, schema)
        key = request_key({"model": self.model, **payload})
        path = self._cache_path(key)
        if path.exists():
            cached = json.loads(path.read_text())
            return LLMResponse(cached["data"], cached["model_version"], cached["response_id"],
                               cached["usage"], True, key)  # fmt: skip
        body = self._post(payload)
        version = str(body.get("modelVersion", ""))
        if version != self.model:
            raise ModelMismatchError(f"pinned {self.model}, response from {version!r}")
        candidate = (body.get("candidates") or [{}])[0]
        parts = (candidate.get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        if not text:
            raise LLMError(f"empty response (finishReason {candidate.get('finishReason')})")
        data = json.loads(text)
        record = {
            "data": data,
            "model_version": version,
            "response_id": body.get("responseId"),
            "usage": body.get("usageMetadata") or {},
            "finish_reason": candidate.get("finishReason"),
            "fetched_at_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(record, ensure_ascii=False))
        tmp.replace(path)
        return LLMResponse(data, version, record["response_id"], record["usage"], False, key)

    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = GEMINI_URL.format(model=self.model)
        headers = {"x-goog-api-key": self._key, "Content-Type": "application/json"}
        for attempt in range(self.max_retries + 1):
            self._wait_turn()
            try:
                reply = self._http.post(url, headers=headers, json=payload)
            except httpx.TransportError as exc:
                status, body, reply_headers = 0, {}, {}
                reason = type(exc).__name__
            else:
                status, reply_headers = reply.status_code, dict(reply.headers)
                try:
                    body = reply.json()
                except ValueError:
                    body = {}
                if status == 200:
                    return body
                reason = str((body.get("error") or {}).get("status", status))
            if status == 429 and is_daily_quota(body):
                raise QuotaExhaustedError(f"daily quota exhausted: {quota_violations(body)}")
            if status not in (0, 429, 500, 503, 504) or attempt == self.max_retries:
                raise LLMError(f"HTTP {status} {reason} after {attempt + 1} attempts")
            wait = retry_delay(status, reply_headers, body) or min(5.0 * 2**attempt, 120.0)
            self.log(f"retry {attempt + 1}/{self.max_retries} after {reason}: waiting {wait:.0f} s "
                     f"{quota_violations(body) or ''}")  # fmt: skip
            time.sleep(wait)
        raise LLMError("unreachable")


def to_json_schema(schema: Any) -> Any:
    """Gemini's OpenAPI-style schema as standard JSON Schema (for Ollama's ``format``).

    Types are lower-cased (``OBJECT`` -> ``object``), Gemini-only ``propertyOrdering`` is
    dropped, and objects get ``additionalProperties: false``. Property order is kept by the
    dict order of ``properties``.
    """
    if isinstance(schema, list):
        return [to_json_schema(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    converted: dict[str, Any] = {}
    for key, value in schema.items():
        if key == "propertyOrdering":
            continue
        if key == "type" and isinstance(value, str):
            converted[key] = value.lower()
        elif key in ("properties",):
            converted[key] = {name: to_json_schema(sub) for name, sub in value.items()}
        else:
            converted[key] = to_json_schema(value)
    if converted.get("type") == "object":
        converted.setdefault("additionalProperties", False)
    return converted


class OllamaClient:
    """A local model served by Ollama, pinned by name and digest (owner decision R-028).

    * The model is ``<name>@<first 12 hex of the digest>``. Before every uncached request the
      local digest of ``name`` is read from ``/api/tags``; any other digest raises
      ``ModelMismatchError`` (a re-pulled or replaced model cannot slip in).
    * Settings: temperature 0, fixed seed, JSON-schema ``format``, thinking off, a fixed context
      window and output cap. A response cut at the output cap (``done_reason`` not ``stop``), or
      a prompt that filled the context window (Ollama would have dropped its start), is an
      error, never a silent truncation.
    * Same disk cache as the Gemini client, keyed by the full request including the digest.
    """

    def __init__(
        self,
        name: str,
        digest: str,
        *,
        num_ctx: int = 16_384,
        num_predict: int = 2_048,
        seed: int = 20261211,
        base_url: str = OLLAMA_URL,
        max_retries: int = 2,
        cache_dir: Path = LLM_CACHE_DIR,
        log: Callable[[str], None] = print,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.name = name
        self.digest = digest
        self.model = f"{name}@{digest[:12]}"
        self.num_ctx = num_ctx
        self.num_predict = num_predict
        self.seed = seed
        self.base_url = base_url
        self.max_retries = max_retries
        self.cache_dir = cache_dir
        self.log = log
        self._http = httpx.Client(timeout=1_800, transport=transport)

    def close(self) -> None:
        self._http.close()

    def local_digest(self) -> str | None:
        """Digest of ``name`` in the local Ollama store, or None if absent."""
        reply = self._http.get(f"{self.base_url}/api/tags")
        reply.raise_for_status()
        for entry in reply.json().get("models", []):
            if entry.get("name") == self.name:
                return str(entry.get("digest"))
        return None

    def _payload(self, instructions: str, content: str, schema: dict[str, Any]) -> dict[str, Any]:
        return {
            "model": self.name,
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", "content": content},
            ],
            "format": to_json_schema(schema),
            "stream": False,
            "think": False,
            "options": {
                "temperature": 0,
                "seed": self.seed,
                "num_ctx": self.num_ctx,
                "num_predict": self.num_predict,
            },
        }

    def generate_json(self, instructions: str, content: str, schema: dict[str, Any]) -> LLMResponse:
        payload = self._payload(instructions, content, schema)
        key = request_key({"digest": self.digest, **payload})
        path = self.cache_dir / key[:2] / f"{key}.json"
        if path.exists():
            cached = json.loads(path.read_text())
            return LLMResponse(cached["data"], cached["model_version"], cached["response_id"],
                               cached["usage"], True, key)  # fmt: skip
        found = self.local_digest()
        if found != self.digest:
            raise ModelMismatchError(f"pinned {self.name} digest {self.digest[:12]}, "
                                     f"local store has {str(found)[:12]}")  # fmt: skip
        body = self._post(payload)
        if body.get("model") != self.name:
            raise ModelMismatchError(f"pinned {self.name}, response from {body.get('model')!r}")
        usage = {key: body.get(key) for key in OLLAMA_USAGE_KEYS}
        if body.get("done_reason") == "length":
            raise OutputCutError(f"output cut at {self.num_predict} tokens, usage {usage}", usage)
        if body.get("done_reason") != "stop":
            raise LLMError(f"unfinished: done_reason {body.get('done_reason')!r}, usage {usage}")
        if (body.get("prompt_eval_count") or 0) + self.num_predict > self.num_ctx:
            raise LLMError(f"prompt may not fit the context window: usage {usage}")
        text = (body.get("message") or {}).get("content") or ""
        if not text:
            raise LLMError("empty response")
        data = json.loads(text)
        record = {
            "data": data,
            "model_version": self.model,
            "response_id": None,
            "usage": usage,
            "finish_reason": body.get("done_reason"),
            "fetched_at_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(record, ensure_ascii=False))
        tmp.replace(path)
        return LLMResponse(data, self.model, None, usage, False, key)

    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        for attempt in range(self.max_retries + 1):
            try:
                reply = self._http.post(f"{self.base_url}/api/chat", json=payload)
            except httpx.TransportError as exc:
                reason = type(exc).__name__
            else:
                if reply.status_code == 200:
                    body: dict[str, Any] = reply.json()
                    return body
                reason = f"HTTP {reply.status_code} {reply.text[:200]}"
                if 400 <= reply.status_code < 500:
                    raise LLMError(f"{reason} (client error, not retried)")
            if attempt == self.max_retries:
                raise LLMError(f"{reason} after {attempt + 1} attempts")
            self.log(f"retry {attempt + 1}/{self.max_retries} after {reason}: waiting 10 s")
            time.sleep(10)
        raise LLMError("unreachable")
