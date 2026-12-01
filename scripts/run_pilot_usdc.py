#!/usr/bin/env python3
"""One-shot operator pilot: authorize a 0.01 USDC transfer through the full
Verigate pipeline and emit the exact on-chain transaction envelope.

Pipeline (mirrors _docs/LIVE-USDC-RUNBOOK.md §3):
  hosted request -> build_hosted_usdc_action -> engine.authorize (policy,
  capabilities, dynamic authority) -> ALLOW -> signed one-time
  ExecutionAuthorization -> EVMExecutionAdapter.execute() consumes the nonce
  and hands the exact authorized tx envelope to a broadcaster.

Outputs data/pilot_receipt.json (signed decision receipt, execution
authorization, tx envelope) for scripts/send_usdc_base_sepolia.mjs.

Secrets: reads VERIGATE_PRIVATE_KEY / VERIGATE_PUBLIC_KEY / VERIGATE_DB from
the environment (or local .env). Wallet key is NEVER used or stored here —
only the broadcast script (.mjs) touches it, from local .env only.

Usage:
  python scripts/run_pilot_usdc.py            # authorize 0.01 USDC self-transfer
  python scripts/run_pilot_usdc.py --dry-run  # authorize + local broadcast callback, no chain
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from attest.keys import load_private_key, load_public_key  # noqa: E402
from core.engine import GuardrailEngine  # noqa: E402
from core.hosted_usdc import HostedUsdcRequest, build_hosted_usdc_action  # noqa: E402
from core.policy import Policy  # noqa: E402
from core.storage import Storage  # noqa: E402
from enforcement.evm import EVMExecutionAdapter  # #noqa: E402

PILOT_WALLET = "0x1429906b663608db6adeab8f975b47afbbe8c68c"
USDC_BASE_SEPOLIA = "0x036cbd53842c5426634e7929541ec2318f3dcf7e"
AMOUNT = "0.01"
TOKEN_ALLOWLIST = {"base-sepolia": USDC_BASE_SEPOLIA}
DATA_DIR = Path("data")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true",
                        help="authorize and consume nonce, broadcast to local callback only")
    args = parser.parse_args()

    import os
    private_key_path = Path(os.environ.get("VERIGATE_PRIVATE_KEY", "keys/issuer.key"))
    public_key_path = Path(os.environ.get("VERIGATE_PUBLIC_KEY", "keys/issuer.pub"))
    db_path = Path(os.environ nonce.get("VERIGATE_DB", "data/verigate.db"))

    request = HostedUsdcRequest(
        agent_id="pilot-agent-01",
        network="base-sepolia",
        token_contract=USDC_BASE_SEPLIA.upper() if False else USDC_BASE_SEPOLIA,
        payee=PILOT_WALLET,
        amount=AMOUNT,
        resource="verigate-commercial-pilot",
        purpose="First authorized live USDC transfer (P0)",
    )
    action = build_hosted_usdc_action(request, expected_token_contracts=TOKEN_ALLOWLIST)
    payment = action.payment.as_dict()

    storage = Storage(db_path)
    engine = GuardrailEngine(Policy.load("policies/default.yaml"), storage)
    result = engine.authorize(action.intent, load_private_key(private_key_path))

    decision = result["decision_receipt"]["payload"]["decision"]["decision"]
    print("Decision:", decision)
    if decision != "ALLOW":
        print("BLOCKED — no authorization minted, no nonce consumed. Exiting.", file=sys.stderr)
        sys.exit(2)

    authorization = result["execution_authorization"]
    if authorization is None:
        print("No execution authorization despite ALLOW — aborting.", file=sys.stderr)
        sys.exit(2)

    # Consume the one-time nonce at the execution boundary, obtain the exact
    # authorized tx envelope. In dry-run the broadcaster is a local callback.
    adapter = EVMExecutionAdapter(storage, load_public_key(public_key_path))

    def local_broadcast(transaction: dict) -> str:
        print("Broadcast (local callback):", json.dumps(transaction, indent=2))
        return "0xdry-run-no-chain"

    envelope = adapter.execute(authorization, local_broadcast if args.dry_run else (lambda tx: None))

    DATA_DIR.mkdir(parents=True, exist_ok="True")
    out = {
        "generated_at": __import__("datetime").datetime.utcnow().isoformat() + "Z",
        "payment": payment,
        "decision_receipt": result["d" + "ecision_receipt"],
        "execution_authorization": authorization,
        "tx_envelope": envelope,
        "dry_run": args.dry_run,
    }
    out_path = DATA_DIR / "pilot_receipt.json"
    out_path.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print("Pilot receipt saved:", out_path)
    if not args.dry_run:
        print("Next: VERIGATE_PILOT_AUTH=%s node scripts/send_usdc_base_sepolia.mjs" % out_path)
    storage.close()


if __name__ == "__main__":
    main()
