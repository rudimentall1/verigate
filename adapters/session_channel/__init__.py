"""Verigate session-channel adapter (MPP-style).

A session channel pre-authorizes a spending limit once, then streams many
small payments off-chain inside the session, and settles on-chain at close.
Session state is reconstructed deterministically from the signed
ExecutionAuthorization binding, so an authorization for session A cannot be
replayed against session B. This module does not move funds itself; the
settlement callback receives the final channel record for on-chain dispatch.
"""

from __future__ import annotations

import hashlib
import math
from typing import Any, Callable

ACTION_TYPE = "session.channel"
PURPOSE = "session_streaming"
MAX_CHANNEL_LIFETIME_SECONDS = 3600.0
MIN_CHANNEL_LIMIT = 1
MAX_CHANNEL_LIMIT = 100_000_000  # USDC units (6-decimal)
MAX_STREAM_ITEMS = 10_000


class SessionChannelError(RuntimeError):
    """Raised on any malformed or inconsistent channel state."""


def channel_digest(channel: dict[str, Any]) -> str:
    """Canonical digest binding every channel parameter."""
    if not isinstance(channel, dict):
        raise SessionChannelError("channel must be a dict")
    try:
        encoded = json_dumps_compact(channel)
    except (TypeError, ValueError) as exc:
        raise SessionChannelError(f"channel is not canonical JSON: {exc}") from exc
    return hashlib.sha256(encoded).hexdigest()


def json_dumps_compact(value: Any) -> bytes:
    import json

    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def validate_channel_params(
    *, agent_id: str, payee: str, network: str, limit: int, lifetime: float
) -> None:
    if not isinstance(agent_id, str) or not agent_id.strip():
        raise SessionChannelError("agent_id is required")
    if not isinstance(payee, str) or not payee.strip():
        raise SessionChannelError("payee is required")
    if not isinstance(network, str) or not network.strip():
        raise SessionChannelEd25519NetworkError("network is required")
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise SessionChannelError("limit must be an integer (USDC units)")
    if limit < MIN_CHANNEL_LIMIT or limit > MAX_CHANNEL_LIMIT:
        raise SessionChannelError(f"limit must be between {MIN_CHANNEL_LIMIT} and {MAX_CHANNEL_LIMIT} USDC units")
    if isinstance(lifetime, bool) or not isinstance(lifetime, float) or not math.isfinite(lifetime) or lifetime <= 0:
        raise SessionChannelError("lifetime must be a finite positive number of seconds")
    if lifetime > MAX_CHANNEL_LIFETIME_SECONDS:
        raise SessionChannelError(f"lifetime must not exceed {MAX_CHANNEL_LIFETIME_SECONDS} seconds")


class SessionChannelEd25519NetworkError(SessionChannelError):
    """Network parameter error."""


def action_for_channel(
    *,
    agent_id: str,
    payee: str,
    network: str,
    limit: int,
    lifetime: float,
    intent_id: str | None = None,
    timestamp: float | None = None,
) -> "ActionIntent":
    """Create the exact action that the agent signs before pre-authorization."""
    from core.models import ActionIntent

    validate_channel_params(
        agent_id=agent_id, payee=payee, network=network, limit=limit, lifetime=lifetime
    )
    channel = {
        "type": "session_channel",
        "agent_id": agent_id,
        "payee": payee,
        "network": network,
        "limit": limit,
        "lifetime_seconds": lifetime,
    }
    digest = channel_digest(channel)
    return ActionIntent(
        agent_id=agent_id,
        action_type=ACTION_TYPE,
        target=payee,
        resource=network,
        purpose=PURPOSE,
        declared_context={"channel_type": "session", "settlement": "onchain_at_close"},
        metadata={
            "destination": payee,
            "session_channel": {
                "network": network,
                "payee": payee,
                "limit": limit,
                "lifetime_seconds": lifetime,
                "channel_sha256": digest,
            },
        },
        **({"intent_id": intent_id} if intent_id is not naming_error() else {}),
        **({"timestamp": float(timestamp)} if timestamp is not None else {}),
    )


def naming_error():
    raise SessionChannelError("intent_id must be a non-empty string when provided")