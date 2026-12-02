import hashlib
import os
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from api.main import app
from core.evidence_manifest import build_manifest
from core.proof_engine import canonical
from core.proof_package import PACKAGE_MEDIA_TYPE, parse_proof_package, verify_proof_package


class _FakeEvidenceGraph:
    def __init__(self, *args):
        pass

    def build(self, authorization_id):
        intent = {"intent_id": "intent-1", "action": "mcp.tool.call"}
        node = {
            "type": "action_intent",
            "id": "intent-1",
            "sha256": hashlib.sha256(canonical(intent)).hexdigest(),
            "data": intent,
        }
        return {
            "authorization_id": authorization_id,
            "intent_id": "intent-1",
            "agent_id": "agent-1",
            "graph_version": 1,
            "nodes": [node],
            "edges": [],
            "verification": {},
            "audit": {},
        }


class ApiProofPackageExportTest(unittest.TestCase):
    def setUp(self):
        self._saved = {
            key: os.environ.get(key)
            for key in (
                "VERIGATE_API_KEYS",
                "VERIGATE_REQUIRE_AUTH",
                "VERIGATE_ENV",
                "VERIGATE_ALLOW_INSECURE_DEV_MODE",
            )
        }
        os.environ["VERIGATE_API_KEYS"] = "proof-export-test-key"
        os.environ["VERIGATE_ENV"] = "production"
        os.environ["VERIGATE_REQUIRE_AUTH"] = "1"
        os.environ.pop("VERIGATE_ALLOW_INSECURE_DEV_MODE", None)
        self.key = Ed25519PrivateKey.generate()
        self.client = TestClient(app)

    def tearDown(self):
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def _patched_graph(self, evidence_graph=_FakeEvidenceGraph, manifest_builder=None):
        builder = manifest_builder or (lambda graph, key: build_manifest(graph, key))
        return (
            patch("api.main._storage", object()),
            patch("api.main.EvidenceGraph", evidence_graph),
            patch("api.main.issuer_public_key", return_value=self.key.public_key()),
            patch("api.main.load_public_key", return_value=self.key.public_key()),
            patch("api.main.issuer_private_key", return_value=self.key),
            patch("api.main.build_manifest", side_effect=builder),
        )

    def test_proof_package_export_is_authenticated_and_canonical(self):
        headers = {"Authorization": "Bearer proof-export-test-key"}
        self.assertEqual(
            self.client.get("/v1/evidence/proof-package/auth-123").status_code,
            401,
        )
        with ExitStack() as stack:
            for patcher in self._patched_graph():
                stack.enter_context(patcher)
            response = self.client.get(
                "/v1/evidence/proof-package/auth-123",
                headers=headers,
            )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers["content-type"].startswith(PACKAGE_MEDIA_TYPE))
        self.assertIn("attachment;", response.headers["content-disposition"])
        self.assertIn("verigate-proof-auth-123.json", response.headers["content-disposition"])
        self.assertEqual(response.headers["cache-control"], "private, no-store")
        package = parse_proof_package(response.content)
        self.assertEqual(package["package"]["manifest"]["payload"]["authorization_id"], "auth-123")
        self.assertEqual(package["package"]["protocol"], "verigate-proof-package-v1")
        self.assertTrue(verify_proof_package(
            package,
            trusted_public_key_b64=package["package"]["manifest"]["issuer_public_key_b64"],
        )["valid"])

    def test_missing_evidence_returns_404(self):
        class _MissingEvidenceGraph(_FakeEvidenceGraph):
            def build(self, authorization_id):
                raise LookupError("authorization evidence not found")

        headers = {"Authorization": "Bearer proof-export-test-key"}
        with ExitStack() as stack:
            for patcher in self._patched_graph(evidence_graph=_MissingEvidenceGraph):
                stack.enter_context(patcher)
            response = self.client.get(
                "/v1/evidence/proof-package/missing",
                headers=headers,
            )
        self.assertEqual(response.status_code, 404)
        self.assertIn("not found", response.json()["detail"])

    def test_invalid_manifest_signature_is_not_exported(self):
        def tampered_manifest(graph, key):
            manifest = build_manifest(graph, key)
            manifest["signature"] = "not-a-valid-signature"
            return manifest

        headers = {"Authorization": "Bearer proof-export-test-key"}
        with ExitStack() as stack:
            for patcher in self._patched_graph(manifest_builder=tampered_manifest):
                stack.enter_context(patcher)
            response = self.client.get(
                "/v1/evidence/proof-package/auth-tampered",
                headers=headers,
            )
        self.assertEqual(response.status_code, 422)
        self.assertIn("cannot be exported", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
