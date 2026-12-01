# CHECKPOINT — P1 Unified Broadcast CLOSED (2026-12-01 16:04 UTC)

## ✅ Result
Second live run of `scripts/run_pilot_usdc.py` (with idempotent capability reuse) produced a signed execution receipt with **status SUBMITTED carrying the real on-chain transaction hash** — the evidence-chain gap is closed.

- **Transaction:** `0x0f031c5263bcfed6eaab7c109bf250ab28a1ceb47c41c50d6ccaf6ec36d793f3`
- **Network:** Base Sepolia (chain 84532), block **66095921**, 2026-12-01 16:04:13 UTC, 120+ confirmations
- **Transfer:** 0.01 USDC (10000 units), Circle USDC `0x036CbD...f7e`, self-transfer, gas 37447, account nonce 51
- **On-chain verification (Blockscout API):** status ok / result success; `decoded_input` = `transfer(address,uint256)` with the exact authorized calldata (selector `a9059cbb`, payee, value 10000)
- **Receipt:** signed Ed25519 execution receipt, status SUBMITTED, `transaction_ref` = the real tx hash, independently verified with `verify_attestation`

## Evidence-chain integrity (the seam auditors check)
- Run 1 (15:42 UTC): tx `0x2710...1ec2d` on-chain success; receipt FAILED (two-phase artifact) — honest note kept
- Run 2 (16:04 UTC): tx `0x0f03...93f3` on-chain success; receipt SUBMITTED with real hash — **clean end-to-end**
- Fix applied to enable run 2: idempotent capability registration in the pilot script (reuse existing `cap-pilot-01`; duplicate registration is a core integrity invariant — reuse, never re-register)

## Day 3 note — hosted API port conflict
The verigate-api systemd service is restarting in a loop: port 8000 is occupied by an unrelated `python3` process (PID 3469999, listening 0.0.0.0:8000) that returns 404 for `/health` (it is NOT the Verigate app). Resolution: identify and stop that process, then `systemctl restart verigate-api`. Also noted: the operator API key `QEI0...IMd8` passed through chat — treat as compromised for production; rotate before any real client onboarding (one command: new `secrets.token_urlsafe(32)` → replace in `.env` → `systemctl restart verigate-api`).
