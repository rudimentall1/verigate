"""Vault Transit-backed Ed25519 signing keys.

The private key never enters the Verigate process. Vault Transit performs the
Ed25519 operation; Verigate receives only the signature and the public key.
The provider pins a Transit key version when first loaded so the signing key
and verification key cannot silently drift during a process lifetime.
"""
from __future__ import annotations

import base64
import binascii
import json
import math
import re
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


class KeyProviderError(RuntimeError):
    """Issuer key provider failed closed."""


def _validate_key_name(value: str) -> str:
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 128
        or value in {".", ".."}
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value)
    ):
        raise ValueError("invalid Vault Transit key name")
    return value


def _validate_mount_path(value: str) -> str:
    normalized = value.strip("/")
    if (
        not normalized
        or any(part in {"", ".", ".."} for part in normalized.split("/"))
        or not re.fullmatch(r"[A-Za-z0-9_.\-/]+", normalized)
    ):
        raise ValueError("invalid Vault Transit mount path")
    return normalized


class VaultTransitClient:
    """Small stdlib-only Vault HTTP client; no token is included in errors."""

    def __init__(self, address: str, token: str, *, mount_path: str = "transit", timeout: float = 5.0):
        parsed = urlsplit(address)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Vault address must be an absolute HTTP(S) URL without credentials")
        host = (parsed.hostname or "").lower()
        if parsed.scheme == "http" and host not in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("Vault tokens may only be sent over HTTPS, except to loopback")
        if not isinstance(token, str) or not token.strip():
            raise ValueError("Vault token is required")
        try:
            timeout_value = float(timeout)
        except (TypeError, ValueError):
            raise ValueError("Vault timeout must be a positive finite number") from None
        if isinstance(timeout, bool) or not math.isfinite(timeout_value) or timeout_value <= 0:
            raise ValueError("Vault timeout must be a positive finite number")
        self._base_url = address.rstrip("/")
        self._token = token.strip()
        self._mount_path = _validate_mount_path(mount_path)
        self._timeout = timeout_value

    def request(self, method: str, path: str, payload: dict | None = None) -> dict:
        url = f"{self._base_url}/v1/{self._mount_path}/{path.lstrip('/')}"
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8") if payload is not None else None
        headers = {"Accept": "application/json", "X-Vault-Token": self._token}
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = Request(url, data=body, headers=headers, method=method)
        try:
            with urlopen(request, timeout=self._timeout) as response:
                raw = response.read()
        except HTTPError as exc:
            raise KeyProviderError(f"Vault Transit request failed with HTTP {exc.code}") from None
        except (URLError, TimeoutError, OSError) as exc:
            raise KeyProviderError("Vault Transit is unavailable") from None
        try:
            decoded = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise KeyProviderError("Vault Transit returned invalid JSON") from None
        if not isinstance(decoded, dict) or decoded.get("errors"):
            raise KeyProviderError("Vault Transit rejected the request")
        return decoded


@dataclass(frozen=True)
class VaultTransitSigningKey:
    """Ed25519-compatible signer whose private operation is performed by Vault."""

    client: VaultTransitClient
    key_name: str
    key_version: int
    _public_key: Ed25519PublicKey

    def sign(self, data: bytes) -> bytes:
        if not isinstance(data, bytes):
            raise TypeError("Ed25519 signing input must be bytes")
        response = self.client.request(
            "POST",
            f"sign/{quote(self.key_name, safe='')}",
            {
                "input": base64.b64encode(data).decode("ascii"),
                "key_version": self.key_version,
            },
        )
        value = response.get("data", {}).get("signature")
        if not isinstance(value, str):
            raise KeyProviderError("Vault Transit response is missing a signature")
        match = re.fullmatch(r"vault:v([1-9][0-9]*):([A-Za-z0-9+/]+={0,2})", value)
        if match is None or int(match.group(1)) != self.key_version:
            raise KeyProviderError("Vault Transit signature key version mismatch")
        try:
            signature = base64.b64decode(match.group(2), validate=True)
        except ValueError:
            raise KeyProviderError("Vault Transit returned malformed signature data") from None
        if len(signature) != 64:
            raise KeyProviderError("Vault Transit returned a non-Ed25519 signature")
        return signature

    def public_key(self) -> Ed25519PublicKey:
        return self._public_key


