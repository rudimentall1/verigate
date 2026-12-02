import unittest

from adapters.session_channel import (
    ACTION_TYPE,
    PURPOSE,
    SessionChannelError,
    SessionChannelExecutionAdapter,
    SessionChannelState,
    action_for_channel,
    channel_digest,
    validate_channel_params,
)

PAYEE = "0x1111111111111111111111111111111111111111"
NETWORK = "base-sepolia"
LIMIT = 1000000
LIFE = 600.0


class SessionChannelTest(unittest.TestCase):
    def setUp(self):
        self.adapter = SessionChannelExecutionAdapter(payee=PAYEE, network=NETWORK, limit=LIMIT, lifetime=LIFE)
        self.state = SessionChannelState(payee=PAYEE, network=NETWORK, limit=1000, lifetime=LIFE, opened_at=100.0)

    def _auth(self, **over):
        meta = {
            "network": NETWORK, "payee": PAYEE, "limit": LIMIT,
            "lifetime_seconds": LIFE, "channel_sha256": self.adapter.channel_sha256,
        }
        meta.update(over.pop("meta", {}))
        action = {"action_type": ACTION_TYPE, "purpose": PURPOSE, "target": PAYEE, "resource": NETWORK, "metadata": {"session_channel": meta}}
        action.update(over.pop("action", {}))
        return {"payload": {"action": action}}

    def test_digest_deterministic(self):
        a = channel_digest({"type": "t", "limit": 5})
        b = channel_digest({"limit": 5, "type": "t"})
        self.assertEqual(a, b)
        with self.assertRaises(SessionChannelError):
            channel_digest("x")

    def test_params_fail_closed(self):
        for kw in ({"limit": 10.5}, {"limit": 100, "lifetime": 7200.0}, {"agent_id": " "}):
            args = dict(agent_id="a", payee=PAYEE, network=NETWORK, limit=100, lifetime=LIFE)
            args.update(kw)
            with self.assertRaises(SessionChannelError):
                validate_channel_params(**args)
        with self.assertRaises(SessionChannelError):
            action_for_channel(agent_id="a", payee=PAYEE, network=NETWORK, limit=100, lifetime=LIFE, intent_id=" ")

    def test_valid_binding_passes(self):
        ok, reason = self.adapter.validate(self._auth())
        self.assertTrue(ok, reason)

    def test_tampered_limit_rejected(self):
        ok, reason = self.adapter.validate(self._auth(meta={"limit": LIMIT + 1}))
        self.assertFalse(ok)
        self.assertIn("limit", reason)

    def test_wrong_action_type_rejected(self):
        self.assertFalse(self.adapter.validate(self._auth(action={"action_type": "other"}))[0])

    def test_direct_execution_disabled(self):
        with self.assertRaises(RuntimeError):
            self.adapter.execute(self._auth(), lambda r: r)

    def test_execute_after_consume(self):
        rec = self.adapter.execute_after_consume(self._auth(), lambda r: r)
        self.assertEqual((rec["limit"], rec["channel_sha256"]), (LIMIT, self.adapter.channel_sha256))

    def test_stream_within_limit(self):
        self.assertEqual(self.state.stream(400, 110.0), 400)
        self.assertEqual(self.state.stream(600, 120.0), 1000)

    def test_stream_over_limit_blocked(self):
        self.state.stream(700, 110.0)
        with self.assertRaises(SessionChannelError) as ctx:
            self.state.stream(301, 120.0)
        self.assertIn("BLOCKED", str(ctx.exception))
        self.assertEqual(self.state.streamed, 700)

    def test_stream_after_lifetime_rejected(self):
        with self.assertRaises(SessionChannelError):
            self.state.stream(1, 100.0 + LIFE + 1)

    def test_close_deterministic_and_once(self):
        self.state.stream(400, 110.0)
        rec = self.state.close(300.0)
        self.assertEqual((rec["streamed_total"], rec["payment_count"]), (400, 1))
        self.assertIn("settlement_sha256", rec)
        with self.assertRaises(SessionChannelError):
            self.state.close(301.0)

    def test_nonpositive_amount_rejected(self):
        with self.assertRaises(SessionChannelError):
            self.state.stream(0, 110.0)


if __name__ == "__main__":
    unittest.main()
