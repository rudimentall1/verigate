# Commercial pilot context

## Current branch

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

## Implemented

- `core/usdc.py`: exact USDC normalization, integer base units, supported-network validation, EVM address validation, per-network token-contract allowlist and transaction-hash validation.
- `core/hosted_usdc.py`: converts hosted payment requests into canonical `ActionIntent` objects and binds deterministic ERC-20 calldata into action metadata.
- `enforcement/networks.py`: Base Sepolia registered as `base-sepolia`, chain ID `84532`, EVM execution enabled, alias `base_sepolia`.
- `tests/test_usdc.py`, `tests/test_hosted_usdc.py`, `tests/test_hosted_usdc_e2e.py`: normalization, allowlist, exact amount, network binding, calldata/recipient binding, invalid authorization, expiration, replay and signed receipt coverage.
- `_docs/stack.md`: documents the hosted USDC pilot and explicitly distinguishes callback-based test execution from a live on-chain transfer.

## Latest work and verification

- Latest branch head at context update: see GitHub branch `pilot/hosted-usdc-authorizations`.
- Earlier CI runs on commits `6c8952a` and `e120252` failed in `test_hosted_usdc_e2e.py`. The test fixture had three issues: it built its token allowlist from the untrusted request, used a payment above the initial probation authority ceiling, and expected the wrong exception type for expired authorization. The recipient test also needed to distinguish a valid caller-selected recipient from post-signing tampering.
- These test-fixture issues were corrected in subsequent branch commits. New CI runs have been triggered; their final results must be checked before declaring the suite green.
- No local test run has been performed by this assistant. GitHub Actions is the verification source for the pushed commits.

## Remaining acceptance criteria

1. All four GitHub Actions jobs pass on the current branch head: `test`, `contracts`, `container`, `anna-ui`.
2. Review and retain the updated stack documentation and this context file.
3. Configure an operator-controlled Base Sepolia RPC endpoint and funded test wallet outside the repository.
4. Execute one explicitly approved low-value test USDC transfer; verify the transaction on-chain and independently verify the corresponding signed execution receipt.
5. Keep all existing integrations and hackathon work intact; do not merge to `main` until the pilot acceptance criteria are met.
