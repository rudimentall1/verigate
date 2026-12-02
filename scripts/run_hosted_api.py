"""Hosted Verigate API launcher (Day 3+4: port 8001 + rate limiting).

Wraps the existing api.main:app without modifying it, adding the
per-tenant RateLimitMiddleware on top. Runs on port 8001 (port 8000 is
held by an unrelated service; see PR #95 and deploy/GENSYN2-DEPLOY.md).

Fail-closed: an invalid VERIGATE_RATE_LIMITS value is refused at startup
(fast failure with a clear error, not a silent open door).

Usage:
  python3 scripts/run_hosted_api.py              # port 8001
  PORT=9001 python3 scripts/run_hosted_api.py    # custom port
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from api.rate_limit import parse_limits  # noqa: E402


def main() -> None:
    raw = os.environ.get("VERIGATE_RATE_LIMITS", "")
    if raw:
        try:
            parse_limits(raw)
        except ValueError as exc:
            print(f"refusing to start: {exc}", file=sys.stderr)
            sys.exit(2)

    import uvicorn  # noqa: E402

    from api.main import app  # noqa: E402
    from api.rate_limit import RateLimitMiddleware  # noqa: E40

    app.add_middleware(RateLimitMiddleware)
    port = int(os.environ.get("PORT", "8001"))
    uvicorn.run(app, host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()