"""Generate the authority-lifecycle ProofPackage fixture for browser tests.

Produces tests/fixtures/authority-lifecycle-proof-package.json consumed by
tests/verify-package-negative.test.mjs.

Implementation reuses the proven reference-lifecycle path from
tests/test_reference_lifecycle.py (the same path used by
tests/test_proof_package.py): a complete, production-code-built,
signed authority-lifecycle manifest is wrapped into a ProofPackage.
No private key material is written to disk or to the repository.

Usage (as run in CI):
    PYTHONPATH=. python3 scripts/export_browser_proof_fixture.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from core.proof_package import build_proof_package, serialize_proof_package


def main() -> int:
    # Import lazily so a missing optional dependency fails with a clear error.
    from tests.test_reference_lifecycle import VerigateReferenceLifecycleTest

    lifecycle = VerigateReferenceLifecycleTest(
        "test_reference_lifecycle_is_offline_verifiable"
    )
    lifecycle.setUp()
    try:
        manifest = lifecycle._valid_manifest()
        package = build_proof_package(manifest)
        raw = serialize_proof_package(package)

        payload = manifest.get("payload", {})
        nodes = payload.get("nodes", [])

        # The pinned issuer key must equal the manifest's own issuer key; the
        # test derives the pin from the package itself, mirroring the trust
        # model: the caller must pin the issuer key through a separate channel.
        issuer_public_key_b64 = manifest.get("issuer_public_key_b64")
        if not issuer_public_key_b64:
            raise RuntimeError("manifest does not expose issuer_public_key_b64")

        governance_policy_sha256 = None
        for node in nodes:
            if node.get("type") == "governance_action":
                candidate = (node.get("data") or {}).get("governance_policy_sha256")
                if candidate:
                    governance_policy_sha256 = candidate
                    break

        fixture = json.loads(raw.decode("utf-8"))
        fixture["__test_issuer_public_key_b64"] = issuer_public_key_b64
        fixture["__test_governance_policy_sha256"] = governance_policy_sha256

        out_dir = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "authority-lifecycle-proof-package.json"
        out_path.write_text(
            json.dumps(fixture, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(f"wrote {out_path}")
        return 0
    finally:
        try:
            lifecycle.storage.close()
        except Exception:
            pass
        lifecycle.tmp.cleanup()


if __name__ == "__main__":
    sys.exit(main())