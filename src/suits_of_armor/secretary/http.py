"""HTTP client for SEC EDGAR.

Rules this client enforces (decision D1, CLAUDE.md rule 11):
- The User-Agent comes from the SEC_USER_AGENT environment variable. If it is
  not set, the client refuses to start. Nothing is hard-coded, so the owner's
  email never enters the repo.
- At most config.SEC_MAX_REQUESTS_PER_SECOND requests per second across every
  call made through one client (half the SEC limit of 10).
- Retries with exponential backoff on HTTP 429 and 5xx, and on network errors.
  A Retry-After header, when present, is honored.
- An on-disk cache keyed by URL, so reruns make no requests.

The clock, sleep function and HTTP transport are injectable, so tests run
offline and instantly.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from suits_of_armor import config

RETRY_STATUS = {429, 500, 502, 503, 504}


class SecHttpError(RuntimeError):
    """A request failed for good: a non-retryable status, or retries ran out."""

    def __init__(self, url: str, status: int | None, message: str):
        super().__init__(f"{message} (url={url}, status={status})")
        self.url = url
        self.status = status


class RateLimiter:
    """Spaces calls at least 1 / max_per_second seconds apart.

    A minimum interval is simpler to reason about than a token bucket and can
    never burst above the limit, which is what the SEC limit asks for.
    """

    def __init__(
        self,
        max_per_second: float,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        if max_per_second <= 0:
            raise ValueError("max_per_second must be positive")
        self.interval = 1.0 / max_per_second
        self._clock = clock
        self._sleep = sleep
        self._next_allowed: float | None = None
        self._lock = threading.Lock()

    def acquire(self) -> None:
        with self._lock:
            now = self._clock()
            if self._next_allowed is not None and now < self._next_allowed:
                self._sleep(self._next_allowed - now)
                now = self._next_allowed
            self._next_allowed = now + self.interval


def _cache_key(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


class SecClient:
    """The only way project code talks to SEC servers."""

    def __init__(
        self,
        user_agent: str | None = None,
        *,
        cache_dir: Path | str | None = None,
        transport: httpx.BaseTransport | None = None,
        max_per_second: float = config.SEC_MAX_REQUESTS_PER_SECOND,
        max_retries: int = 5,
        backoff_base: float = 1.0,
        timeout: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        # Fails loudly if SEC_USER_AGENT is unset (config.sec_user_agent raises).
        self.user_agent = user_agent if user_agent is not None else config.sec_user_agent()
        if not self.user_agent.strip():
            raise RuntimeError("An empty SEC User-Agent is not allowed.")
        if max_per_second > config.SEC_MAX_REQUESTS_PER_SECOND:
            raise ValueError(
                f"max_per_second {max_per_second} is above the project limit "
                f"of {config.SEC_MAX_REQUESTS_PER_SECOND} (decision D1)."
            )
        self.cache_dir = Path(cache_dir) if cache_dir is not None else config.CACHE_DIR / "http"
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self._sleep = sleep
        self.limiter = RateLimiter(max_per_second, clock=clock, sleep=sleep)
        self._http = httpx.Client(
            headers={"User-Agent": self.user_agent, "Accept-Encoding": "gzip, deflate"},
            transport=transport,
            timeout=timeout,
            follow_redirects=True,
        )
        self.requests_made = 0  # counts real network attempts, for tests and logs

    # cache ---------------------------------------------------------------

    def _cache_paths(self, url: str) -> tuple[Path, Path]:
        key = _cache_key(url)
        return self.cache_dir / f"{key}.bin", self.cache_dir / f"{key}.url"

    def cached(self, url: str) -> bytes | None:
        body, _ = self._cache_paths(url)
        return body.read_bytes() if body.exists() else None

    def _store_cache(self, url: str, content: bytes) -> None:
        body, sidecar = self._cache_paths(url)
        body.parent.mkdir(parents=True, exist_ok=True)
        tmp = body.with_suffix(".tmp")
        tmp.write_bytes(content)
        tmp.replace(body)
        # The sidecar records which URL a hashed file came from, for tracing.
        sidecar.write_text(url, encoding="utf-8")

    # requests ------------------------------------------------------------

    def get_bytes(self, url: str, *, use_cache: bool = True, refresh: bool = False) -> bytes:
        """GET a URL and return the exact bytes.

        use_cache=False: do not read or write the cache (used when the caller
        stores the bytes itself, to avoid keeping two copies).
        refresh=True: ignore any cached copy but update the cache (used for
        searches whose results change over time, such as the weekly job).
        """
        if use_cache and not refresh:
            hit = self.cached(url)
            if hit is not None:
                return hit

        last_error = "no attempt made"
        last_status: int | None = None
        for attempt in range(self.max_retries + 1):
            self.limiter.acquire()
            self.requests_made += 1
            try:
                response = self._http.get(url)
            except httpx.TransportError as exc:
                last_error, last_status = f"network error: {exc}", None
            else:
                if response.status_code == 200:
                    content = response.content
                    if use_cache:
                        self._store_cache(url, content)
                    return content
                last_status = response.status_code
                if response.status_code not in RETRY_STATUS:
                    raise SecHttpError(url, response.status_code, "request failed")
                last_error = "retryable status"
                retry_after = response.headers.get("Retry-After")
                if retry_after is not None and attempt < self.max_retries:
                    try:
                        self._sleep(float(retry_after))
                        continue
                    except ValueError:
                        pass  # an HTTP-date Retry-After falls back to backoff
            if attempt < self.max_retries:
                self._sleep(self.backoff_base * (2**attempt))
        raise SecHttpError(url, last_status, f"gave up after {self.max_retries + 1} attempts: {last_error}")

    def get_json(self, url: str, **kwargs: Any) -> Any:
        return json.loads(self.get_bytes(url, **kwargs).decode("utf-8"))

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> SecClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