class VaultTransitKeyProvider:
    """Resolve per-tenant Ed25519 signing keys from a Vault Transit mount.

    Supply either a tenant_key_names mapping (strict tenant allowlist) or a
    default_key_name for single-tenant mode. Unknown tenants never fall back
    to the default when a tenant mapping is configured.
    """

    def __init__(
        self,
        *,
        address: str,
        token: str,
        tenant_key_names: dict[str, str] | None = None,
        default_key_name: str | None = None,
        mount_path: str = "transit",
        key_version: int | None = None,
        timeout: float = 5.0,
    ):
        if tenant_key_names is not None:
            if not isinstance(tenant_key_names, dict) or not tenant_key_names:
                raise ValueError("tenant_key_names must be a non-empty mapping")
            normalized = {}
            for tenant_id, key_name in tenant_key_names.items():
                if not isinstance(tenant_id, str) or not tenant_id or "/" in tenant_id or "\\" in tenant_id or ".." in tenant_id:
                    raise ValueError("invalid tenant id in Vault key mapping")
                normalized[tenant_id] = _validate_key_name(key_name)
            self._tenant_key_names = normalized
        else:
            self._tenant_key_names = None
        self._default_key_name = _validate_key_name(default_key_name) if default_key_name else None
        if self._tenant_key_names is None and self._default_key_name is None:
            raise ValueError("a default Vault key name or tenant key mapping is required")
        if key_version is not None and (
            isinstance(key_version, bool) or not isinstance(key_version, int) or key_version < 1
        ):
            raise ValueError("Vault key_version must be a positive integer")
        self._client = VaultTransitClient(
            address, token, mount_path=mount_path, timeout=timeout
        )
        self._key_version = key_version
        self._signers: dict[str, VaultTransitSigningKey] = {}

    def _key_name(self, tenant_id: str) -> str:
        if self._tenant_key_names is not None:
            try:
                return self._tenant_key_names[tenant_id]
            except KeyError:
                raise KeyProviderError("no Vault issuer key configured for tenant") from None
        assert self._default_key_name is not None
        return self._default_key_name

    def get_private_key(self, tenant_id: str):
        """Return a signing-compatible handle; private key bytes never leave Vault."""
        if tenant_id in self._signers:
            return self._signers[tenant_id]
        key_name = self._key_name(tenant_id)
        response = self._client.request("GET", f"keys/{quote(key_name, safe='')}")
        data = response.get("data")
        if not isinstance(data, dict) or data.get("type") != "ed25519":
            raise KeyProviderError("configured Vault key is not an Ed25519 Transit key")
        latest = data.get("latest_version")
        if isinstance(latest, bool) or not isinstance(latest, int) or latest < 1:
            raise KeyProviderError("Vault Transit key has no valid latest version")
        version = self._key_version or latest
        versions = data.get("keys")
        version_data = versions.get(str(version)) if isinstance(versions, dict) else None
        public_pem = version_data.get("public_key") if isinstance(version_data, dict) else None
        if not isinstance(public_pem, str):
            raise KeyProviderError("Vault Transit key version has no public key")
        public_key = None
        try:
            raw_public_key = base64.b64decode(public_pem, validate=True)
        except (ValueError, binascii.Error):
            raw_public_key = b""
        if len(raw_public_key) == 32:
            try:
                public_key = Ed25519PublicKey.from_public_bytes(raw_public_key)
            except ValueError:
                public_key = None
        if public_key is None:
            try:
                parsed_public_key = serialization.load_pem_public_key(
                    public_pem.encode("ascii")
                )
            except (ValueError, TypeError, UnicodeEncodeError):
                raise KeyProviderError("Vault Transit returned an invalid public key") from None
            if isinstance(parsed_public_key, Ed25519PublicKey):
                public_key = parsed_public_key
        if not isinstance(public_key, Ed25519PublicKey):
            raise KeyProviderError("Vault Transit public key is not Ed25519")
        signer = VaultTransitSigningKey(self._client, key_name, version, public_key)
        self._signers[tenant_id] = signer
        return signer

    def get_public_key(self, tenant_id: str) -> Ed25519PublicKey:
        return self.get_private_key(tenant_id).public_key()

    def validate(self) -> None:
        """Resolve every configured key before the API starts serving requests."""
        tenants = (
            tuple(self._tenant_key_names)
            if self._tenant_key_names is not None
            else ("default",)
        )
        for tenant_id in tenants:
            self.get_private_key(tenant_id)
