# Commercial pilot context

## 2026-12-05 — Browser ProofPackage verifier merged; negative-test gate in progress

**Merged (verified):**
- PR #119 (Browser ProofPackage verifier, authority-proof-v1) merged into `main`
  at 2026-12-05T09:50Z. Post-merge `main` CI run `47506286087`: all four jobs
  green at HEAD `e7bcc93859e05661471e12a3a37fadc8b487a1f3`.

**Added on `feature/browser-proof-package-verify` after the merge:**
- `tests/verify-package-negative.test.mjs`: eight fail-closed browser-verifier
  tests — positive control, tampered intent payload, wrong pinned issuer key,
  altered manifest signature, wrong governance pin, correct governance pin
  (must report PINNED), malformed JSON, removed graph edge. The fixture is
  parsed only through the verifier's own `parseCanonicalJSON` so Python numeric
  tokens (e.g. `1.0`) survive round-trips.
- `scripts/export_browser_proof_fixture.py`: generates
  `tests/fixtures/authority-lifecycle-proof-package.json` in CI by reusing the
  proven `VerigateReferenceLifecycleTest._valid_manifest()` path from
  `tests/test_proof_package.py`. The first draft of this script used invented
  core APIs and was replaced; only the reference-lifecycle path is trusted.
- `.github/workflows/ci.yml` `contracts` job now exports the fixture and runs
  both browser verifier test files.

**Status of the negative-test gate:**
- CI on the fixture-script fix (`782fdfe`) and the test rewrite (`0942a09`)
  must be green before this follow-up work is proposed for merge into `main`.
- The first attempt at this gate (commit `f4014ea`) failed the `contracts` job
  because the fixture did not exist and the fixture script did not run; both
  causes are addressed by the commits above.

**Governance pinning remains an explicit limitation:**
- The browser verifier still reports `governance_policy_pinned = NOT PINNED`
  unless a trusted policy digest is supplied. The negative tests now prove the
  pin path itself (wrong pin fails closed, correct pin reports PINNED), but the
  production pinning workflow (out-of-band digest distribution) is still a
  separate task.

## Current pilot branch

- Branch: `pilot/hosted-usdc-authorizations`
- Baseline `main`: `0c9e9393e6b7621994e00abbfee0c7e74aa85094`
- All pilot work remains isolated to this branch; `main` is unchanged.

## Pilot decisions

- Preserve all existing adapters, hackathon integrations, contracts, deployment files and demos.
- Use the existing protocol-agnostic `ActionIntent` → policy/capability/dynamic-authority → signed one-time `ExecutionAuthorization` path.
- Represent USDC amounts as exact six-decimal integer units before authorization. Floats are rejected.
- Require an explicit per-network token-contract allowlist; a chain name alone is not sufficient.
- Bind the EVM chain ID, token contract, recipient, amount and deterministic ERC-20 `transfer(address,uint256)` calldata into the signed action.
- The router remains fail-closed and consumes one-time authorizations before execution; execution receipts are signed and independently verifiable.
- No private key, funded test wallet or RPC credential is committed to the repository. No live transaction has been broadcast.
- Real-money and production deployment actions remain out of scope unless explicitly approved.

## Grok review: findings worth preserving (2026-12-01)

### Assessment of the existing product

Grok's review described Verigate's core as unusually complete for an independent protocol project. The valuable implemented foundation it identified was:

- Agent identity and capability/authority graph.
- Deterministic YAML policy evaluation.
- One-time Ed25519-signed `ExecutionAuthorization`.
- Fail-closed enforcement boundary: execution must not proceed without valid authorization.
- Action-bound authorization and replay/expiry protections.
- Outcome/execution attestation and independently verifiable offline proofs.
- Audit/spend tracking, FastAPI surface, governance mechanisms and adversarial tests.

**Strategic conclusion:** Verigate's product identity is the authorization and enforcement layer between autonomous agents and consequential actions. It is not another agent framework, wallet, or generic risk-scoring service. Extend the existing authority → policy → authorization → enforcement → evidence lifecycle; do not rebuild the core.

These are Grok's assessment statements, not a fresh independent code audit. Revalidate implementation claims against the current branch and CI before using them as externally verified marketing claims.

### Gaps Grok identified

The main gap was the distance between a strong protocol core and a commercially demonstrable hosted product:

- No independently evidenced end-to-end USDC payment had yet passed through Verigate authorization and enforcement.
- x402 support was characterized as a parser/protocol foothold, not a complete payment rail.
- Hosted API and multi-tenant operation needed production hardening before external customer use.
- Local-disk key storage was identified as below a mature production security posture; plan a KMS/HSM-backed key-management path.
- Enforcement adapters must not be bypassable by alternate execution paths.
- Child processes and delegated tools need stronger transitive authority confinement.
- External production usage, independent security review and load testing were limited or absent.

