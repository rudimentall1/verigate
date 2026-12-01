import unittest

from core.hosted_usdc import HostedUsdcRequest, build_hosted_usdc_action
from core.usdc import UsdcValidationError


BASE_USDC = "0xA0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
PAYEE = "0x1111111111111111111111111111111111111111"


class HostedUsdcActionTest(unittest.TestCase):
    def _request(self, **overrides):
        values = {
            "agent_id": "agent-pilot",
            "network": "base",
            "token_contract": BASE_USDC,
            "payee": PAYEE,
            "amount": "2.500000",
            "resource": "invoice:pilot-001",
        }
        values.update(overrides)
        return HostedUsdcRequest(**values)

    def test_binds_canonical_payment_to_action_intent(self):
        result = build_hosted_usdc_action(
            self._request(),
            expected_token_contracts={"base": BASE_USDC},
        )
        self.assertEqual(result.intent.action_type, "payment")
        self.assertEqual(result.intent.target, PAYEE.lower())
        self.assertEqual(result.intent.amount_exact, "2.500000")
        self.assertEqual(result.intent.asset, "USDC")
        self.assertEqual(result.intent.network, "base")
        self.assertEqual(result.intent.metadata["verigate_payment"]["amount_units"], "2500000")
        self.assertEqual(result.intent.metadata["verigate_payment"]["token_contract"], BASE_USDC.lower())

    def test_payment_metadata_cannot_be_omitted_from_canonical_action(self):
        result = build_hosted_usdc_action(
            self._request(metadata={"customer": "pilot"}),
            expected_token_contracts={"base": BASE_USDC},
        )
        self.assertEqual(result.intent.metadata["customer"], "pilot")
        self.assertIn("verigate_payment", result.intent.metadata)

    def test_rejects_wrong_contract_before_authorization(self):
        with self.assertRaises(UsdcValidationError):
            build_hosted_usdc_action(
                self._request(token_contract="0x2222222222222222222222222222222222222222"),
                expected_token_contracts={"base": BASE_USDC},
            )

    def test_rejects_invalid_amount_before_authorization(self):
        with self.assertRaises(UsdcValidationError):
            build_hosted_usdc_action(
                self._request(amount="0.0000001"),
                expected_token_contracts={"base": BASE_USDC},
            )


if __name__ == "__main__":
    unittest.main()
