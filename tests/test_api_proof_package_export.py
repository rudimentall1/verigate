import os
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.main import app
from core.proof_package import PACKAGE_MEDIA_TYPE, parse_proof_package


class _FakeEvidenceGraph:
    def __init__(self, *args):
        pass

    def build(self, authorization_id):
        return {
            "authorization_id": authorization_id,
            "intent_id": "intent-1",
            "agent_id": "agent-1",
            "nodes": [
                {
                    "type": "action_intent",
                    "id": "intent-1",
                    "sha256": "a" * 64,
                    "data": {"intent_id": "intent-1", "action": "mcp.tool.call"},
                }
            ],
            "edges": [],
            "verification": {},
            "audit": {},
            "root_digest": "root-digest",
        }


def _manifest(authorization_id="auth-123"):
    payload = {
        "manifest_version": 1,
        "proof_profile": "integrity",
        "authorization_id": authorization_id,
        "intent_id": "intent-1",
        "agent_id": "agent-1",
        "graph_version": 1,
        "nodes": [
            {
                "type": "action_intent",
                "id": "intent-1",
                "sha256": "a" * 64,
                "data": {"intent_id": "intent-1", "action": "mcp.tool.call"},
            }
        ],
        "edges": [],
        "verification": {},
        "audit": {},
        "root_digest": "root-digest",
        "historical_authority": {},
    }
    return {
        "payload": payload,
        "signature": "test-signature",
        "algorithm": "Ed25519",
        "issuer_public_key_b64": "dGVzdA==",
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
        self.client = TestClient(app)

    def tearDown(self):
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def _patched_graph(self):
        return (
            patch("api.main._storage", object()),
            patch("api.main.EvidenceGraph", _FakeEvidenceGraph),
            patch("api.main.issuer_public_key", return_value=object()),
            patch("api.main.load_public_key", return_value=object()),
            patch("api.main.issuer_private_key", return_value=object()),
            patch("api.main.build_manifest", side_effect=lambda graph, key: _manifest(graph["authorization_id"])),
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
        package = parse_proof_package(response.content)
        self.assertEqual(package["package"]["manifest"]["payload"]["authorization_id"], "auth-123")
        self.assertEqual(package["package"]["protocol"], "verigate-proof-package-v1")

    def test_missing_evidence_returns_404(self):
        class _MissingEvidenceGraph(_FakeEvidenceGraph):
            def build(self, authorization_id):
                raise LookupError("authorization evidence not found")

        headers = {"Authorization": "Bearer proof-export-test-key"}
        with patch("api.main._storage", object()), patch(
            "api.main.EvidenceGraph", _MissingEvidenceGraph
        ), patch("api.main.issuer_public_key", return_value=object()), patch(
            "api.main.load_public_key", return_value=object()
        ):
            response = self.client.get(
                "/v1/evidence/proof-package/missing",
                headers=headers,
            )
        self.assertEqual(response.status_code, 404)
        self.assertIn("not found", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
