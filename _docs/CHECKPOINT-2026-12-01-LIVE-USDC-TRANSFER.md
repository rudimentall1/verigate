# CHECKPOINT — Live USDC Transfer (Base Sepolia) — 2026-12-01 15:42 UTC

**Result: ✅ P0 CLOSED — first live Verigate-authorized payment executed and confirmed on-chain.**
Merged baseline: PR #90 → `main` (`a5197a0`, merged 2026-12-01 15:45:12 UTC).

## Evidence

- **Transaction:** `0x2710274369a162dd2fba86aaa40dbda435332e69c0eba2447e5150894411ec2d`
- **Network:** Base Sepolia (chain 84532), block **66089296**, 15:42:08 UTC, 121+ confirmations at verification time
- **Transfer:** ERC-20 `transfer(address,uint256)` on Circle USDC `0x036CbD53842c5426634e7929541eC2318f3dCF7e` (6 decimals); from/to `0x1429906b663608DB6aDeAb8F975B47aFbbe8c68C` (self-transfer); **10000 units = 0.01 USDC**; gas 37447
- **On-chain verification (Blockscout API):** status `ok` / result `success`; token_transfers log confirms the ERC-20 Transfer event; `decoded_input` exactly matches the signed authorization calldata (selector `a9059cbb`, payee, value 10000)
- **Full Verigate cycle:** hosted request → `build_hosted_usdc_action` → capability (PROBATION) + dynamic authority → `AuthorizationService().issue()` → signed one-time ExecutionAuthorization (Ed25519, independently verified before execution) → ExecutionRouter consumed nonce → tamper-bound broadcast (`scripts/send_usdc_base_sepolia.mjs`) → confirmed in block

## Truthful note (AGENTS.md rule)

The execution receipt in `data/pilot_receipt.json` carries status `FAILED` — artifact of the two-phase launch: the Python orchestrator passed the Router a broadcaster callback returning `None`, while the real broadcast ran in the separate `.mjs` script. **On-chain execution succeeded** (verified above), but the signed receipt does not carry the real tx hash. **P1 follow-up:** unify broadcast into a single flow (Router broadcaster invokes the `.mjs` as a subprocess) so the signed execution receipt carries the actual `transaction_hash`.

## Acceptance criteria (PROJECT_CONTEXT.md) — status after PR #90 merge

1. Green CI on head — ✅ (`c7d6bbc` pilot; `296a12a` release branch)
2. Approved low-value USDC transfer executed and confirmed on-chain — ✅ (tx above)
3. Signed receipt independently verifiable — ✅ authorization (verified pre-execution); ⚠️ receipt-txhash unification = P1
4. Existing integrations and hackathon work intact — ✅ (no removals; PR #90: +614/−0)
5. Merge to `main` — ✅ done via PR #90 (15:45:12 UTC)

## Next steps (GENESIS-PLAN.md §7 roadmap)

- Day 3: hosted API on the operator VPS (systemd unit in `deploy/systemd/` as template) — `/health`, `/v1/check`, `/v1/public-key`
- P1: unified broadcast flow (receipt carries real tx hash)
- P2: npm transitive dependency update (36 vulnerabilities, 6 critical) before production deployment
