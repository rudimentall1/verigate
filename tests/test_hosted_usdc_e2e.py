import tempfile
import time
import unittest
from pathlib import Path

from attest.keys import generate_keypair, load_private_key, load_public_key
from attest.receipt import verify_execution_authorization
from attest.verify import verify_attestation
from core.authorization import AuthorizationService
from core.authority_state import DynamicAuthorityService
from core.hosted_usdc import HostedUsdcRequest, build_hosted_usdc_action
from core.models import Capability, Decision, GuardrailDecision
from core.policy import Policy
from core.storage import Storage
from enforcement.networks import NetworkRegistry
from enforcement.router import ExecutionRouter


BASE_SEPOLIA_USDC = "0x036CbD53842c5426634e7929541eC2318f3dCF7e"
BASE_USDC = "0xA0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
PAYEE = "0x1111111111111111111111111111111111111111"


class HostedUsdcEndToEndTest(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        root = Path(self.tmpdir.name)
        self.private_path = root / "issuer.key"
        self.public_path = root / "issuer.pub"
        generate_keypair(self.private_path, self.public_path)
        self.private = load_private_key(self.private_path)
        self.public = load_public_key(self.public_path)
        self.storage = Storage(root / "audit.db")
        self.router = ExecutionRouter(NetworkRegistry(), self.storage, self.public, self.private)
        self.policy = Policy()

    def tearDown(self):
        self.storage.close()
        self.tmpdir.cleanup()

    def _action(self, **overrides):
        values = {
            "agent_id": "pilot-agent",
            "network": "base-sepolia",
            "token_contract": BASE_SEPOLIA_USDC,
            "payee": PAYEE,
            "amount": "1.250000",
            "resource": "invoice:e2e-001",
            "purpose": "customer payment",
        }
        values.update(overrides)
        return build_hosted_usdc_action(
            HostedUsdcRequest(**values),
            expected_token_contracts={"base-sepolia": BASE_SEPOLIA_USDC},
        )

    def _authorization(self, action):
        capability = Capability(
            capability_id="cap-" + action.intent.intent_id,
            agent_id=action.intent.agent_id,
            allowed_actions=("payment",),
            allowed_targets=(action.intent.target,),
            allowed_networks=(action.intent.network,),
            allowed_assets=("USDC",),
            # New capabilities start in PROBATION at 10% authority. A $20
            # ceiling therefore permits this $1.25 test payment (effective $2).
            max_per_action={"USDC": 20.0},
        )
        self.storage.register_capability(capability)
        authority = DynamicAuthorityService(self.storage).snapshot(
            action.intent.agent_id, capability.capability_id
        )
        decision = GuardrailDecision(
            intent_id=action.intent.intent_id,
            agent_id=action.intent.agent_id,
            decision=Decision.ALLOW,
            matched_rules=(),
            context_digest=action.intent.context_digest,
        )
        return AuthorizationService().issue(
            action.intent,
            decision,
            self.policy.digest,
            self.private,
            capability=capability,
            authority=authority,
            policy=self.policy,
            ttl_seconds=60,
        )

    def test_valid_payment_executes_once_and_receipt_verifies(self):
        action = self._action()
        artifacts = self._authorization(action)
        authorization = artifacts["execution_authorization"]
        self.assertIsNotNone(authorization)
        valid, reason = verify_execution_authorization(authorization, self.public)
        self.assertTrue(valid, reason)

        broadcasted = []
        execution_receipt = self.router.execute_with_receipt(
            authorization,
            lambda tx: broadcasted.append(tx) or "0x" + "ab" * 32,
        )
        self.assertEqual(len(broadcasted), 1)
        self.assertEqual(broadcasted[0]["chain_id"], 84532)
        self.assertEqual(execution_receipt.payload["status"], "SUBMITTED")
        receipt_dict = execution_receipt.as_dict()
        receipt_ok, receipt_reason = verify_attestation(receipt_dict, self.public)
        self.assertTrue(receipt_ok, receipt_reason)

    def test_wrong_payment_facts_are_rejected_before_authorization(self):
        cases = (
            {"amount": "1.2500011"},
            {"token_contract": "0x1111111111111111111111111111111111111111"},
            {"network": "ethereum", "token_contract": BASE_USDC},
        )
        for overrides in cases:
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValueError):
                    self._action(**overrides)

    def test_recipient_is_bound_to_signed_action_and_calldata(self):
        action = self._action(payee="0x2222222222222222222222222222222222222222")
        tx = action.intent.metadata["evm_transaction"]
        self.assertEqual(action.intent.target, "0x2222222222222222222222222222222222222222")
        self.assertEqual(tx["data"][10:74], "0" * 24 + "2" * 40)
        artifacts = self._authorization(action)
        authorization = artifacts["execution_authorization"]
        payload = dict(authorization["payload"])
        signed_action = dict(payload["action"])
        signed_action["target"] = PAYEE
        payload["action"] = signed_action
        tampered = dict(authorization)
        tampered["payload"] = payload
        valid, _ = verify_execution_authorization(tampered, self.public)
        self.assertFalse(valid)
        with self.assertRaises(ValueError):
            self.router.execute(tampered, lambda tx: self.fail("tampered recipient reached broadcaster"))

    def test_expired_authorization_is_rejected_without_broadcast(self):
        action = self._action()
        artifacts = self._authorization(action)
        authorization = artifacts["execution_authorization"]
        payload = dict(authorization["payload"])
        payload["expires_at"] = int(time.time()) - 1
        tampered = dict(authorization)
        tampered["payload"] = payload
        broadcasted = []
        with self.assertRaises(ValueError):
            self.router.execute(tampered, lambda tx: broadcasted.append(tx))
        self.assertEqual(broadcasted, [])

    def test_replay_is_rejected_without_second_broadcast(self):
        action = self._action()
        authorization = self._authorization(action)["execution_authorization"]
        broadcasted = []
        self.router.execute(authorization, lambda tx: broadcasted.append(tx) or "0x" + "cd" * 32)
        with self.assertRaises(PermissionError):
            self.router.execute(authorization, lambda tx: broadcasted.append(tx) or "0x" + "ef" * 32)
        self.assertEqual(len(broadcasted), 1)

    def test_missing_or_invalid_authorization_is_rejected(self):
        with self.assertRaises(Exception):
            self.router.execute({}, lambda tx: (_ for _ in ()).throw(AssertionError("broadcast")))
        action = self._action()
        authorization = self._authorization(action)["execution_authorization"]
        invalid = dict(authorization)
        invalid["signature"] = "not-a-valid-signature"
        with self.assertRaises(Exception):
            self.router.execute(invalid, lambda tx: (_ for _ in ()).throw(AssertionError("broadcast")))


if __name__ == "__main__":
    unittest.main()
