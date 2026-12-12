"""Gemini client rules: pinned model, retry delays, daily quota, cache (switchback.extract.llm)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from switchback.extract.llm import (
    GeminiClient,
    ModelMismatchError,
    OutputCutError,
    QuotaExhaustedError,
    is_daily_quota,
    retry_delay,
)


def ok_body(model: str, data: dict[str, Any]) -> dict[str, Any]:
    return {"modelVersion": model, "responseId": "r1", "usageMetadata": {"totalTokenCount": 9},
            "candidates": [{"content": {"parts": [{"text": json.dumps(data)}]},
                            "finishReason": "STOP"}]}  # fmt: skip


def quota_body(quota_id: str, delay: str = "4s") -> dict[str, Any]:
    return {"error": {"status": "RESOURCE_EXHAUSTED", "details": [
        {"@type": "type.googleapis.com/google.rpc.QuotaFailure",
         "violations": [{"quotaId": quota_id, "quotaValue": "5"}]},
        {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": delay}]}}  # fmt: skip


def client(tmp_path: Path, replies: list[httpx.Response]) -> tuple[GeminiClient, list[Any]]:
    sent: list[Any] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return replies.pop(0)

    llm = GeminiClient("k", "gemini-x", min_interval_s=0, cache_dir=tmp_path,
                       log=lambda _: None, transport=httpx.MockTransport(handler))  # fmt: skip
    return llm, sent


def test_retry_delay_reads_retry_info_then_header() -> None:
    assert retry_delay(429, {}, quota_body("PerMinute", "7s")) == 7.0
    assert retry_delay(503, {"retry-after": "12"}, {}) == 12.0
    assert retry_delay(503, {}, {}) is None


def test_daily_quota_is_recognized() -> None:
    assert is_daily_quota(quota_body("GenerateRequestsPerDayPerProjectPerModel-FreeTier"))
    assert not is_daily_quota(quota_body("GenerateRequestsPerMinutePerProjectPerModel-FreeTier"))


def test_redirected_model_is_rejected_and_not_cached(tmp_path: Path) -> None:
    llm, _ = client(tmp_path, [httpx.Response(200, json=ok_body("gemini-y", {"a": 1}))])
    with pytest.raises(ModelMismatchError):
        llm.generate_json("i", "c", {"type": "OBJECT"})
    assert not list(tmp_path.rglob("*.json"))


def test_retry_then_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("switchback.extract.llm.time.sleep", lambda _: None)
    replies = [httpx.Response(429, json=quota_body("PerMinute")),
               httpx.Response(200, json=ok_body("gemini-x", {"a": 1}))]  # fmt: skip
    llm, sent = client(tmp_path, replies)
    first = llm.generate_json("i", "c", {"type": "OBJECT"})
    again = llm.generate_json("i", "c", {"type": "OBJECT"})
    assert first.data == {"a": 1} and not first.from_cache
    assert again.from_cache and again.model_version == "gemini-x"
    assert len(sent) == 2  # one 429, one success; the repeat came from the cache
    assert sent[0]["generationConfig"]["temperature"] == 0


def test_daily_quota_stops(tmp_path: Path) -> None:
    llm, _ = client(tmp_path, [httpx.Response(429, json=quota_body("RequestsPerDay-FreeTier"))])
    with pytest.raises(QuotaExhaustedError):
        llm.generate_json("i", "c", {"type": "OBJECT"})


# --- Ollama (local, pinned by digest; R-028) ------------------------------------------------

DIGEST = "ab" * 32


def _ollama(tmp_path, chat_body, digest=DIGEST, calls=None):  # type: ignore[no-untyped-def]
    import httpx

    from switchback.extract.llm import OllamaClient

    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request.url.path)
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "m:1b", "digest": digest}]})
        return httpx.Response(200, json=chat_body)

    return OllamaClient("m:1b", DIGEST, cache_dir=tmp_path, num_ctx=4096, num_predict=512,
                        transport=httpx.MockTransport(handler))  # fmt: skip


def _chat(**overrides):  # type: ignore[no-untyped-def]
    body = {"model": "m:1b", "message": {"content": '{"x": 1}'}, "done_reason": "stop",
            "prompt_eval_count": 100, "eval_count": 10}  # fmt: skip
    body.update(overrides)
    return body


def test_ollama_parses_records_digest_and_caches(tmp_path) -> None:  # type: ignore[no-untyped-def]
    calls: list[str] = []
    client = _ollama(tmp_path, _chat(), calls=calls)
    first = client.generate_json("i", "c", {"type": "object"})
    assert first.data == {"x": 1} and first.model_version == f"m:1b@{DIGEST[:12]}"
    assert not first.from_cache
    second = client.generate_json("i", "c", {"type": "object"})
    assert second.from_cache and calls.count("/api/chat") == 1


def test_ollama_refuses_other_digest_and_truncation(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import pytest

    from switchback.extract.llm import LLMError, ModelMismatchError

    with pytest.raises(ModelMismatchError):
        _ollama(tmp_path, _chat(), digest="cd" * 32).generate_json("i", "c", {})
    with pytest.raises(OutputCutError, match="output cut"):
        _ollama(tmp_path, _chat(done_reason="length")).generate_json("i", "c2", {})
    with pytest.raises(LLMError, match="context window"):
        _ollama(tmp_path, _chat(prompt_eval_count=3900)).generate_json("i", "c3", {})
    with pytest.raises(ModelMismatchError):
        _ollama(tmp_path, _chat(model="other")).generate_json("i", "c4", {})


def test_gemini_schema_converts_to_json_schema() -> None:
    from switchback.extract.llm import to_json_schema
    from switchback.extract.warning_letters import RESPONSE_SCHEMA

    converted = to_json_schema(RESPONSE_SCHEMA)
    assert converted["type"] == "object" and converted["additionalProperties"] is False
    evidence = converted["properties"]["evidence"]["items"]
    assert evidence["type"] == "object" and "propertyOrdering" not in evidence
    assert evidence["properties"]["quote"] == {"type": "string"}
    assert list(converted["properties"]) == ["categories", "product_types", "severity_cues",
                                             "evidence"]  # fmt: skip
