import base64
import json
import os
import unittest
from unittest.mock import patch
from urllib.parse import urlparse

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from attest.vault_transit import KeyProviderError, VaultTransitKeyProvider
import api.tenancy as tenancy


class _Response:
    def __init__(self, value):
        self._body = json.dumps(value).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self._body


class VaultTransitKeyProviderTest(unittest.TestCase):
    def setUp(self):
        self.keys = {
            "issuer-a": Ed25519PrivateKey.generate(),
            "issuer-b": Ed25519PrivateKey.generate(),
        }
        self.calls = []
        self.key_type = "ed25519"
        self.signature_version = 2

        def fake_urlopen(request, timeout):
            method = request.get_method()
            parsed = urlparse(request.full_url)
            self.calls.append((method, parsed.path, timeout, request.data))
            if method == "GET" and parsed.path.endswith("/keys/issuer-a"):
                key = self.keys["issuer-a"]
                public = base64.b64encode(
                    key.public_key().public_bytes(
                        serialization.Encoding.Raw,
                        serialization.PublicFormat.Raw,
                    )
                ).decode("ascii")
                return _Response({
                    "data": {
                        "type": self.key_type,
                        "latest_version": 2,
                        "keys": {"2": {"public_key": public}},
                    }
                })
            if method == "GET" and parsed.path.endswith("/keys/issuer-b"):
                key = self.keys["issuer-b"]
                public = key.public_key().public_bytes(
                    serialization.Encoding.PEM,
                    serialization.PublicFormat.SubjectPublicKeyInfo,
                ).decode("ascii")
                return _Response({
                    "data": {
                        "type": "ed25519",
                        "latest_version": 1,
                        "keys": {"1": {"public_key": public}},
                    }
                })
            if method == "POST" and parsed.path.endswith("/sign/issuer-a"):
                body = json.loads(request.data.decode("utf-8"))
                message = base64.b64decode(body["input"], validate=True)
                signature = self.keys["issuer-a"].sign(message)
                return _Response({
                    "data": {"signature": f"vault:v{self.signature_version}:{base64.b64encode(signature).decode('ascii')}"}
                })
            if method == "POST" and parsed.path.endswith("/sign/issuer-b"):
                body = json.loads(request.data.decode("utf-8"))
                message = base64.b64decode(body["input"], validate=True)
                signature = self.keys["issuer-b"].sign(message)
                return _Response({
                    "data": {"signature": f"vault:v1:{base64.b64encode(signature).decode('ascii')}"}
                })
            raise AssertionError(f"unexpected Vault request: {method} {parsed.path}")

        self.urlopen = fake_urlopen
        self.patch = patch("attest.vault_transit.urlopen", side_effect=fake_urlopen)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def _provider(self, **kwargs):
        tenant_key_names = kwargs.pop(
            "tenant_key_names",
            {"tenant-a": "issuer-a", "tenant-b": "issuer-b"},
        )
        return VaultTransitKeyProvider(
            address="https://vault.example",
            token="test-vault-token",
            tenant_key_names=tenant_key_names,
            **kwargs,
        )

    def test_signing_uses_vault_and_preserves_standard_ed25519_verification(self):
        provider = self._provider()
        signer = provider.get_private_key("tenant-a")
        message = b"portable Verigate proof " * 400  # exercise payloads larger than 4 KiB
        signature = signer.sign(message)
        signer.public_key().verify(signature, message)
        self.assertTrue(any(path.endswith("/sign/issuer-a") for _, path, _, _ in self.calls))
        self.assertTrue(any(path.endswith("/keys/issuer-a") for _, path, _, _ in self.calls))

    def test_key_version_is_pinned_between_public_key_lookup_and_sign(self):
        provider = self._provider()
        signer = provider.get_private_key("tenant-a")
        signer.sign(b"intent")
        sign_call = next(call for call in self.calls if call[0] == "POST")
        self.assertEqual(sign_call[1], "/v1/transit/sign/issuer-a")
        self.assertEqual(json.loads(sign_call[3].decode("utf-8"))["key_version"], 2)

    def test_tenant_mapping_selects_distinct_issuer_keys(self):
        provider = self._provider()
        key_a = provider.get_private_key("tenant-a")
        key_b = provider.get_private_key("tenant-b")
        self.assertNotEqual(
            key_a.public_key().public_bytes(
                serialization.Encoding.Raw, serialization.PublicFormat.Raw
            ),
            key_b.public_key().public_bytes(
                serialization.Encoding.Raw, serialization.PublicFormat.Raw
            ),
        )

    def test_unknown_tenant_is_rejected_without_falling_back_to_another_key(self):
        provider = self._provider()
        with self.assertRaises(KeyProviderError):
            provider.get_private_key("tenant-c")

    def test_non_ed25519_transit_key_is_rejected(self):
        self.key_type = "rsa-2048"
        provider = self._provider(tenant_key_names={"tenant-a": "issuer-a"})
        with self.assertRaises(KeyProviderError):
            provider.get_private_key("tenant-a")

    def test_signature_from_unexpected_key_version_is_rejected(self):
        self.signature_version = 3
        provider = self._provider(tenant_key_names={"tenant-a": "issuer-a"})
        signer = provider.get_private_key("tenant-a")
        with self.assertRaises(KeyProviderError):
            signer.sign(b"intent")

    def test_startup_validation_loads_every_tenant_public_key(self):
        provider = self._provider()
        provider.validate()
        key_paths = [path for method, path, _, _ in self.calls if method == "GET"]
        self.assertIn("/v1/transit/keys/issuer-a", key_paths)
        self.assertIn("/v1/transit/keys/issuer-b", key_paths)

    def test_remote_provider_failure_never_falls_back_to_local_key_file(self):
        class _FailingProvider:
            def get_private_key(self, tenant_id):
                raise KeyProviderError("Vault unavailable")

        with patch("api.tenancy._provider", return_value=_FailingProvider()):
            with patch("api.tenancy.load_private_key") as local_loader:
                with self.assertRaises(KeyProviderError):
                    tenancy.issuer_private_key("keys/issuer.key", "tenant-a")
                local_loader.assert_not_called()

    def test_tenant_vault_mapping_activates_tenant_auth_mode(self):
        with patch.dict(
            os.environ,
            {"VERIGATE_TENANT_VAULT_KEYS": '{"acme":"verigate-acme"}'},
            clear=False,
        ):
            self.assertTrue(tenancy.tenant_key_mode())

    def test_remote_vault_requires_tls_and_finite_timeout(self):
        with self.assertRaises(ValueError):
            VaultTransitKeyProvider(
                address="http://vault.example",
                token="token",
                default_key_name="issuer",
            )
        with self.assertRaises(ValueError):
            VaultTransitKeyProvider(
                address="https://vault.example",
                token="token",
                default_key_name="issuer",
                timeout=float("nan"),
            )


if __name__ == "__main__":
    unittest.main()
