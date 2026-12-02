"""Verigate session-channel adapter (MPP-style).

A session channel pre-authorizes a spending limit once, then streams many
small payments off-chain inside the session, and settles on-chain at close.
The adapter binds the exact channel parameters into a signed ActionIntent;
ExecutionRouter validates that binding and consumes the one-time
ExecutionAuthorization before the channel can be used. Stream amounts count
against the pre-authorized limit and never exceed it. This module does not
move funds; the settlement callback receives the final channel record for
on-chain dispatch. Requests are never retried automatically.
"""

from __future__ import annotations

import hashlib
import json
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


def json_dumps_compact(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def channel_digest(channel: dict[str, Any]) -> str:
    if not isinstance(channel, dict):
        raise SessionChannelError("channel must be a dict")
    try:
        encoded = json_dumps_compact(channel)
    except (TypeError, ValueError) as exc:
        raise SessionChannelError(f"channel is not canonical JSON: {exc}") from exc
    return hashlib.sha256(encoded).hexdigest()


def validate_channel_params(*, agent_id: str, payee: str, network: str, limit: int, lifetime: float) -> None:
    if not isinstance(agent_id, str) or not agent_id.strip():
        raise SessionChannelError("agent_id is required")
    if not isinstance(payee, str) or not payee.strip():
        raise SessionChannelError("payee is required")
    if not isinstance(network, str) or not network.strip():
        raise SessionChannelError("network is required")
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise SessionChannelError("limit must be an integer (USDC units)")
    if limit < MIN_CHANNEL_LIMIT or limit > MAX_CHANNEL_LIMIT:
        raise SessionChannelError(f"limit must be between {MIN_CHANNEL_LIMIT} and {MAX_CHANNEL_LIMIT} USDC units")
    if isinstance(lifetime, bool) or not isinstance(lifetime, float) or not math.isfinite(lifetime) or lifetime <= 0:
        raise SessionChannelError("lifetime must be a finite positive number of seconds")
    if lifetime > MAX_CHANNEL_LIFETIME_SECONDS:
        raise SessionChannelError(f"lifetime must not exceed {MAX_CHANNEL_LIFETIME_SECONDS} seconds")


def action_for_channel(
    *,
    agent_id: str,
    payee: str,
    network: str,
    limit: int,
    lifetime: float,
    intent_id: str | None = None,
    timestamp: float | None = None,
):
    """Create the exact action the agent signs before pre-authorization."""
    from core.models import ActionIntent

    validate_channel_params(agent_id=agent_id, payee=payee, network=network, limit=limit, lifetime=lifetime)
    if intent_id is not None and (not isinstance(intent_id, str) or not intent_id.strip()):
        raise SessionChannelError("intent_id must be a non-empty string when provided")
    if timestamp is not None and (
        not isinstance(timestamp, (int, float)) or isinstance(timestamp, bool) or not math.isfinite(timestamp) or timestamp <= 0
    ):
        raise SessionChannelError("timestamp must be a finite positive Unix timestamp")
    channel = {
        "type": "session_channel",
        "agent_id": agent_id,
        "payee": payee,
        "network": network,
        "limit": limit,
        "lifetime_seconds": lifetime,
    }
    digest = channel_digest({k: v for k, v in channel.items() if k != "agent_id"})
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
        **({"intent_id": intent_id} if intent_id is not None else {}),
        **({"timestamp": float(timestamp)} if timestamp is not None else {}),
    )