Treat these as security/product workstreams, not as permission to replace existing integrations. Prioritize issues according to the actual deployment threat model and verify current status before implementation.

### Market and initial buyer hypothesis

Grok recommended starting with infrastructure for agent-wallet and x402 platforms, where a buyer needs to constrain and audit agent-initiated payments or other wallet actions.

Potential companies named for discovery/outreach (prospects only; not confirmed buyers or customers):

- Circle Agent Stack
- Coinbase Agentic / CDP
- Crossmint
- Valta
- Openfort
- Catena Labs
- Natural
- AgentCash
- Privy
- Ampersend / Sponge

Target roles: engineering, product and infrastructure/security leads responsible for agent wallets, payment execution or transaction authorization. Validate actual pain, integration fit, budget and buyer access before treating this as a qualified pipeline.

### Commercial pilot proposed by Grok

The narrow paid-pilot offer was a hosted authorization and enforcement path for one USDC payment rail:

1. Hosted `/authorize` endpoint for an agent/action request.
2. Tenant, identity, capability and deterministic policy checks.
3. One-time Ed25519-signed execution authorization bound to the exact action.
4. Fail-closed enforcement at the execution boundary.
5. One working USDC payment rail (x402 compatibility can be added where it materially helps the buyer).
6. Signed execution receipt that a customer can verify independently/offline.

Grok's suggested pilot duration was approximately two weeks. Its initial price range was USD 5,000–15,000; the refined working target discussed was USD 8,000–12,000. This is a pricing hypothesis to validate in customer discovery, not established market pricing or committed revenue.

### Product strategy derived from the review

- Sell the enforceable control point and independently verifiable evidence, not a broad promise of autonomous-agent security.
- Demonstrate one complete, observable path before expanding payment rails or adding broad features.
- The key proof is not merely generating calldata or passing mocked tests: it is a controlled end-to-end execution in which Verigate authorizes the exact USDC transfer, blocks invalid/replayed/expired or tampered actions, and produces a receipt independently verified against the actual outcome.
- Keep hosted multi-tenancy, tenant isolation, key custody, adapter-bypass resistance, delegated-tool confinement, operational observability and external security review on the production-readiness roadmap.
- Preserve hackathon/ecosystem integrations, existing adapters, contracts, deployment configurations, demos, evidence and CI. Isolate/deprecate only with an explicit compatibility plan; do not delete or rewrite them as part of the pilot.
- The user explicitly chose an implementation path based on the existing repository, not a greenfield rebuild.

## Implemented

- `core/usdc.py`: exact USDC normalization, integer base units, supported-network validation, EVM address validation, per-network token-contract allowlist and transaction-hash validation.
- `core/hosted_usdc.py`: converts hosted payment requests into canonical `ActionIntent` objects and binds deterministic ERC-20 calldata into action metadata.
- `enforcement/networks.py`: Base Sepolia registered as `base-sepolia`, chain ID `84532`, EVM execution enabled, alias `base_sepolia`.
- `tests/test_usdc.py`, `tests/test_hosted_usdc.py`, `tests/test_hosted_usdc_e2e.py`: normalization, allowlist, exact amount, network binding, calldata/recipient binding, invalid authorization, expiration, replay and signed receipt coverage.
- `_docs/stack.md`: documents the hosted USDC pilot and explicitly distinguishes callback-based test execution from a live on-chain transfer.

## Latest work and verification

- Latest branch head at context update: `feature/browser-proof-package-verify` at `0942a090f32dc8797d3b6c976b20a5225864a1c9`; CI status must be confirmed on GitHub Actions before any merge.
- Earlier CI runs on commits `6c8952a` and `e120252` failed in `test_hosted_usdc_e2e.py`. The test fixture had three issues: it built its token allowlist from the untrusted request, used a payment above the initial probation authority ceiling, and expected the wrong exception type for expired authorization. The recipient test also needed to distinguish a valid caller-selected recipient from post-signing tampering.
- These test-fixture issues were corrected in subsequent branch commits. New CI runs have been triggered; their final results must be checked before declaring the suite green.
- No local test run has been performed by this assistant. GitHub Actions is the verification source for the pushed commits.

## Remaining acceptance criteria

1. All four GitHub Actions jobs pass on the current branch head: `test`, `contracts`, `container`, `anna-ui`.
2. Review and retain the updated stack documentation and this context file.
3. Configure an operator-controlled Base Sepolia RPC endpoint and funded test wallet outside the repository.
4. Execute one explicitly approved low-value test USDC transfer; verify the transaction on-chain and independently verify the corresponding signed execution receipt.
5. Keep all existing integrations and hackathon work intact; do not merge to `main` until the pilot acceptance criteria are met.
