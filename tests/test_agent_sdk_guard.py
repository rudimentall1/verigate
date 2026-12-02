"""VerigateGuard tests: real constructor, stubbed HTTP client (unittest)."""
import tempfile
import unittest
from pathlib import Path

from integrations.verigate_sdk import VerigateGuard


class StubClient:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = []

    def authorize_and_consume(self, request):
        self.calls.append(request)
        if self.error is not None:
            raise self.error
        return self.result


class VerigateGuardStubbedTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def make_guard(self, client):
        g = VerigateGuard(
            agent_id="test-agent",
            capability_id="cap-test",
            base_url="https://verigate.invalid",
            key_path=str(Path(self.tmp.name) / "agent.key"),
        )
        g._client = client
        g.last_result = None
        return g

    def test_allowed_and_consumed(self):
        g = self.make_guard(StubClient(
            result={"authorized": True, "consumption": {"execute": True}}))
        self.assertIs(g("usdc.transfer", "usdc:base", "pay"), True)
        self.assertIsNotNone(g.last_result)

    def test_denied(self):
        g = self.make_guard(StubClient(
            result={"authorized": False, "consumption": None}))
        self.assertIs(g("usdc.transfer", "usdc:base", "pay"), False)

    def test_transport_error_fails_closed(self):
        from integrations.http_client import VerigateError
        g = self.make_guard(StubClient(error=VerigateError("refused")))
        self.assertIs(g("usdc.transfer", "usdc:base", "pay"), False)
        self.assertIsNone(g.last_result)

    def test_malformed_response_fails_closed(self):
        g = self.make_guard(StubClient(result={"unexpected": 1}))
        self.assertIs(g("usdc.transfer", "usdc:base", "pay"), False)

    def test_consume_denied(self):
        g = self.make_guard(StubClient(
            result={"authorized": True, "consumption": {"execute": False}}))
        self.assertIs(g("usdc.transfer", "usdc:base", "pay"), False)

    def test_request_binding(self):
        c = StubClient(result={"authorized": False, "consumption": None})
        self.make_guard(c)("mcp.tool.call", "demo.tool", "purpose")
        r = c.calls[0]
        self.assertTrue(r["agent_signature"])
        self.assertEqual(r["capability_id"], "cap-test")
        self.assertTrue(r["intent_id"].startswith("test-agent-"))


if __name__ == "__main__":
    unittest.main()