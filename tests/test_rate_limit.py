"""Rate-limit middleware tests (fail-closed, isolation, public routes)."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.rate_limit import RateLimitMiddleware, _TokenBucket, parse_limits


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    monkeypatch.delenv("VERIGATE_RATE_LIMITS", raising=False)
    yield
    monkeypatch.delenv("VERIGATE_RATE_LIMITS", raising=False)


def _client() -> TestClient:
    app = FastAPI()
    app.add_middleware(RateLimitMiddleware)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/v1/check")
    def check():
        return {"decision": "BLOCK"}

    return TestClient(app)


def test_unconfigured_passes_through():
    client = _client()
    for _ in range(20):
        assert client.post("/v1/check").status_code == 200


def test_malformed_config_fails_closed(monkeypatch):
    monkeypatch.setenv("VERIGATE_RATE_LIMITS", "{not json")
    assert _client().post("/v1/check").status_code == 429


def test_empty_object_fails_closed(monkeypatch):
    monkeypatch.setenv("VERIGATE_RATE_LIMITS", "{}")
    assert _client().post("/v1/check").status_code == 429


def test_public_routes_never_limited(monkeypatch):
    monkeypatch.setenv(
        "VERIGATE_RATE_LIMITS",
        '{"default": {"burst": 1, "refill_per_minute": 1}}',
    )
    client = _client()
    for _ in range(10):
        assert client.get("/health").status_code == 200


def test_burst_exhaustion_429_with_retry_after(monkeypatch):
    monkeypatch.setenv(
        "VERIGATE_RATE_LIMITS",
        '{"default": {"burst": 2, "refill_per_minute": 1}}',
    )
    client = _client()
    assert client.post("/v1/check").status_code == 200
    assert client.post("/v1/check").status_code == 200
    r = client.post("/v1/check")
    assert r.status_code == 429
    assert r.headers["Retry-After"].isdigit()


def test_tenants_are_isolated(monkeypatch):
    monkeypatch.setenv(
        "VERIGATE_RATE_LIMITS",
        '{"a": {"burst": 1, "refill_per_minute": 1}, "b": {"burst": 1, "refill_per_minute": 1}}',
    )
    client = _client()
    assert client.post("/v1/check", headers={"x-verigate-tenant": "a"}).status_code == 200
    assert client.post("/v1/check", headers={"x-verigate-tenant": "a"}).status_code == 429
    assert client.post("/v1/check", headers={"x-verigate-tenant": "b"}).status_code == 200


def test_unknown_tenant_denied(monkeypatch):
    monkeypatch.setenv(
        "VERIGATE_RATE_LIMITS",
        '{"default": {"burst": 5, "refill_per_minute": 5}}',
    )
    assert (
        _client().post("/v1/check", headers={"x-verigate-tenant": "ghost"}).status_code
        == 429
    )


def test_invalid_values_rejected():
    with pytest.raises(ValueError):
        parse_limits('{"default": {"burst": 0, "refill_per_minute": 1}}')
    with pytest.raises(ValueError):
        parse_limits('{"default": {"burst": 5, "refill_per_minute": 10}}')
    with pytest.raises(ValueError):
        parse_limits('{"default": {"burst": 5, "refill_per_minute": "many"}}')


def test_token_bucket_refills():
    bucket = _TokenBucket(burst=1, refill_per_minute=60)
    assert bucket.try_consume()[0] is True
    allowed, retry = bucket.try_consume()
    assert allowed is False
    assert 0.0 < retry <= 2.0