class SessionChannelExecutionAdapter:
    """ExecutionRouter adapter: verify the signed binding, then let the router
    consume the one-time authorization before the channel opens.

    The router's generic callback is deliberately ignored: the channel can
    only be opened for the exact parameters that were signed.
    """

    execution_external_state_scope = "none"
    execution_enforcement_scope = "direct"

    def __init__(self, *, payee: str, network: str, limit: int, lifetime: float) -> None:
        validate_channel_params(agent_id="adapter", payee=payee, network=network, limit=limit, lifetime=lifetime)
        self.payee = payee
        self.network = network
        self.limit = limit
        self.lifetime = lifetime
        self._binding = {
            "type": "session_channel",
            "payee": payee,
            "network": network,
            "limit": limit,
            "lifetime_seconds": lifetime,
        }
        self.channel_sha256 = channel_digest(self._binding)

    def validate(self, authorization: dict[str, Any]) -> tuple[bool, str]:
        try:
            payload = authorization["payload"]
            action = payload["action"]
            details = action["metadata"]["session_channel"]
        except (KeyError, TypeError):
            return False, "authorization is missing the session-channel binding"
        if not isinstance(action, dict) or not isinstance(details, dict):
            return False, "session-channel authorization binding has an invalid shape"
        if action.get("action_type") != ACTION_TYPE or action.get("purpose") != PURPOSE:
            return False, "authorization is not for a session-channel action"
        if action.get("target") != self.payee:
            return False, "authorized payee differs from the channel"
        if action.get("resource") != self.network:
            return False, "authorized network differs from the channel"
        if details.get("payee") != self.payee or details.get("network") != self.network:
            return False, "session-channel binding differs from the channel"
        if details.get("limit") != self.limit or details.get("lifetime_seconds") != self.lifetime:
            return False, "session-channel limit or lifetime differs from the authorized action"
        if details.get("channel_sha256") != self.channel_sha256:
            return False, "session-channel digest differs from the authorized action"
        return True, "session-channel parameters match the signed action"

    def execute_after_consume(self, authorization: dict[str, Any], side_effect: Callable[[dict[str, Any]], Any]) -> Any:
        # Called by ExecutionRouter only after signature, adapter and one-time
        # nonce checks have succeeded. The side_effect callback receives the
        # exact authorized channel record.
        return side_effect(
            {
                "payee": self.payee,
                "network": self.network,
                "limit": self.limit,
                "lifetime_seconds": self.lifetime,
                "channel_sha256": self.channel_sha256,
            }
        )

    def consume(self, authorization: dict[str, Any]) -> tuple[bool, str]:
        raise RuntimeError("Verigate ExecutionRouter must own one-time authorization consumption")

    def execute(self, authorization: dict[str, Any], side_effect: Callable[[dict[str, Any]], Any]) -> Any:
        raise RuntimeError("call ExecutionRouter.execute(); direct adapter execution is disabled")


class SessionChannelState:
    """In-memory channel ledger: stream payments off-chain against the
    pre-authorized limit, then settle once on-chain at close.

    The state is intentionally minimal and deterministic: the same stream of
    payments always produces the same settlement record, so evidence can be
    verified offline.
    """

    def __init__(self, *, payee: str, network: str, limit: int, lifetime: float, opened_at: float) -> None:
        validate_channel_params(agent_id="state", payee=payee, network=network, limit=limit, lifetime=lifetime)
        if not math.isfinite(opened_at) or opened_at <= 0:
            raise SessionChannelError("opened_at must be a finite positive Unix timestamp")
        self.payee = payee
        self.network = network
        self.limit = limit
        self.lifetime = lifetime
        self.opened_at = opened_at
        self.streamed = 0
        self._closed = False
        self._payments: list[dict[str, Any]] = []

    def stream(self, amount: int, at: float) -> int:
        """Stream one off-chain payment; returns total streamed after it."""
        if self._closed:
            raise SessionChannelError("channel is closed")
        if isinstance(amount, bool) or not isinstance(amount, int):
            raise SessionChannelError("amount must be an integer (USDC units)")
        if amount <= 0:
            raise SessionChannelError("amount must be positive")
        if not math.isfinite(at) or at < self.opened_at:
            raise SessionChannelError("payment timestamp must be at or after channel open")
        if at > self.opened_at + self.lifetime:
            raise SessionChannelError("payment exceeds the channel lifetime; channel must be closed and settled")
        if len(self._payments) >= MAX_STREAM_ITEMS:
            raise SessionChannelError("stream item limit reached; channel must be closed and settled")
        if self.streamed + amount > self.limit:
            raise SessionChannelError(
                f"payment would exceed the pre-authorized limit ({self.streamed + amount} > {self.limit}); BLOCKED"
            )
        self.streamed += amount
        self._payments.append({"amount": amount, "at": at})
        return self.streamed

    def close(self, at: float) -> dict[str, Any]:
        """Close the channel and produce the deterministic settlement record."""
        if self._closed:
            raise SessionChannelError("channel is already closed")
        if not math.isfinite(at) or at < self.opened_at:
            raise SessionChannelError("close timestamp must be at or after channel open")
        self._closed = True
        record = {
            "payee": self.payee,
            "network": self.network,
            "limit": self.limit,
            "lifetime_seconds": self.lifetime,
            "opened_at": self.opened_at,
            "closed_at": at,
            "streamed_total": self.streamed,
            "payment_count": len(self._payments),
        }
        record["settlement_sha256"] = channel_digest(record)
        return record