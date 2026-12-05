"""Export a browser-verifiable proof package fixture for offline tests.

Usage: PYTHONPATH=. python scripts/export_browser_proof_fixture.py
"""

import base64
import json
import pathlib
import sys

from cryptography.hazmat.primitives import serialization

from core.proof_package import build_proof_package, serialize_proof_package
from tests.test_reference_lifecycle import VerigateReferenceLifecycleTest

def main():
    lifecycle = VerigateReferenceLifecycleTest(
        methodName="test_reference_lifecycle_is_offline_verifiable"
    )
    lifecycle.setUp()
    try:
        manifest = lifecycle._valid_manifest()
        package = build_proof_package(manifest)
        raw = serialize_proof_package(package)

issuer_public_b64 = base64.b64encode(
            lifecycle.public_key.public_bytes(
                serialization.Encoding.Raw, serialization.PublicFormat.Raw
            )
        ).decode()

nodes = package["package"]["manifest"]["payload"]["nodes"]
        policy_digests = sorted(
            {
                n["data"].get("governance_policy_sha256")
                for n in nodes
                if n.get("type") == "governance_action"
                and isinstance(n.get("data"), dict)
            }
        )

fixture = json.loads(raw)
        fixture["__test_issuer_public_key_b64"] = issuer_public_b64
        fixture["__test_governance_policy_sha256"] = (
            policy_digests[0] if policy_digests else None
        )

out = pathlib.Path("tests/fixtures")
        out.mkdir(parents=True, exist_ok=True)
        target = out / "authority-lifecycle-proof-package.json"
        target.write_text(
            json.dumps(fixture, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print("wrote", target)
        return 0
    finally:
        lifecycle.tearDown()

if __name__ == "__main__":
    sys.exit(main())
