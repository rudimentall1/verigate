"""Per-request tenant resolution and issuer key loading.

The default deployment remains single-tenant and uses the original local
issuer key files. Hosted deployments may select per-tenant local key
directories or Vault Transit Ed25519 keys. Tenant identity is resolved from
the authenticated request and used for both issuer keys and SQLite storage.

The governance key remains a separate shared trust domain.
"""
from __future__ import annotations

import json
import os
from contextvars import ContextVar
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from attest.key_provider import IssuerKeyProvider, SigningKey, TenantKeyDirectoryProvider
from attest.keys import load_private_key, load_public_key
from attest.vault_transit import VaultTransitKeyProvider
from core.storage import Storage

TENANT_HEADER = "x-verigate-tenant"
DEFAULT_TENANT = "default"

_current_tenant: ContextVar[str] = ContextVar("verigate_tenant", default=DEFAULT_TENANT)
_provider_cache: tuple[tuple, IssuerKeyProvider] | None = None


def validate_tenant_id(tenant_id: str) -> None:
    if not tenant_id or "/" in tenant_id or "\\" in tenant_id or ".." in tenant_id:
        raise ValueError(f"invalid tenant_id: {tenant_id!r}")


def tenant_key_mode() -> bool:
    """Require tenant-scoped API credentials when tenant keys are configured."""
    return bool(
        os.environ.get("VERIGATE_TENANT_KEY_DIR")
        or os.environ.get("VERIGATE_TENANT_VAULT_KEYS")
    )


def _passphrase() -> bytes | None:
    raw = os.environ.get("VERIGATE_KEY_PASSPHRASE")
    return raw.encode("utf-8") if raw else None


def _provider() -> IssuerKeyProvider | None:
    """Select the configured issuer provider; never fall back after remote setup."""
    global _provider_cache

    vault_address = os.environ.get("VERIGATE_VAULT_ADDR")
    vault_token = os.environ.get("VERIGATE_VAULT_TOKEN")
    vault_default_key = os.environ.get("VERIGATE_VAULT_ISSUER_KEY")
    vault_tenant_keys_raw = os.environ.get("VERIGATE_TENANT_VAULT_KEYS")
    vault_enabled = any((vault_address, vault_token, vault_default_key, vault_tenant_keys_raw))

    if vault_enabled:
        if not vault_address or not vault_token:
            raise RuntimeError(
                "VERIGATE_VAULT_ADDR and VERIGATE_VAULT_TOKEN are required for Vault Transit"
            )
        tenant_key_names = None
        if vault_tenant_keys_raw:
            try:
                tenant_key_names = json.loads(vault_tenant_keys_raw)
            except json.JSONDecodeError as exc:
                raise RuntimeError("VERIGATE_TENANT_VAULT_KEYS must be valid JSON") from exc
            if not isinstance(tenant_key_names, dict) or not tenant_key_names:
                raise RuntimeError("VERIGATE_TENANT_VAULT_KEYS must be a non-empty JSON object")
        elif not vault_default_key:
            raise RuntimeError(
                "VERIGATE_VAULT_ISSUER_KEY is required for single-tenant Vault mode"
            )

        raw_version = os.environ.get("VERIGATE_VAULT_KEY_VERSION", "").strip()
        try:
            key_version = int(raw_version) if raw_version else None
        except ValueError as exc:
            raise RuntimeError("VERIGATE_VAULT_KEY_VERSION must be a positive integer") from exc
        raw_timeout = os.environ.get("VERIGATE_VAULT_TIMEOUT_SECONDS", "5").strip()
        try:
            timeout = float(raw_timeout)
        except ValueError as exc:
            raise RuntimeError("VERIGATE_VAULT_TIMEOUT_SECONDS must be numeric") from exc
        mount_path = os.environ.get("VERIGATE_VAULT_TRANSIT_MOUNT", "transit")

        cache_key = (
            "vault",
            vault_address,
            vault_token,
            json.dumps(tenant_key_names, sort_keys=True) if tenant_key_names is not None else None,
            vault_default_key,
            mount_path,
            key_version,
            timeout,
        )
        if _provider_cache is None or _provider_cache[0] != cache_key:
            _provider_cache = (
                cache_key,
                VaultTransitKeyProvider(
                    address=vault_address,
                    token=vault_token,
                    tenant_key_names=tenant_key_names,
                    default_key_name=vault_default_key,
                    mount_path=mount_path,
                    key_version=key_version,
                    timeout=timeout,
                ),
            )
        return _provider_cache[1]

    base_dir = os.environ.get("VERIGATE_TENANT_KEY_DIR")
    if not base_dir:
        return None
    cache_key = ("local-directory", base_dir, _passphrase())
    if _provider_cache is None or _provider_cache[0] != cache_key:
        _provider_cache = (
            cache_key,
            TenantKeyDirectoryProvider(
                base_dir=base_dir,
                encryption_passphrase=_passphrase(),
            ),
        )
    return _provider_cache[1]


def issuer_key_provider_configured() -> bool:
    """Validate remote issuer configuration before the API starts serving."""
    provider = _provider()
    if provider is None:
        return False
    if isinstance(provider, VaultTransitKeyProvider):
        provider.validate()
    return True


def current_tenant_id() -> str:
    return _current_tenant.get()


class TenantMiddleware(BaseHTTPMiddleware):
    """Expose the authenticated tenant id through current_tenant_id()."""

    async def dispatch(self, request: Request, call_next):
        tenant_id = request.headers.get(TENANT_HEADER, DEFAULT_TENANT).strip() or DEFAULT_TENANT
        try:
            validate_tenant_id(tenant_id)
        except ValueError:
            from fastapi.responses import JSONResponse

            return JSONResponse({"detail": "invalid tenant"}, status_code=401)
        token = _current_tenant.set(tenant_id)
        try:
            return await call_next(request)
        finally:
            _current_tenant.reset(token)


def issuer_private_key(private_key_path: str, tenant_id: str | None = None) -> SigningKey:
    """Return a signing handle; a remote provider never exposes private bytes."""
    provider = _provider()
    if provider is None:
        return load_private_key(private_key_path)
    return provider.get_private_key(tenant_id or current_tenant_id())


def issuer_public_key(
    public_key_path: str, tenant_id: str | None = None
) -> Ed25519PublicKey:
    provider = _provider()
    if provider is None:
        return load_public_key(public_key_path)
    return provider.get_public_key(tenant_id or current_tenant_id())


class TenantScopedStorage:
    """Route storage calls to the current tenant's isolated SQLite database."""

    def __init__(self, database_path: str):
        self.database_path = database_path
        self._stores: dict[str, Storage] = {}

    def _tenant_path(self, tenant_id: str) -> str:
        validate_tenant_id(tenant_id)
        if self.database_path == ":memory:":
            return ":memory:"
        base = Path(self.database_path)
        return str(base.parent / f"{base.stem}.tenants" / tenant_id / base.name)

    def storage_for(self, tenant_id: str | None = None) -> Storage:
        selected = tenant_id or current_tenant_id()
        validate_tenant_id(selected)
        if selected not in self._stores:
            self._stores[selected] = Storage(self._tenant_path(selected))
        return self._stores[selected]

    def __getattr__(self, name: str) -> Any:
        return getattr(self.storage_for(), name)

    def close(self) -> None:
        for store in self._stores.values():
            store.close()
