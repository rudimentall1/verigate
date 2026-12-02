"""VerigateGuard tests (unittest style; CI runs unittest discover).

The guard is tested against a stubbed client — no network, no API.
Invariants (AGENTS.md): False means no execution, always — transport
failure, denial, malformed response, or non-executable consumption.

The original version of this file (PR #99) built guards via
``VerigateGuard.__new__`` without setting ``_identity`/`_key``, so every
test crashed with AttributeError before reaching an assertion — the cause
of the red ``test`` job on main after that merge. Guards here are built
with a real in-memory Ed25519 key and a real public identity via
`agent_sdk.public_identity`, so ``__call__`` follows its actual code path:
sign_action_intent over the ActionIntent.
"""
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from integrations.agent_sdk import public_identity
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


def _guard(client, agent_id="test-agent") -> VerigateGuard:
    """Build a VerigateGuard with a real in-memory key and identity.

    Only the HTTP client is stubbed; everything else (identity, signing)
    is the production code path. No key file is written, no network used.
    """
    guard = VerigateGuard.__new__(VerigateGuard)
    guard._key = Ed25519PrivateKey.generate()
    guard._identity = public_identity(guard._key, agent_id)
    guard._agent_id = agent_id
    guard._capability_id = "cap-test"
    guard._client = client
    guard.last_result = None
    return guard


class VerigateGuardTest(unittest.TestCase):
    def test_allowed_and_consumed_returns_true(self):
        g = _guard(_StubClient(
            result={"authorized": True,
                    "consumption": {"execute": True}}))
        self.assertIs(g("usdc.transfer", "usdc:base", "pay invoice"), True)
        self.assertIsNotNone(g.last_result)

    def test_denied_returns_false(self):
        g = _guard(_StubClient(
            result={"authorized": False, "consumption": None}))
        self.assertIs(g("usdc.transfer", "usdc:base", "pay invoice"), False)

    def test_transport_error_fails_closed(self):
        from integrations.http_client import VerigateError

        g = _guard(_StubClient(error=VerigateError("connection refused")))
        self.assertIs(g("usdc.transfer", "usdc:base", "pay invoice"), False)
        self.assertIsNone(g.last_result)

    def test_malformed_response_fails_closed(self):
        g = _guard(_StubClient(result={"unexpected": "shape"}))
        self.assertIs(g("usdc.transfer", "usdc:base", "pay invoice"), False)

    def test_consume_denied_returns_false(self):
        g = _guard(_StubClient(
            result={"authorized": True, "consumption": {"execute": False}}))
        self.assertIs(g("usdc.transfer", "usdc:base", "pay invoice"), False)

    def test_request_carries_signature_and_binding(self):
        client = _StubClient(result={"authorized": False, "consumption": None})
        g = _guard(client)
        g("mcp.tool.call", "demo.tool", "test purpose")
        request = client.calls[0]
        self.assertTrue(request["agent_signature"])
        self.assertEqual(request["identity_id"], g._identity["identity_id"])
        self.assertEqual(request["capability_id"], "cap-test")
        self.assertTrue(request["intent_id"].startswith("test-agent-"))


if __name__ == "__main__":
    unittest.main()
