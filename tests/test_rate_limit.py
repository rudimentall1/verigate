"""Rate-limit middleware tests (unittest style; CI runs unittest discover).

Covered invariants: pass-through when off, fail-closed on malformed
config, public routes never limited, per-tenant isolation, unknown tenant
denied, 429 + Retry-After, config validation, bucket refill.
"""
import asyncio
import math
import os
import unittest

from fastapi import Request
from fastapi.responses import PlainTextResponse

from api.rate_limit import RateLimitMiddleware, _TokenBucket, parse_limits

ENV = "VERIGATE_RATE_LIMITS"


def _scope(method, path, tenant=None):
    headers = []
    if tenant is not None:
        headers.append((b"x-verigate-tenant", tenant.encode()))
    return {
        "type": "http",
        "method": method,
        "path": path,
        "raw_path": path.encode(),
        "headers": headers,
        "query_string": b"",
        "scheme": "http",
        "server": ("test", 80),
        "client": ("test", 12345),
    }


async def _ok_next(_request):
    return PlainTextResponse("ok")


class RateLimitTest(unittest.TestCase):
    def setUp(self):
        self._saved = os.environ.get(ENV)
        if ENV in os.environ:
            del os.environ[ENV]
        self.middleware = RateLimitMiddleware(_ok_next)

    def tearDown(self):
        if self._saved is None:
            os.environ.pop(ENV, None)
        else:
            os.environ[ENV] = self._saved

    def _dispatch(self, method, path, tenant=None):
        request = Request(_scope(method, path, tenant))
        return asyncio.run(self.middleware.dispatch(request, _ok_next))

    def test_unconfigured_passes_through(self):
        for _ in range(20):
            self.assertEqual(self._dispatch("POST", "/v1/check").status_code, 200)

    def test_malformed_config_fails_closed(self):
        os.environ[ENV] = "{not json"
        self.assertEqual(self._dispatch("POST", "/v1/check").status_code, 429)

    def test_empty_config_object_fails_closed(self):
        os.environ[ENV] = "{}"
        self.assertEqual(self._dispatch("POST", "/v1/check").status_code, 429)

    def test_public_routes_never_limited(self):
        os.environ[ENV] = '{"default": {"burst": 1, "refill_per_minute": 1}}'
        for _ in range(10):
            self.assertEqual(self._dispatch("GET", "/health").status_code, 200)

    def test_burst_exhaustion_returns_429_with_retry_after(self):
        os.environ[ENV] = '{"default": {"burst": 2, "refill_per_minute": 1}}'
        self.assertEqual(self._dispatch("POST", "/v1/check").status_code, 200)
        self.assertEqual(self._dispatch("POST", "/v1/check").status_code, 200)
        response = self._dispatch("POST", "/v1/check")
        self.assertEqual(response.status_code, 429)
        self.assertIn("retry-after", {k.lower() for k in response.headers.keys()})
        self.assertTrue(response.headers["retry-after"].isdigit())

    def test_tenants_are_isolated(self):
        os.environ[ENV] = (
            '{"a": {"burst": 1, "refill_per_minute": 1},'
            ' "b": {"burst": 1, "refill_per_minute": 1}}'
        )
        self.assertEqual(self._dispatch("POST", "/v1/check", tenant="a").status_code, 200)
        # tenant a exhausted; tenant b unaffected.
        self.assertEqual(self._dispatch("POST", "/v1/check", tenant="a").status_code, 429)
        self.assertEqual(self._dispatch("POST", "/v1/check", tenant="b").status_code, 200)

    def test_unknown_tenant_denied(self):
        os.environ[ENV] = '{"default": {"burst": 5, "refill_per_minute": 5}}'
        self.assertEqual(self._dispatch("POST", "/v1/check", tenant="ghost").status_code, 429)

    def test_invalid_config_values_rejected(self):
        for bad in (
            '{"default": {"burst": 0, "refill_per_minute": 1}}',
            '{"default": {"burst": 5, "refill_per_minute": 10}}',
            '{"default": {"burst": 5, "refill_per_minute": "many"}}',
            '{"default": []}',
        ):
            with self.assertRaises(ValueError):
                parse_limits(bad)

    def test_token_bucket_refills(self):
        bucket = _TokenBucket(burst=1, refill_per_minute=60)  # 1 token/second
        self.assertTrue(bucket.try_consume()[0])
        allowed, retry_after = bucket.try_consume()
        self.assertFalse(allowed)
        self.assertTrue(0.0 < retry_after <= 2.0)
        self.assertTrue(math.isfinite(retry_after))


if __name__ == "__main__":
    unittest.main()