"""PoliteClient: caching, secrets, retries, robots.txt and crawl delay (no network)."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from switchback.ingest.http import (
    FetchError,
    HostPolicy,
    PoliteClient,
    RobotsDisallowedError,
    cache_key,
    display_url,
)

SECRET = "sk-test-not-a-real-key"


def make_client(tmp_path: Path, handler, policies=None) -> tuple[PoliteClient, list[float]]:
    sleeps: list[float] = []
    client = PoliteClient(
        cache_dir=tmp_path / "cache",
        policies=policies or {"api.example.org": HostPolicy(min_interval_s=0.0)},
        sleep=sleeps.append,
        transport=httpx.MockTransport(handler),
        backoff_base_s=1.0,
    )
    return client, sleeps


def test_secret_params_never_in_cache_key_or_display_url() -> None:
    url = "https://api.example.org/x.json"
    with_key = {"search": "a", "api_key": SECRET}
    assert SECRET not in display_url(url, with_key)
    assert cache_key(url, with_key) == cache_key(url, {"search": "a"})


def test_cache_hit_skips_network(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json={"ok": True})

    client, _ = make_client(tmp_path, handler)
    first = client.get("https://api.example.org/x.json", {"q": "1", "api_key": SECRET})
    second = client.get("https://api.example.org/x.json", {"q": "1", "api_key": SECRET})
    assert first.json() == second.json() == {"ok": True}
    assert not first.from_cache and second.from_cache
    assert len(calls) == 1
    # The key went to the server but was not written to the cache metadata.
    assert calls[0].url.params["api_key"] == SECRET
    for path in (tmp_path / "cache").rglob("*.meta.json"):
        assert SECRET not in path.read_text()


def test_retries_on_429_then_succeeds(tmp_path: Path) -> None:
    replies = iter(
        [httpx.Response(429, headers={"Retry-After": "7"}), httpx.Response(200, text="ok")]
    )
    client, sleeps = make_client(tmp_path, lambda request: next(replies))
    assert client.get("https://api.example.org/y", use_cache=False).text == "ok"
    assert 7.0 in sleeps


def test_openfda_404_is_a_valid_cached_answer(tmp_path: Path) -> None:
    client, _ = make_client(tmp_path, lambda request: httpx.Response(404, json={"error": {}}))
    reply = client.get("https://api.example.org/z", ok_statuses=frozenset({200, 404}))
    assert reply.status == 404
    assert client.get("https://api.example.org/z", ok_statuses=frozenset({200, 404})).from_cache


def test_failure_message_has_no_secret(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"boom {request.url}")

    client, _ = make_client(tmp_path, handler)
    client.max_retries = 2
    with pytest.raises(FetchError) as info:
        client.get("https://api.example.org/q", {"api_key": SECRET}, use_cache=False)
    assert SECRET not in str(info.value)


def test_robots_disallow_and_crawl_delay(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nCrawl-delay: 30\nDisallow: /private/\n")
        return httpx.Response(200, text="page")

    policies = {"site.example.org": HostPolicy(min_interval_s=1.0, check_robots=True)}
    client, sleeps = make_client(tmp_path, handler, policies)
    with pytest.raises(RobotsDisallowedError):
        client.get("https://site.example.org/private/a")
    assert client.policies["site.example.org"].min_interval_s == 30.0
    client.get("https://site.example.org/public/a", use_cache=False)
    client.get("https://site.example.org/public/b", use_cache=False)
    assert any(s > 29 for s in sleeps)


def test_total_retry_time_is_capped(tmp_path: Path) -> None:
    """A host that keeps answering 429 is left alone once the wait budget is spent."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(429, headers={"Retry-After": "400"})

    client, sleeps = make_client(tmp_path, handler)
    client.max_retry_time_s = 900.0
    with pytest.raises(FetchError, match="HTTP 429"):
        client.get("https://api.example.org/z", use_cache=False)
    assert len(calls) == 3  # waits 400 + 400; a third wait would pass 900 s
    assert sum(s for s in sleeps if s == 400.0) == 800.0


def test_backoff_is_exponential_with_bounded_jitter(tmp_path: Path) -> None:
    client, _ = make_client(tmp_path, lambda request: httpx.Response(200))
    for attempt in range(5):
        exponential = client.backoff_base_s * 2**attempt
        delay = client._retry_delay(attempt, None)
        assert exponential <= delay <= 1.5 * exponential
    assert client._retry_delay(0, "12") == 12.0


def test_every_retry_and_give_up_is_logged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "400"})

    client, _ = make_client(tmp_path, handler)
    with caplog.at_level("WARNING"), pytest.raises(FetchError):
        client.get("https://api.example.org/w", params={"api_key": SECRET}, use_cache=False)
    lines = [r.getMessage() for r in caplog.records]
    retries = [line for line in lines if line.startswith("retry ")]
    assert len(retries) == 2 and all("HTTP 429" in r and "400 s" in r for r in retries)
    assert any("giving up" in line and "retry cap" in line for line in lines)
    assert not any(SECRET in line for line in lines)
