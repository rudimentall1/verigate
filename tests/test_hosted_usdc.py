import unittest

from core.hosted_usdc import HostedUsdcRequest, build_hosted_usdc_action
from core.usdc import UsdcValidationError


BASE_USDC = "0xA0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
BASE_SEPOLIA_USDC = "0x036CbD53842c5426634e7929541eC2318f3dCF7e"
PAYEE = "0x1111111111111111111111111111111111111111"


class HostedUsdcActionTest(unittest.TestCase):
    def _request(self, **overrides):
        values = {"agent_id": "agent-pilot", "network": "base", "token_contract": BASE_USDC, "payee": PAYEE, "amount": "2.500000", "resource": "invoice:pilot-001"}
        values.update(overrides)
        return HostedUsdcRequest(**values)

    def test_binds_canonical_payment_to_action_intent_and_erc20_payload(self):
        result = build_hosted_usdc_action(self._request(), expected_token_contracts={"base": BASE_USDC})
        self.assertEqual(result.intent.action_type, "payment")
        self.assertEqual(result.intent.target, PAYEE.lower())
        self.assertEqual(result.intent.amount_exact, "2.500000")
        self.assertEqual(result.intent.metadata["verigate_payment"]["amount_units"], "2500000")
        self.assertEqual(result.intent.metadata["verigate_payment"]["token_contract"], BASE_USDC.lower())
        tx = result.intent.metadata["evm_transaction"]
        self.assertEqual(tx["chain_id"], 8453)
        self.assertEqual(tx["to"], BASE_USDC.lower())
        self.assertTrue(tx["data"].startswith("0xa9059cbb"))

    def test_base_sepolia_is_supported_by_canonical_payment(self):
        result = build_hosted_usdc_action(
            HostedUsdcRequest(agent_id="agent-pilot", network="base-sepolia", token_contract=BASE_SEPOLIA_USDC, payee=PAYEE, amount="1.000000"),
            expected_token_contracts={"base-sepolia": BASE_SEPOLIA_USDC},
        )
        self.assertEqual(result.payment.chain_id, 84532)
        self.assertEqual(result.intent.metadata["evm_transaction"]["chain_id"], 84532)

    def test_payment_metadata_cannot_be_omitted_from_canonical_action(self):
        result = build_hosted_usdc_action(self._request(metadata={"customer": "pilot"}), expected_token_contracts={"base": BASE_USDC})
        self.assertEqual(result.intent.metadata["customer"], "pilot")
        self.assertIn("verigate_payment", result.intent.metadata)

    def test_rejects_wrong_contract_before_authorization(self):
        with self.assertRaises(UsdcValidationError):
            build_hosted_usdc_action(self._request(token_contract="0x2222222222222222222222222222222222222222"), expected_token_contracts={"base": BASE_USDC})

    def test_rejects_invalid_amount_before_authorization(self):
        with self.assertRaises(UsdcValidationError):
            build_hosted_usdc_action(self._request(amount="0.0000001"), expected_token_contracts={"base": BASE_USDC})


if __name__ == "__main__":
    unittest.main()
