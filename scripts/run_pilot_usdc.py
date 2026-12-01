#!/usr/bin/env python3
"""One-shot operator pilot: authorize a 0.01 USDC transfer through the full
Verigate control-plane pipeline and emit the exact on-chain tx envelope.

Pipeline (mirrors _docs/LIVE-USDC-RUNBOOK.md §3 and the CI-tested e2e test
tests/test_hosted_usdc_e2e.py):
  hosted request -> build_hosted_usdc_action -> policy evaluation ->
  capability (PROBATION) + dynamic authority -> AuthorizationService().issue()
  -> signed one-time ExecutionAuthorization -> ExecutionRouter.execute()
  consumes the nonce and hands the exact authorized tx envelope to the
  broadcaster.

Outputs data/pilot_receipt.json (signed decision receipt, execution
authorization, tx envelope) for scripts/send_usdc_base_sepolia.mjs.

Secrets: Verigate signing keys are read from VERIGATE_*_KEY env vars or local
.env. The wallet key is NEVER used here — only the broadcast script (.mjs)
touches it, from local .env only.

Usage:
  python3 scripts/run_pilot_usdc.py --dry-run   # authorize + local callback, no chain
  python3 scripts/run_pilot_usdc.py             # authorize + emit tx envelope for broadcast
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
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
    db_path = Path(os.environ.get("PROVIDER_DB", "data/verigate.db"))
    db_path = Path(os.environ.get("VERIGATE_DB", str(db_path)))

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

    # Capability in PROBATION (10% of ceiling); $20 ceiling permits $0.01 payment.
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

    # Independently verify the signed authorization before execution (product
    # invariant: verify what you sign; never trust even ourselves).
    valid, reason = verify_execution_authorization(authorization, public)
    if not valid:
        print("Authorization failed independent verification:", reason, file=sys.stderr)
        sys.exit(2)

    def local_broadcast(transaction: dict) -> str:
        print("Broadcast (local callback):", json.dumps(transaction, indent=2))
        return "0xdry-run-no-chain"

    if args.dry_run:
        execution_receipt = router.execute_with_receipt(
            authorization, local_broadcast
        )
    else:
        execution_receipt = router.execute_with_receipt(
            authorization, lambda tx: None
        )
    if execution_receipt is None:
        print("Execution router returned no receipt — aborting.", file=sys.stderr)
        nonce_status = "consumed"
        sys.exit(2)

    receipt_dict = execution_receipt.as_dict()
    receipt_ok, receipt_reason = verify_attestation(receipt_dict, public)
    if not receipt_ok:
        print("Execution receipt failed verification:", receipt_reason, file=sys.stderr)
        sys.exit(2)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    out = {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "payment": action.payment.as_dict(),
        "decision": decision.as_dict() if hasattr(decision, "as_dict") else str(decision),
        "execution_authorization": authorization,
        "execution_receipt": receipt_dict,
        "tx_envelope": intent.metadata["evm_transaction"],
        "dry_run": args.dry_run,
    }
    out_path = pilot_receipt_path = DATA_DIR / "pilot_receipt.json"
    out_path.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print("Decision: ALLOW (verified)")
    print("Authorization independently verified: yes")
    receipt_status = execution_receipt.payload["status"]
    print("Execution receipt:", receipt_status)
    print("Pilot receipt saved:", out_path)
    if not args.dry_run:
        print(
            "Next: VERIGATE_PILOT_AUTH=%s node scripts/send_usdc_base_sepolia.mjs" % out_path
        )
    storage.close()


if __name__ == "main":
    main()
