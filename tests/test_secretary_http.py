"""SecClient: User-Agent, rate limit, retries, cache. All offline (httpx.MockTransport)."""

import itertools

import httpx
import pytest

from suits_of_armor import config
from suits_of_armor.secretary.http import RateLimiter, SecClient, SecHttpError

UA = "Test Client test@example.invalid"  # placeholder for tests only; never a real contact


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def make_client(handler, tmp_path, clock=None, **kw):
    clock = clock or FakeClock()
    return SecClient(
        UA, cache_dir=tmp_path / "http", transport=httpx.MockTransport(handler),
        clock=clock, sleep=clock.sleep, **kw,
    ), clock


def test_refuses_without_user_agent(monkeypatch):
    monkeypatch.delenv(config.SEC_USER_AGENT_ENV, raising=False)
    with pytest.raises(RuntimeError, match="SEC_USER_AGENT"):
        SecClient()


def test_user_agent_comes_from_env(monkeypatch, tmp_path):
    monkeypatch.setenv(config.SEC_USER_AGENT_ENV, UA)
    seen = {}

    def handler(request):
        seen["ua"] = request.headers["User-Agent"]
        return httpx.Response(200, content=b"ok")

    c = SecClient(cache_dir=tmp_path, transport=httpx.MockTransport(handler))
    c.get_bytes("https://www.sec.gov/x")
    assert seen["ua"] == UA


def test_rate_above_project_limit_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="D1"):
        SecClient(UA, cache_dir=tmp_path, max_per_second=config.SEC_MAX_REQUESTS_PER_SECOND + 1)


def test_rate_limiter_spaces_calls():
    clock = FakeClock()
    limiter = RateLimiter(5, clock=clock, sleep=clock.sleep)
    for _ in range(11):
        limiter.acquire()
    # 11 calls at 5 per second need at least 10 intervals of 0.2 s.
    assert clock.now == pytest.approx(2.0)


def test_client_never_exceeds_limit_across_urls(tmp_path):
    times = []
    clock = FakeClock()

    def handler(request):
        times.append(clock.now)
        return httpx.Response(200, content=b"x")

    c, _ = make_client(handler, tmp_path, clock=clock)
    for i in range(20):
        c.get_bytes(f"https://www.sec.gov/{i}")
    gaps = [b - a for a, b in itertools.pairwise(times)]
    assert min(gaps) >= 1 / config.SEC_MAX_REQUESTS_PER_SECOND - 1e-9


def test_cache_means_rerun_makes_no_request(tmp_path):
    calls = []

    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(200, content=b"body")

    c, _ = make_client(handler, tmp_path)
    assert c.get_bytes("https://www.sec.gov/a") == b"body"
    c2, _ = make_client(handler, tmp_path)  # a fresh client, same cache folder
    assert c2.get_bytes("https://www.sec.gov/a") == b"body"
    assert len(calls) == 1 and c2.requests_made == 0
    # the sidecar records the original URL
    assert any(p.read_text() == "https://www.sec.gov/a" for p in (tmp_path / "http").glob("*.url"))


def test_refresh_bypasses_cache_and_updates_it(tmp_path):
    bodies = iter([b"old", b"new"])
    c, _ = make_client(lambda r: httpx.Response(200, content=next(bodies)), tmp_path)
    assert c.get_bytes("https://www.sec.gov/a") == b"old"
    assert c.get_bytes("https://www.sec.gov/a", refresh=True) == b"new"
    assert c.get_bytes("https://www.sec.gov/a") == b"new"


def test_use_cache_false_writes_nothing(tmp_path):
    c, _ = make_client(lambda r: httpx.Response(200, content=b"x"), tmp_path)
    c.get_bytes("https://www.sec.gov/a", use_cache=False)
    assert not (tmp_path / "http").exists() or not list((tmp_path / "http").iterdir())


def test_retries_on_429_and_5xx_then_succeeds(tmp_path):
    statuses = iter([429, 503, 200])

    def handler(request):
        code = next(statuses)
        return httpx.Response(code, content=b"done" if code == 200 else b"")

    c, clock = make_client(handler, tmp_path, backoff_base=1.0)
    assert c.get_bytes("https://www.sec.gov/a") == b"done"
    assert c.requests_made == 3
    assert 1.0 in clock.sleeps and 2.0 in clock.sleeps  # exponential backoff


def test_retry_after_header_is_honored(tmp_path):
    responses = iter([httpx.Response(429, headers={"Retry-After": "7"}), httpx.Response(200, content=b"ok")])
    c, clock = make_client(lambda r: next(responses), tmp_path)
    c.get_bytes("https://www.sec.gov/a")
    assert 7.0 in clock.sleeps


def test_gives_up_after_max_retries(tmp_path):
    c, _ = make_client(lambda r: httpx.Response(503), tmp_path, max_retries=2)
    with pytest.raises(SecHttpError) as e:
        c.get_bytes("https://www.sec.gov/a")
    assert e.value.status == 503 and c.requests_made == 3


def test_404_is_not_retried(tmp_path):
    c, _ = make_client(lambda r: httpx.Response(404), tmp_path)
    with pytest.raises(SecHttpError):
        c.get_bytes("https://www.sec.gov/missing")
    assert c.requests_made == 1


def test_network_error_is_retried(tmp_path):
    attempts = {"n": 0}

    def handler(request):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise httpx.ConnectError("down", request=request)
        return httpx.Response(200, content=b"ok")

    c, _ = make_client(handler, tmp_path)
    assert c.get_bytes("https://www.sec.gov/a") == b"ok"
