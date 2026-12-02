"""Per-tenant token-bucket rate limiting for the hosted API.

Off by default (no VERIGATE_RATE_LIMITS -> pass-through). When set, each
tenant gets a token bucket: burst capacity, refill_per_minute refill.
Malformed config denies all non-public requests (fail-closed, mirrors
api/auth.py). Public routes are never limited (auditor availability).
"""
from __future__ import annotations

import json
import math
import os
import threading
import time

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from api.auth import PUBLIC_ROUTES

_ENV = "VERIGATE_RATE_LIMITS"


class _TokenBucket:
    __slots__ = ("burst", "refill", "tokens", "last", "_lock")

    def __init__(self, burst: int, refill_per_minute: float):
        self.burst = burst
        self.refill = refill_per_minute / 60.0
        self.tokens = float(burst)
        self.last = time.monotonic()
        self._lock = threading.Lock()

    def try_consume(self) -> tuple[bool, float]:
        with self._lock:
            now = time.monotonic()
            elapsed = now - self.last
            self.last = now
            self.tokens = min(self.burst, self.tokens + elapsed * self.refill)
            if self.tokens >= 1.0:
                self.tokens -= 1.0
                return True, 0.0
            if self.refill <= 0:
                return False, math.inf
            return False, (1.0 - self.tokens) / self.refill


def parse_limits(raw: str) -> dict[str, tuple[int, float]]:
    """Parse VERIGATE_RATE_LIMITS JSON; raise ValueError on malformed input."""
    try:
        configured = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{_ENV} is not valid JSON") from exc
    if not isinstance(configured, dict) or not configured:
        raise ValueError(f"{_ENV} must be a non-empty JSON object")
    limits: dict[str, tuple[int, float]] = {}
    for tenant_id, entry in configured.items():
        if not isinstance(tenant_id, str) or not tenant_id or not isinstance(entry, dict):
            raise ValueError("rate-limit entries must be tenant -> object")
        burst = entry.get("burst")
        refill = entry.get("refill_per_minute")
        ok_burst = isinstance(burst, int) and not isinstance(burst, bool) and burst > 0
        ok_refill = (
            isinstance(refill, (int, float))
            and not isinstance(refill, bool)
            and math.isfinite(refill)
            and 0 < refill <= burst
        )
        if not ok_burst or not ok_refill:
            raise ValueError(f"invalid burst/refill_per_minute for {tenant_id!r}")
        limits[tenant_id] = (burst, float(refill))
    return limits


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Fail-closed per-tenant token buckets. Unconfigured -> pass-through.

    Unknown tenant (no bucket) is denied: default-deny, consistent with
    auth behavior. Re-reads env each request so operators and tests can
    toggle without a process restart.
    """

    def __init__(self, app):
        super().__init__(app)
        self._buckets: dict[str, _TokenBucket] = {}

    def _tenant(self, request: Request) -> str:
        from api.tenancy import DEFAULT_TENANT, TENANT_HEADER

        tenant_id = request.headers.get(TENANT_HEADER, DEFAULT_TENANT).strip() or DEFAULT_TENANT
        return tenant_id

    async def dispatch(self, request: Request, call_next):
        if (request.method, request.url.path) in PUBLIC_ROUTES:
            return await call_next(request)
        raw = os.environ.get(_ENV, "")
        if not raw:
            return await call_next(request)
        try:
            limits = parse_limits(raw)
        except ValueError:
            # Fail closed: a typo'd config must never silently open the API.
            return JSONResponse(
                {"detail": "rate limiting is misconfigured; access is denied"},
                status_code=429,
            )
        tenant_id = self._tenant(request)
        entry = limits.get(tenant_id)
        if entry is None:
            return JSONResponse(
                {"detail": "no rate limit configured for tenant; access is denied"},
                status_code=429,
            )
        bucket = self._buckets.get(tenant_id)
        if bucket is None or (bucket.burst, bucket.refill * 60.0) != entry:
            bucket = _TokenBucket(*entry)
            self._buckets[tenant_id] = bucket
        allowed, retry_after = bucket.try_consume()
        if not allowed:
            retry_seconds = math.ceil(retry_after) if math.isfinite(retry_after) else 60
            return JSONResponse(
                {"detail": "rate limit exceeded"},
                status_code=429,
                headers={"Retry-After": str(max(1, retry_seconds))},
            )
        return await call_next(request)