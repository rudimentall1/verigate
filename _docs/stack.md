# Verigate — Stack

## Runtime

- Python 3
- Core: standard library plus cryptography and PyYAML
- API: FastAPI + Pydantic + Uvicorn
- Persistence: SQLite through the Storage abstraction
- Tests: Python unittest discovery

## Core

- `core.models`: PaymentIntent, ActionIntent, AgentIdentity, Capability and decisions
- `core.policy` + `core.rules`: deterministic policy evaluation
- `core.identity`: cryptographic identity registry and agent-signed intent verification
- `core.authorization`: portable execution authorization and evidence linkage
- `core.capabilities`: active authority registry, effective-chain validation and revocation
- `core.authority`: authority graph, delegation proof and constrained capability delegation
- `core.authority_state`: deterministic dynamic authority state, bounded promotion/demotion and evidence-driven authority limits
- `core.adversarial`: mutation-based attack corpus for signed authority and fail-closed verification
- `core.policy_version`: immutable policy-version artifacts, issuer signatures, governed publication and monotonic lineage verification
- `core.governance`: signed authority reset, quorum/role-separated governance approvals, action/policy digests and epoch recovery validation
- `core.engine`: orchestration and identity/capability-bound authorization paths with dynamic authority enforcement
- `core.storage`: audit/rate/spend state plus identity, capability, graph, authority history, resets, persisted governance approvals, governed policy publication records and immutable policy-control actions
- `core.usdc`: exact six-decimal USDC normalization, integer base units, network/token allowlists and EVM address/hash validation
- `core.hosted_usdc`: hosted USDC request normalization into a canonical ActionIntent with ERC-20 transfer calldata bound to the signed action

## Evidence and authorization

- Ed25519 signing and independent verification
- DecisionReceipt for signed decision evidence
- ExecutionAuthorization for short-lived, nonce-bound execution authority

## Enforcement

- Chain-independent ExecutionAdapter protocol
- Local fail-closed adapter
- Dependency-light EVM adapter and RPC path
- Solana execution adapter and RPC path
- Base Sepolia EVM network registration (chain ID 84532; alias `base_sepolia`)
- Execution receipts and confirmation monitoring

## Integrations

- x402 payment parser
- CoinMarketCap RWA adapter under `adapters/cmc`
- Hackathon-specific material under `hackathons/`

## Hosted USDC pilot status

- Base Sepolia transaction payload generation is implemented; ERC-20 `transfer(address,uint256)` calldata is deterministic and binds the recipient and integer amount.
- The hosted flow uses the existing policy, capability, one-time execution authorization, fail-closed router and signed execution receipt path.
- The test broadcaster is a callback. A live Base Sepolia broadcast requires an operator-configured RPC endpoint and funded test wallet; no private key or funded wallet is stored in the repository.
- Payload generation and mocked execution tests do not constitute evidence of a live on-chain transfer.

## Testing convention

Prefer tests at the highest practical seam and assert observable security behavior: authorization issuance, rejection, replay protection, tamper rejection, broadcast count, confirmation, and evidence.

## Commands

Full suite:
`PYTHONPATH=. python3 -m unittest discover -s tests -v`

API:
`uvicorn api.main:app --reload`
