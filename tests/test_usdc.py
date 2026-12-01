import unittest
from decimal import Decimal

from core.usdc import UsdcValidationError, amount_to_units, normalize_usdc_payment, validate_transaction_hash


BASE_USDC = "0xA0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
PAYEE = "0x1111111111111111111111111111111111111111"


class UsdcPaymentTest(unittest.TestCase):
    def test_normalizes_exact_integer_units_and_binds_contract(self):
        payment = normalize_usdc_payment(
            network="base",
            token_contract=BASE_USDC,
            payee=PAYEE,
            amount="1.250001",
            expected_token_contracts={"base": BASE_USDC},
        )
        self.assertEqual(payment.chain_id, 8453)
        self.assertEqual(payment.amount_units, 1_250_001)
        self.assertEqual(payment.token_contract, BASE_USDC.lower())
        self.assertEqual(payment.payee, PAYEE.lower())

    def test_rejects_float_amounts(self):
        with self.assertRaises(UsdcValidationError):
            amount_to_units(0.1)

    def test_rejects_precision_loss(self):
        with self.assertRaises(UsdcValidationError):
            amount_to_units("0.0000001")

    def test_rejects_unallowlisted_contract(self):
        with self.assertRaises(UsdcValidationError):
            normalize_usdc_payment(
                network="base",
                token_contract="0x2222222222222222222222222222222222222222",
                payee=PAYEE,
                amount=Decimal("1"),
                expected_token_contracts={"base": BASE_USDC},
            )

    def test_requires_contract_allowlist(self):
        with self.assertRaises(UsdcValidationError):
            normalize_usdc_payment(
                network="base",
                token_contract=BASE_USDC,
                payee=PAYEE,
                amount="1",
            )

    def test_rejects_unsupported_network_and_bad_addresses(self):
        with self.assertRaises(UsdcValidationError):
            normalize_usdc_payment(
                network="unknown",
                token_contract=BASE_USDC,
                payee=PAYEE,
                amount="1",
                expected_token_contracts={"unknown": BASE_USDC},
            )
        with self.assertRaises(UsdcValidationError):
            normalize_usdc_payment(
                network="base",
                token_contract=BASE_USDC,
                payee="not-an-address",
                amount="1",
                expected_token_contracts={"base": BASE_USDC},
            )

    def test_validates_transaction_hash(self):
        tx = "0x" + "AB" * 32
        self.assertEqual(validate_transaction_hash(tx), tx.lower())
        with self.assertRaises(UsdcValidationError):
            validate_transaction_hash("0x1234")


if __name__ == "__main__":
    unittest.main()
