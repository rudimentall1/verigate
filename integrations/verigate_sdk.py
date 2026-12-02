"""Verigate Agent SDK — five-line agent integration (Day 7).

High-level wrapper over integrations.agent_sdk +
integrations.http_client. Existing low-level surfaces are unchanged; this
module only removes boilerplate. Fail-closed like the underlying client:
transport/API errors and denials return False (no authorization, no
execution), and the guard never executes the action unless a one-time
authorization was issued AND consumed.

    from integrations.verigate_sdk import guard

    g = guard(agent_id="paybot", capability_id="cap-usdc",
              base_url="https://api.verigate.io", api_key=os.environ["VG_KEY"])
    if g("usdc.transfer", "usdc:base", "pay invoice #42",
         constraints={"max_amount_usdc": "5"}):
        transfer(...)  # one-time authorization was consumed
"""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

from core.identity import sign_action_intent
from core.models import ActionIntent
from integrations.agent_sdk import load_or_create_agent_key, public_identity
from integrations.http_client import VerigateClient, VerigateError

__all__ = ["VerigateGuard", "guard", "VerigateError"]


class VerigateGuard:
    """Callable authorization guard for one agent + capability."""

    def __init__(
        self,
        agent_id: str,
        capability_id: str,
        base_url: str,
        api_key: str | None = None,
        tenant_id: str | None = None,
        timeout: float = 10.0,
        key_path: str | None = None,
    ):
        key_path = key_path or os.environ.get(
            "VERIGATE_AGENT_KEY", "~/.config/verigate/agent.key"
        )
        self._key = load_or_create_agent_key(Path(key_path).expanduser())
        self._identity = public_identity(self._key, agent_id)
        self._agent_id = agent_id
        self._capability_id = capability_id
        self._client = VerigateClient(
            base_url,
            api_key=api_key or os.environ.get("VERIGATE_API_KEY"),
            tenant_id=tenant_id or os.environ.get("VERIGATE_TENANT_ID"),
            timeout=timeout,
        )
        self.last_result: dict[str, Any] | None = None

    def __call__(
        self,
        action_type: str,
        target: str,
        purpose: str,
        resource: str | None = None,
        constraints: dict[str, Any] | None = None,
        context: dict[str, Any] | None = None,
    ) -> bool:
        """Return True only if ALLOWed, consumed, and executable now.

        False means: not authorized, not consumable, malformed response,
        or transport/API failure — the protected action must not run in
        every one of those cases.
        """
        intent = ActionIntent(
            agent_id=self._agent_id,
            action_type=action_type,
            target=target,
            resource=resource or target,
            purpose=purpose,
            declared_context=context or {},
            constraints=constraints or {},
            intent_id=f"{self._agent_id}-{int(time.time() * 1000)}",
        )
        signed_request = {
            "identity_id": self._identity["identity_id"],
            "capability_id": self._capability_id,
            "agent_id": self._agent_id,
            "agent_signature": sign_action_intent(
                intent, self._identity["identity_id"], self._key
            ),
            **intent.as_dict(),
        }
        try:
            result = self._client.authorize_and_consume(signed_request)
        except VerigateError:
            self.last_result = None
            return False  # fail closed: no authorization, no execution
        if not isinstance(result, dict) or result.get("authorized") is not True:
            self.last_result = result if isinstance(result, dict) else None
            return False
        consumption = result.get("consumption")
        self.last_result = result  # receipt evidence for audit
        return isinstance(consumption, dict) and consumption.get("execute") is True


def guard(
    agent_id: str,
    capability_id: str,
    base_url: str | None = None,
    **kwargs: Any,
) -> VerigateGuard:
    """Convenience constructor (base_url defaults to VERIGATE_BASE_URL)."""
    return VerigateGuard(
        agent_id=agent_id,
        capability_id=capability_id,
        base_url=base_url or os.environ.get("VERIGATE_BASE_URL"),
        **kwargs,
    )