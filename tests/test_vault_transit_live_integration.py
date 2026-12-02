"""Live Vault Transit integration test.

Skipped in ordinary local runs. CI starts an ephemeral Vault dev server and
sets VERIGATE_VAULT_TEST_ADDR / VERIGATE_VAULT_TEST_TOKEN so the actual Transit
HTTP contract, Ed25519 signatures, tenant mapping and key-version pinning are
tested against Vault rather than only a mocked HTTP response.
"""
from __future__ import annotations

import json
import os
import time
import unittest
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from cryptography.hazmat.primitives import serialization

from attest.vault_transit import KeyProviderError, VaultTransitKeyProvider


class VaultTransitLiveIntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.address = os.environ.get("VERIGATE_VAULT_TEST_ADDR")
        cls.token = os.environ.get("VERIGATE_VAULT_TEST_TOKEN")
        if not cls.address or not cls.token:
            raise unittest.SkipTest("ephemeral Vault Transit service is not configured")
        cls.key_name = "verigate-ci-issuer"

        def request(method, path, payload=None):
            data = (
                json.dumps(payload, separators=(",", ":")).encode("utf-8")
                if payload is not None
                else None
            )
            headers = {"X-Vault-Token": cls.token, "Accept": "application/json"}
            if data is not None:
                headers["Content-Type"] = "application/json"
            req = Request(
                f"{cls.address.rstrip('/')}/v1/{path.lstrip('/')}",
                data=data,
                headers=headers,
                method=method,
            )
            with urlopen(req, timeout=3) as response:
                raw = response.read()
            return json.loads(raw.decode("utf-8")) if raw else {}

        cls.vault_request = staticmethod(request)
        last_error = None
        for _ in range(30):
            try:
                request("GET", "sys/health")
                last_error = None
                break
            except (URLError, TimeoutError, OSError, HTTPError) as exc:
                last_error = exc
                time.sleep(1)
        if last_error is not None:
            raise RuntimeError("ephemeral Vault did not become ready") from last_error

        request("POST", "sys/mounts/transit", {"type": "transit"})
        request("POST", f"transit/keys/{cls.key_name}", {"type": "ed25519"})
        cls.provider_v1 = VaultTransitKeyProvider(
            address=cls.address,
            token=cls.token,
            tenant_key_names={"ci": cls.key_name},
            timeout=5,
        )
        cls.provider_v1.validate()

    def test_real_vault_signs_large_standard_ed25519_payload_and_pins_rotation(self):
        message = b"verigate-vault-transit-live-ci:" + (b"payload-" * 1200)
        signer_v1 = self.provider_v1.get_private_key("ci")
        public_v1 = signer_v1.public_key().public_bytes(
            serialization.Encoding.Raw,
            serialization.PublicFormat.Raw,
        )
        signature_v1 = signer_v1.sign(message)
        signer_v1.public_key().verify(signature_v1, message)

        self.vault_request(
            "POST",
            f"transit/keys/{self.key_name}/rotate",
            {},
        )

        provider_v2 = VaultTransitKeyProvider(
            address=self.address,
            token=self.token,
            tenant_key_names={"ci": self.key_name},
            timeout=5,
        )
        provider_v2.validate()
        signer_v2 = provider_v2.get_private_key("ci")
        public_v2 = signer_v2.public_key().public_bytes(
            serialization.Encoding.Raw,
            serialization.PublicFormat.Raw,
        )
        signature_v2 = signer_v2.sign(message)
        signer_v2.public_key().verify(signature_v2, message)

        self.assertGreater(signer_v2.key_version, signer_v1.key_version)
        self.assertNotEqual(public_v1, public_v2)
        # The cached v1 signer remains pinned and can still sign with v1.
        signature_v1_after_rotation = signer_v1.sign(message)
        signer_v1.public_key().verify(signature_v1_after_rotation, message)
        # Rotation must not retroactively invalidate evidence signed by v1.
        signer_v1.public_key().verify(signature_v1, message)

    def test_unknown_tenant_has_no_default_key_fallback(self):
        with self.assertRaises(KeyProviderError):
            self.provider_v1.get_private_key("not-configured")


if __name__ == "__main__":
    unittest.main()
