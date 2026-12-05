"""Export a browser-verifiable authority-lifecycle ProofPackage fixture.

Usage:
    PYTHONPATH=. python3 scripts/export_browser_proof_fixture.py
"""

import base64
import json
from pathlib import Path

from cryptography.hazmat.primitives import serialization

from core.proof_package import build_proof_package, serialize_proof_package
from tests.test_reference_lifecycle import VerigateReferenceLifecycleTest


def main() -> int:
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
                serialization.Encoding.Raw,
                serialization.PublicFormat.Raw,
            )
        ).decode("ascii")

        nodes = package["package"]["manifest"]["payload"]["nodes"]
        policy_digests = sorted(
            {
                node["data"].get("governance_policy_sha256")
                for node in nodes
                if node.get("type") == "governance_action"
                and isinstance(node.get("data"), dict)
                and node["data"].get("governance_policy_sha256")
            }
        )

        fixture = json.loads(raw)
        fixture["__test_issuer_public_key_b64"] = issuer_public_b64
        fixture["__test_governance_policy_sha256"] = (
            policy_digests[0] if policy_digests else None
        )

        output_dir = Path("tests/fixtures")
        output_dir.mkdir(parents=True, exist_ok=True)
        target = output_dir / "authority-lifecycle-proof-package.json"
        target.write_text(
            json.dumps(fixture, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(f"Wrote {target}")
        return 0
    finally:
        lifecycle.tearDown()


if __name__ == "__main__":
    raise SystemExit(main())
