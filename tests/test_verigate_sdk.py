"""VerigateGuard five-line SDK tests (Day 7).

The guard is tested against a stubbed VerigateClient — no network, no
API. The security invariants (from AGENTS.md): False means no execution,
always — transport failure, denial, or non-executable consumption.
"""
from __future__ import annotations

import pytest

from integrations.verigate_sdk import VerigateGuard


class _StubClient:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = []

    def authorize_and_consume(self, request):
        self.calls.append(request)
        if self.error is not None:
            raise self.error
        return self.result


def _guard(client) -> VerigateGuard:
    g = VerigateGuard.__new__(VerigateGuard)
    from integrations.http_client import VerigateError

    g._agent_id = "test-agent"
    g._capability_id = "cap-test"
    g._client = client
    g.last_result = None
    g._error_cls = VerigateError
    return g


def test_allowed_and_consumed_returns_true():
    g = _guard(_StubClient(result={"authorized": True, "consumption": {"execute": True}}))
    assert g("usdc.transfer", "usdc:base", "pay invoice") is True
    assert g.last_result is not None


def test_denied_returns_false():
    g = _guard(_StubClient(result={"authorized": False, "consumption": {}}))
    assert g("usdc.transfer", "usdc:base", "pay invoice") is False


def test_transport_error_fails_closed():
    from integrations.http_client import VerigateError

    g = _guard(_StubClient(error=VerigateError("connection refused")))
    assert g("usdc.transfer", "usdc:base", "pay invoice") is False
    assert g.last_result is None


def test_consume_denied_returns_false():
    g = _guard(_StubClient(result={"authorized": True, "consumption": {"execute": False}}))
    assert g("usdc.transfer", "usdc:base", "pay invoice") is False


def test_intent_signature_bound_to_request():
    client = _StubClient(result={"authorized": False, "consumption": {}})
    g = _guard(client)
    g("mcp.tool.call", "demo.tool", "test purpose")
    request = client.calls[0]
    assert request["agent_signature"]
    assert request["capability_id"] == "cap-test"
    assert request["intent_id"].startswith("test-agent-")