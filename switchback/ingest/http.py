"""A polite HTTP client: per-host rate limits, robots.txt, retries with backoff, disk cache.

Rules this module enforces for every source:

* **Identify ourselves.** A descriptive User-Agent with the project URL. We never imitate a
  browser, and we never work around bot detection. If a site blocks automated clients, the
  source is switched to a manual-download path instead.
* **robots.txt.** For web pages (not documented APIs) the host's robots.txt is fetched once.
  Disallowed paths raise :class:`RobotsDisallowedError`, and the host's ``Crawl-delay`` becomes
  the minimum gap between requests if it is longer than our own.
* **Rate limits.** A minimum interval between requests to the same host.
* **Retries.** Timeouts, connection errors, 429 and 5xx are retried with exponential backoff
  plus jitter; ``Retry-After`` is honored. Each request has a cap on its total waiting time
  (``max_retry_time_s``): once the next wait would exceed it, the request fails instead of
  retrying, so a host that keeps refusing is left alone.
* **Cache.** Successful responses (and openFDA's "no matches" 404) are cached on disk, keyed by
  URL and parameters with secret parameters removed, so re-runs do not hit the source again.
* **Secrets.** Secret query parameters (``api_key``) are never part of a cache key, a log line,
  or an exception message.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import logging
import random
import threading
import time
import urllib.robotparser
from collections.abc import Callable, Iterable, Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlsplit

import httpx

from switchback import __version__
from switchback.ingest.paths import CACHE_DIR

log = logging.getLogger(__name__)

USER_AGENT = (
    f"switchback-research/{__version__} "
    "(+https://github.com/Gnanasudharsan/switchback-generic-quality-signals)"
)
SECRET_PARAMS = frozenset({"api_key", "key", "token"})
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})


class RobotsDisallowedError(RuntimeError):
    """The host's robots.txt disallows this path for our user agent."""


class FetchError(RuntimeError):
    """A request failed after all retries. The message never contains secret values."""


@dataclass(frozen=True)
class HostPolicy:
    """How to treat one host."""

    min_interval_s: float
    check_robots: bool = False


# Documented limits: openFDA allows 240 requests/minute with a key; RxNav asks for at most
# 20 requests/second; fda.gov robots.txt sets Crawl-delay 30 and the Data Dashboard 10.
DEFAULT_POLICIES: dict[str, HostPolicy] = {
    "api.fda.gov": HostPolicy(min_interval_s=0.3),
    "download.open.fda.gov": HostPolicy(min_interval_s=1.0),
    "rxnav.nlm.nih.gov": HostPolicy(min_interval_s=0.1),
    "dailymed.nlm.nih.gov": HostPolicy(min_interval_s=0.5),
    "data.medicaid.gov": HostPolicy(min_interval_s=1.0),
    "download.medicaid.gov": HostPolicy(min_interval_s=1.0),
    "www.fda.gov": HostPolicy(min_interval_s=30.0, check_robots=True),
    "datadashboard.fda.gov": HostPolicy(min_interval_s=10.0, check_robots=True),
}
FALLBACK_POLICY = HostPolicy(min_interval_s=2.0, check_robots=True)


def public_params(params: Mapping[str, Any] | None) -> dict[str, str]:
    """Return the parameters with secret ones removed (safe to log and to use as a cache key)."""
    return {k: str(v) for k, v in (params or {}).items() if k not in SECRET_PARAMS}


def display_url(url: str, params: Mapping[str, Any] | None = None) -> str:
    """URL plus public parameters, for logs and the manifest. Never includes secrets."""
    query = urlencode(sorted(public_params(params).items()))
    return f"{url}?{query}" if query else url


