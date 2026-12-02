"""Per-request tenant resolution and issuer key loading.

Backward compatible by default: without VERIGATE_TENANT_KEY_DIR set, every
call resolves exactly the way api/main.py always has -- one global issuer
key file, tenant header ignored. Setting VERIGATE_TENANT_KEY_DIR switches
every issuer key load in the API to a per-tenant keypair on disk under that
directory (see attest.key_provider.TenantKeyDirectoryProvider), selected by
the X-Verigate-Tenant request header.

The governance key is deliberately out of scope here: it is a single shared
authority across all tenants by design, not per-tenant.
"""
from __future__ import annotations

import json
import os
from contextvars import ContextVar
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from attest.key_provider import IssuerKeyProvider, TenantKeyDirectoryProvider
from attest.vault_transit import VaultTransitKeyProvider
from attest.keys import load_private_key, load_public_key
from core.storage import Storage

TENANT_HEADER = "x-verigate-tenant"
DEFAULT_TENANT = "default"

_current_tenant: ContextVar[str] = ContextVar("verigate_tenant", default=DEFAULT_TENANT)
_provider_cache: tuple[tuple, IssuerKeyProvider] | None = None


def validate_tenant_id(tenant_id: str) -> None:
    if not tenant_id or "/" in tenant_id or "\\" in tenant_id or ".." in tenant_id:
        raise ValueError(f"invalid tenant_id: {tenant_id!r}")


def tenant_key_mode() -> bool:
    return bool(os.environ.get("VERIGATE_TENANT_KEY_DIR"))


def _passphrase() -> bytes | None:
    raw = os.environ.get("VERIGATE_KEY_PASSPHRASE")
    return raw.encode("utf-8") if raw else None


def _provider() -> TenantKeyDirectoryProvider | None:
    """Multi-tenant mode is off unless VERIGATE_TENANT_KEY_DIR is set."""
    global _provider_cache
    base_dir = os.environ.get("VERIGATE_TENANT_KEY_DIR")
    if not base_dir:
        return None
    if _provider_cache is None or _provider_cache[0] != base_dir:
        _provider_cache = (
            base_dir,
            TenantKeyDirectoryProvider(base_dir=base_dir, encryption_passphrase=_passphrase()),
        )
    return _provider_cache[1]


def current_tenant_id() -> str:
    return _current_tenant.get()


class TenantMiddleware(BaseHTTPMiddleware):
    """Reads X-Verigate-Tenant and exposes it via current_tenant_id() for
    the duration of the request. Harmless when multi-tenant mode is off:
    nothing reads the resolved tenant id in that case."""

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


def issuer_private_key(
    private_key_path: str, tenant_id: str | None = None
) -> Any:
    """Load the issuer signing handle for the given (or current-request) tenant.

    The handle may perform signing remotely; private key bytes never need to
    enter the Verigate process. With no provider configured, the legacy local
    key-file behavior is unchanged.
    """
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
