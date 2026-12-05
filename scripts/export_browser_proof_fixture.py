"""Generate a deterministic authority-lifecycle ProofPackage fixture.

Produces tests/fixtures/authority-lifecycle-proof-package.json for the browser
ProofPackage verifier test suite (tests/verify-package-negative.test.mjs).

The fixture is a complete authority-lifecycle ProofPackage built by the
production core code path (GuardrailEngine → ExecutionRouter → OutcomeService
→ build_manifest → build_proof_package). The private issuer key exists only in
memory inside CI/test runs and is never written to the repository — only the
public key is embedded in the JSON output.

Usage:
    PYTHONPATH=. python3 scripts/export_browser_proof_fixture.py
"""
from __future__ import annotations

import base64
import hashlib
import json
import sys
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

from attest.keys import generate_keypair, load_private_key, load_public_key
from core.engine import GuardrailEngine
from core.evidence import EvidenceGraph
from core.evidence_manifest import build_manifest
from core.governance import GovernanceMember, GovernancePolicy
from core.models import ActionIntent, AgentIdentity, Capability
from core.outcome import OutcomeAttestationService, build_outcome_attestation, build_outcome_claim
from core.policy import Policy
from core.proof_package import build_proof_package, serialize_proof_package
from core.identity import sign_action_intent
from core.storage import Storage
from enforcement.networks import NetworkRegistry
from enforcement.router import ExecutionRouter
from enforcement.tool import ToolExecutionAdapter


def _canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _digest(value) -> str:
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        private_path, public_path = root / "issuer.key", root / "issuer.pub"
        generate_keypair(private_path, public_path)
        private_key = load_private_key(private_path)
        public_key = load_public_key(public_path)

        storage = Storage(root / "verigate.db")

        agent_key = Ed25519PrivateKey.generate()
        raw_pub = agent_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        identity_id = hashlib.sha256(raw_pub).hexdigest()
        identity = AgentIdentity(
            agent_id="browser-verifier-agent",
            public_key_b64=base64.b64encode(raw_pub).decode(),
            key_id=identity_id,
        )
        storage.register_identity(identity)

        capability = Capability(
            capability_id="browser-verifier-capability",
            agent_id=identity.agent_id,
            identity_id=identity_id,
            allowed_actions=("mcp.tool.call",),
            allowed_targets=("orders.create",),
        )
        storage.register_capability(capability)

        policy_path = root / "policy.yaml"
        policy_path.write_text(
            "allowed_action_types: [mcp.tool.call]\n"
            "allowed_targets: [orders.create]\n",
            encoding="utf-8",
        )
        engine = GuardrailEngine(
            Policy.load(policy_path), storage, policy_source_ref=str(policy_path)
        )
        action = ActionIntent(
            agent_id=identity.agent_id,
            action_type="mcp.tool.call",
            target="orders.create",
            metadata={"arguments": {"sku": "VERIGATE", "quantity": 1}},
        )
        artifacts = engine.authorize_action(
            action,
            capability.capability_id,
            identity.key_id,
            sign_action_intent(action, identity.key_id, agent_key),
            private_key,
        )
        authorization = artifacts["execution_authorization"]

        adapter = ToolExecutionAdapter(
            storage,
            public_key,
            {"orders.create": lambda _action: {"order_id": "order-1", "status": "created"}},
        )
        router = ExecutionRouter(
            NetworkRegistry(), storage, public_key, private_key,
            generic_adapters={"mcp.tool.call": adapter},
        )
        submitted = router.execute_with_receipt(
            authorization,
            lambda _action: {"transaction_hash": "browser-fixture-effect-1"},
            executor="executor-browser-fixture",
        )

        outcome_service = OutcomeAttestationService(storage)
        claim = build_outcome_claim(
            authorization_payload=authorization["payload"],
            receipt_payload=submitted["receipt"]["payload"],
            status="SUCCEEDED",
        )
        observed_effect = {
            "verifier_type": "EXECUTOR_SELF_REPORT",
            "evidence_kind": "tool_result",
            "effect_status": "SUCCEEDED",
            "authorization_id": authorization["payload"]["authorization_id"],
            "action_sha256": claim["action_sha256"],
            "observed_at": claim["observed_at"],
            "evidence_ref": "browser-fixture-effect-1",
            "result_sha256": _digest({"order_id": "order-1", "status": "created"}),
            "observation": "tool executed successfully",
        }
        observed_effect["observation_sha256"] = _digest(observed_effect)

        governance_key = Ed25519PrivateKey.generate()
        governance_policy = GovernancePolicy(
            policy_id="browser-fixture-governance",
            version=1,
            threshold=1,
            members=(
                GovernanceMember.from_public_key(governance_key.public_key(), "governor"),
            ),
            allowed_actions=(
                "ATTESTOR_REGISTER",
                "ATTESTOR_ACTIVATE",
                "ATTESTOR_ROTATE",
                "ATTESTOR_REVOKE",
                "ATTESTOR_EXPIRE",
            ),
        )
        attestor_private = Ed25519PrivateKey.generate()
        attestor_service = AttestorRegistrationStub(
            storage, governance_policy, governance_key, attestor_private
        )

        attestation = attestor_service.attest(
            claim=claim,
            observed_effect=observed_effect,
        )

        graph = EvidenceGraph.from_execution_lifecycle(
            authorization=authorization,
            receipt=submitted["receipt"],
            claim=claim,
            observed_effect=observed_effect,
            attestation=attestation,
            storage=storage,
        )
        manifest = build_manifest(graph.to_dict(), private_key)
        package = build_proof_package(manifest)
        raw = serialize_proof_package(package)

        issuer_public_raw = public_key.public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        issuer_public_b64 = base64.b64encode(issuer_public_raw).decode()

        # Export the governance policy digest so tests can pin it.
        gov_action_nodes = [
            n for n in manifest["payload"]["nodes"] if n.get("type") == "governance_action"
        ]
        policy_digest = None
        if gov_action_nodes:
            policy_digest = gov_action_nodes[0]["data"].get("governance_policy_sha256")

        fixture = {
            **json.loads(raw.decode("utf-8")),
            "__test_issuer_public_key_b64": issuer_public_b64,
            "__test_governance_policy_sha256": policy_digest,
        }

        out_dir = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "authority-lifecycle-proof-package.json"
        out_path.write_text(json.dumps(fixture, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {out_path}")
        return 0
    return 0


class AttestorRegistrationStub:
    """Minimal attestor service wrapper for fixture generation."""

    def __init__(self, storage, governance_policy, governance_key, attestor_key):
        from core.attestor import AttestorAuthorityService
        self._service = AttestorAuthorityService(
            storage, governance_policy, governance_key
        )
        self._attestor_key = attestor_key
        self._storage = storage

    def attest(self, claim, observed_effect):
        # Register an attestor through governance, then attest the outcome.
        public_bytes = self._attestor_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        public_b64 = base64.b64encode(public_bytes).decode()
        self._service.register_attestor(
            attestor_id=hashlib.sha256(public_bytes).hexdigest(),
            public_key_b64=public_b64,
            attestor_type="EXECUTOR",
            governance_signing_key=self._attestor_key,
        )
        return build_outcome_attestation(
            claim=claim,
            observed_effect=observed_effect,
            attestor_public_key_b64=public_b64,
            attestor_private_key=self._attestor_key,
            attestor_type="EXECUTOR_SELF_REPORT",
        )


if __name__ == "__main__":
    sys.exit(main())