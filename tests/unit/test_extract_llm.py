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