def cache_key(url: str, params: Mapping[str, Any] | None = None) -> str:
    """Stable SHA-256 of the URL and public parameters."""
    return hashlib.sha256(display_url(url, params).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Response:
    """A fetched (or cached) response body."""

    url: str
    status: int
    content: bytes
    from_cache: bool
    fetched_at_utc: str

    def json(self) -> Any:
        """Parse the body as JSON."""
        return json.loads(self.content)

    @property
    def text(self) -> str:
        """Decode the body as UTF-8 (replacing bad bytes)."""
        return self.content.decode("utf-8", errors="replace")


@dataclass
class PoliteClient:
    """Rate-limited, cached, retrying HTTP client. Use one instance per ingest run."""

    cache_dir: Path = CACHE_DIR
    policies: dict[str, HostPolicy] = field(default_factory=lambda: dict(DEFAULT_POLICIES))
    max_retries: int = 6
    backoff_base_s: float = 2.0
    max_retry_time_s: float = 900.0  # total backoff per request before giving up
    timeout_s: float = 120.0
    sleep: Any = time.sleep  # injectable for tests
    transport: httpx.BaseTransport | None = None  # injectable for tests
    _last_request: dict[str, float] = field(default_factory=dict)
    _robots: dict[str, urllib.robotparser.RobotFileParser | None] = field(default_factory=dict)
    _client: httpx.Client | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _host_locks: dict[str, threading.Lock] = field(default_factory=dict)

    def _http(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(
                headers={"User-Agent": USER_AGENT},
                timeout=self.timeout_s,
                follow_redirects=True,
                transport=self.transport,
            )
        return self._client

    def close(self) -> None:
        """Close the underlying connection pool."""
        if self._client is not None:
            self._client.close()
            self._client = None

    # ----- politeness -------------------------------------------------------------------

    def _policy(self, host: str) -> HostPolicy:
        return self.policies.get(host, FALLBACK_POLICY)

    def _robots_for(self, scheme: str, host: str) -> urllib.robotparser.RobotFileParser | None:
        if host not in self._robots:
            parser = urllib.robotparser.RobotFileParser()
            robots_url = f"{scheme}://{host}/robots.txt"
            self._wait(host)
            try:
                reply = self._http().get(robots_url)
            except httpx.HTTPError:
                reply = None
            if reply is not None and reply.status_code == 200:
                parser.parse(reply.text.splitlines())
                self._robots[host] = parser
                delay = parser.crawl_delay(USER_AGENT)
                if delay is not None:
                    current = self._policy(host)
                    if float(delay) > current.min_interval_s:
                        self.policies[host] = HostPolicy(float(delay), current.check_robots)
            else:
                # No robots.txt (404) means no restrictions; keep our own interval.
                self._robots[host] = None
        return self._robots[host]

    def _check_robots(self, url: str) -> None:
        parts = urlsplit(url)
        if not self._policy(parts.netloc).check_robots:
            return
        parser = self._robots_for(parts.scheme, parts.netloc)
        if parser is not None and not parser.can_fetch(USER_AGENT, url):
            raise RobotsDisallowedError(f"robots.txt disallows {url}")

    def _wait(self, host: str) -> None:
        """Reserve the next request slot for ``host``.

        Slots are handed out at least ``min_interval_s`` apart, under a lock, so concurrent
        workers (see :meth:`map`) never start requests to one host faster than its policy.
        """
        with self._lock:
            host_lock = self._host_locks.setdefault(host, threading.Lock())
        with host_lock:
            last = self._last_request.get(host)
            if last is not None:
                gap = self._policy(host).min_interval_s - (time.monotonic() - last)
                if gap > 0:
                    self.sleep(gap)
            self._last_request[host] = time.monotonic()

    # ----- cache ------------------------------------------------------------------------

    def _cache_paths(self, key: str) -> tuple[Path, Path]:
        folder = self.cache_dir / key[:2]
        return folder / f"{key}.body.gz", folder / f"{key}.meta.json"

    def _read_cache(self, url: str, params: Mapping[str, Any] | None) -> Response | None:
        body_path, meta_path = self._cache_paths(cache_key(url, params))
        if not (body_path.is_file() and meta_path.is_file()):
            return None
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        return Response(
            url=meta["url"],
            status=meta["status"],
            content=gzip.decompress(body_path.read_bytes()),
            from_cache=True,
            fetched_at_utc=meta["fetched_at_utc"],
        )

    def _write_cache(self, url: str, params: Mapping[str, Any] | None, resp: Response) -> None:
        body_path, meta_path = self._cache_paths(cache_key(url, params))
        body_path.parent.mkdir(parents=True, exist_ok=True)
        # Write to temporary names and rename, body first and metadata last: an interrupted
        # run can leave at most an orphan body, which is ignored and fetched again.
        body_tmp = body_path.with_suffix(".tmp")
        body_tmp.write_bytes(gzip.compress(resp.content))
        body_tmp.replace(body_path)
        meta = {
            "url": resp.url,
            "status": resp.status,
            "fetched_at_utc": resp.fetched_at_utc,
            "sha256": hashlib.sha256(resp.content).hexdigest(),
        }
        meta_tmp = meta_path.with_suffix(".tmp")
        meta_tmp.write_text(json.dumps(meta), encoding="utf-8")
        meta_tmp.replace(meta_path)

    # ----- requests ---------------------------------------------------------------------

    def _retry_delay(self, attempt: int, retry_after: str | None) -> float:
        """Seconds to wait before retry ``attempt + 1``.

        ``Retry-After`` (seconds) is honored as given. Otherwise the wait doubles each attempt,
        with up to 50% random jitter so parallel workers do not retry in lockstep.
        """
        if retry_after and retry_after.isdigit():
            return float(retry_after)
        exponential: float = self.backoff_base_s * 2.0**attempt
        return min(exponential * random.uniform(1.0, 1.5), 300.0)  # noqa: S311

    def _backoff(
        self,
        attempt: int,
        retry_after: str | None,
        waited: list[float],
        reason: str,
        shown: str,
    ) -> bool:
        """Sleep before the next attempt; False (no sleep) if that would pass the time cap.

        ``waited`` holds this request's total backoff so far (a one-item list, updated here).
        Every retry and every give-up is logged (WARNING) with its reason and wait, so a
        stalled run can be diagnosed from its log. ``shown`` never contains secrets.
        """
        if attempt >= self.max_retries:
            log.warning("giving up on %s: %s after %d attempts", shown, reason, attempt + 1)
            return False
        delay = self._retry_delay(attempt, retry_after)
        if waited[0] + delay > self.max_retry_time_s:
            log.warning(
                "giving up on %s: %s; next wait %.0f s would pass the %.0f s retry cap",
                shown,
                reason,
                delay,
                self.max_retry_time_s,
            )
            return False
        log.warning(
            "retry %d/%d for %s: %s; waiting %.0f s (Retry-After: %s)",
            attempt + 1,
            self.max_retries,
            shown,
            reason,
            delay,
            retry_after or "none",
        )
        waited[0] += delay
        self.sleep(delay)
        return True

    def get(
        self,
        url: str,
        params: Mapping[str, Any] | None = None,
        *,
        use_cache: bool = True,
        ok_statuses: frozenset[int] = frozenset({200}),
    ) -> Response:
        """GET with politeness, retries and caching.

        ``ok_statuses`` lists statuses that are a valid answer (for openFDA, 404 means "no
        matches"); those are cached too. Anything else raises :class:`FetchError`.
        """
        shown = display_url(url, params)
        if use_cache:
            cached = self._read_cache(url, params)
            if cached is not None:
                return cached
        self._check_robots(url)
        host = urlsplit(url).netloc
        last_problem = "no attempt made"
        waited = [0.0]
        for attempt in range(self.max_retries + 1):
            self._wait(host)
            try:
                reply = self._http().get(url, params=dict(params or {}))
            except httpx.HTTPError as exc:
                # The exception text may embed the full URL with the key; never surface it.
                last_problem = type(exc).__name__
                if self._backoff(attempt, None, waited, last_problem, shown):
                    continue
                break
            if reply.status_code in ok_statuses:
                resp = Response(
                    url=shown,
                    status=reply.status_code,
                    content=reply.content,
                    from_cache=False,
                    fetched_at_utc=datetime.now(UTC).isoformat(timespec="seconds"),
                )
                if use_cache:
                    self._write_cache(url, params, resp)
                return resp
            last_problem = f"HTTP {reply.status_code}"
            if reply.status_code in RETRY_STATUSES and self._backoff(
                attempt, reply.headers.get("Retry-After"), waited, last_problem, shown
            ):
                continue
            break
        raise FetchError(f"GET {shown} failed: {last_problem}")

    def stream_to_file(self, url: str, dest: Path) -> tuple[str, int]:
        """Download a large file to ``dest`` in chunks; return (sha256, bytes).

        Downloads go to a ``.part`` file that is renamed only after the whole body arrived,
        so a crash never leaves a truncated file that looks complete.
        """
        self._check_robots(url)
        host = urlsplit(url).netloc
        dest.parent.mkdir(parents=True, exist_ok=True)
        partial = dest.with_suffix(dest.suffix + ".part")
        last_problem = "no attempt made"
        waited = [0.0]
        for attempt in range(self.max_retries + 1):
            self._wait(host)
            digest = hashlib.sha256()
            size = 0
            try:
                with self._http().stream("GET", url) as reply:
                    if reply.status_code != 200:
                        last_problem = f"HTTP {reply.status_code}"
                        if reply.status_code in RETRY_STATUSES and self._backoff(
                            attempt, reply.headers.get("Retry-After"), waited, last_problem, url
                        ):
                            continue
                        break
                    with partial.open("wb") as handle:
                        for chunk in reply.iter_bytes(chunk_size=1 << 20):
                            handle.write(chunk)
                            digest.update(chunk)
                            size += len(chunk)
            except httpx.HTTPError as exc:
                last_problem = type(exc).__name__
                if self._backoff(attempt, None, waited, last_problem, url):
                    continue
                break
            partial.replace(dest)
            return digest.hexdigest(), size
        partial.unlink(missing_ok=True)
        raise FetchError(f"download {url} failed: {last_problem}")

    def stream_lines(self, url: str, digest: Any) -> Iterator[str]:
        """Yield decoded lines of a large text file without storing it; update ``digest``.

        Used for SDUD, where each yearly file is ~1 GB and only a small filtered extract is
        kept on disk. The caller passes a ``hashlib`` object and records its hex digest of the
        full raw stream, so the extract is traceable to the exact bytes FDA/CMS served.
        One attempt only: a broken stream raises, and the caller restarts that file.
        """
        self._check_robots(url)
        host = urlsplit(url).netloc
        self._wait(host)
        try:
            with self._http().stream("GET", url) as reply:
                if reply.status_code != 200:
                    raise FetchError(f"download {url} failed: HTTP {reply.status_code}")
                buffer = b""
                for chunk in reply.iter_bytes(chunk_size=1 << 20):
                    digest.update(chunk)
                    buffer += chunk
                    *lines, buffer = buffer.split(b"\n")
                    for line in lines:
                        yield line.decode("utf-8", errors="replace").rstrip("\r")
                if buffer:
                    yield buffer.decode("utf-8", errors="replace").rstrip("\r")
        except httpx.HTTPError as exc:
            raise FetchError(f"download {url} failed: {type(exc).__name__}") from None

    def map(
        self,
        fetch: Callable[[Any], Any],
        items: Iterable[Any],
        workers: int = 6,
    ) -> list[Any]:
        """Apply ``fetch`` to each item on a small thread pool, keeping input order.

        Per-host spacing still holds (see :meth:`_wait`); concurrency only hides latency.
        """
        with ThreadPoolExecutor(max_workers=workers) as pool:
            return list(pool.map(fetch, items))
