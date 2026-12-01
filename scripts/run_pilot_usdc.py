#!/usr/bin/env python3
"""One-shot operator pilot: authorize a 0.01 USDC transfer through the full
Verigate control-plane pipeline and broadcast it in a SINGLE flow.

P1 unified broadcast (closes the evidence-chain gap): the ExecutionRouter's
broadcaster callback writes the signed artifacts to disk and invokes
scripts/send_usdc_base_sepolia.mjs as a subprocess. The broadcaster returns
the REAL transaction hash, so the signed execution receipt carries the actual
on-chain transaction reference (status SUBMITTED instead of the earlier
two-phase FAILED artifact).

Pipeline (mirrors _docs/LIVE-USDC-RUNBOOK.md §3 and tests/test_hosted_usdc_e2e.py):
  hosted request -> build_hosted_usdc_action -> capability (PROBATION) +
  dynamic authority -> AuthorizationService().issue() -> signed one-time
  ExecutionAuthorization -> ExecutionRouter.execute_with_receipt() consumes
  the nonce, broadcasts via the .mjs subprocess, and signs a receipt that
  carries the real transaction_hash.

Secrets: Verigate signing keys are read from VERIGATE_* env vars or local
.env. The wallet key is read by the .mjs from local .env only — never
committed, never in Python.

Usage:
  python3 scripts/run_pilot_usdc.py            # full flow incl. broadcast
  python3 scripts/run_pilot_usdc.py --dry-run   # local callback, no chain
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from attest.keys import load_private_key, load_public_key  # noqa: E402
from attest.receipt import verify_execution_authorization  # noqa: E402
from attest.verify import verify_attestation  # noqa: E402
from core.authorization import AuthorizationService  # noqa: E402
from core.authority_state import DynamicAuthorityService  # noqa: E402
from core.hosted_usdc import HostedUsdcRequest, build_hosted_usdc_action  # noqa: E402
from core.models import Capability, Decision, GuardrailDecision  # noqa: E402
from core.policy import Policy  # noqa: E402
from core.storage import Storage  # noqa: E402
from enforcement.networks import NetworkRegistry  # noqa: E402
from enforcement.router import ExecutionRouter  # noqa: E402

PILOT_WALLET = "0x1429906b663608db6adeab8f975b47afbbe8c68c"
USDC_BASE_SEPOLIA = "0x036cbd53842c5426634e7929541ec2318f3dcf7e"
AMOUNT = "0.01"
TOKEN_ALLOWLIST = {"base-sepolia": USDC_BASE_SEPOLIA}
DATA_DIR = Path("data")
BROADCAST_SCRIPT = Path("scripts/send_usdc_base_sepolia.mjs")


def make_subprocess_broadcaster(receipt_path: Path):
    """Broadcaster that runs the .mjs broadcast script and returns the tx hash.

    The Router consumes the one-time nonce BEFORE calling this callback.
    Inside the callback we persist the signed artifacts for the .mjs
    tamper-binding checks, spawn the broadcaster, and surface failures as
    exceptions so the Router signs an honest FAILED receipt (never masking).
    """

    def broadcast(transaction: dict) -> str:
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_text(
            json.dumps(
                {
                    "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    "payment": PAYMENT_FACTS[0],
                    "execution_authorization": AUTHORIZATION[0],
                    "tx_envelope": transaction,
                    "dry_run": False,
                },
                indent=2,
                default=str,
            ),
            encoding="utf-8",
        )
        env = dict(os.environ)
        env["VERIGATE_PILOT_AUTH"] = str(receipt_path)
        proc = subprocess.run(
            ["node", str(BROADCAST_SCRIPT)],
            capture_output=True,
            text=True,
            env=env,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"broadcast subprocess failed (exit {proc.returncode}): {proc.stderr.strip()}"
            )
        result = json.loads(proc.stdout)
        tx_hash = result.get("transaction_hash")
        if not tx_hash:
            raise RuntimeError(f"broadcaster returned no transaction_hash: {proc.stdout.strip()}")
        return tx_hash

    return broadcast


# Populated in main() after authorization; the broadcaster closure reads them.
PAYMENT_FACTS: list[dict] = []
AUTHORIZATION: list[dict] = []


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="authorize and consume nonce, broadcast to local callback only",
    )
    args = parser.parse_args()

    private_key_path = Path(os.environ.get("VERIGATE_PRIVATE_KEY", "keys/issuer.key"))
    public_key_path = Path(os.environ.get("VERIGATE_PUBLIC_KEY", "keys/issuer.pub"))
    db_path = Path(os.environ.get("VERIGATE_DB", "data/verigate.db"))

    private = load_private_key(private_key_path)
    public = load_public_key(public_key_path)
    storage = Storage(db_path)
    router = ExecutionRouter(NetworkRegistry(), storage, public, private)
    policy = Policy.load("policies/default.yaml")

    request = HostedUsdcRequest(
        agent_id="pilot-agent-01",
        network="base-sepolia",
        token_contract=USDC_BASE_SEPOLIA,
        payee=PILOT_WALLET,
        amount=AMOUNT,
        resource="verigate-commercial-pilot",
        purpose="First authorized live USDC transfer (P0)",
    )
    action = build_hosted_usdc_action(request, expected_token_contracts=TOKEN_ALLOWLIST)
    intent = action.intent
    PAYMENT_FACTS.append(action.payment.as_dict())

    capability = Capability(
        capability_id="cap-pilot-01",
        agent_id=intent.agent_id,
        allowed_actions=("payment",),
        allowed_targets=(intent.target,),
        allowed_networks=(intent.network,),
        allowed_assets=("USDC",),
        max_per_action={"USDC": 20.0},
    )
    storage.register_capability(capability)
    authority = DynamicAuthorityService(storage).snapshot(intent.agent_id, capability.capability_id)
    decision = GuardrailDecision(
        intent_id=intent.intent_id,
        agent_id=intent.agent_id,
        decision=Decision.ALLOW,
        matched_rules=(),
        context_digest=intent.context_digest,
    )
    artifacts = AuthorizationService().issue(
        intent,
        decision,
        policy.digest,
        private,
        capability=capability,
        authority=authority,
        policy=policy,
        ttl_seconds=60,
    )
    authorization = artifacts["execution_authorization"]
    if authorization is None:
        print("No execution authorization minted — aborting.", file=sys.stderr)
        sys.exit(2)
    AUTHORIZATION.append(authorization)

    valid, reason = verify_execution_authorization(authorization, public)
    if not valid:
        print("Authorization failed independent verification:", reason, file=sys.stderr)
        sys.exit(2)

    def local_broadcast(transaction: dict) -> str:
        print("Broadcast (local callback):", json.dumps(transaction, indent=2))
        return "0xdry-run-no-chain"

    receipt_path = DATA_DIR / "pilot_receipt.json"
    broadcaster = local_broadcast if args.dry_run else make_subprocess_broadcaster(receipt_path)
    execution_receipt = router.execute_with_receipt(authorization, broadcaster)
    receipt_dict = execution_receipt.as_dict()
    receipt_ok, receipt_reason = verify_attestation(receipt_dict, public)
    if not receipt_ok:
        print("Execution receipt failed verification:", receipt_reason, file=sys.stderr)
        sys.exit(2)

    print("Decision: ALLOW (verified)")
    print("Execution receipt:", execution_receipt.payload["status"])
    print("Transaction ref:", execution_receipt.payload.get("transaction_ref"))
    if execution_receipt.payload.get("error"):
        print("Error (honest):", execution_receipt.payload["error"], file=sys.stderr)
    print("Pilot receipt saved:", receipt_path)
    if execution_receipt.payload["status"] == "FAILED":
        sys.exit(3)
    storage.close()


if __name__ == "__main__":
    main()
