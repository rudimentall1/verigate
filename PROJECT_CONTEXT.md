# Commercial pilot context

## Current branch

- Branch: `pilot/hosted-usdc-authorizations`
- Baseline `main`: `0c9e9393e6b7621994e00abbfee0c7e74aa85094`

## Pilot decisions

- Preserve all existing adapters, hackathon integrations, contracts, deployment files and demos.
- Use the existing protocol-agnostic `ActionIntent` → policy → `ExecutionAuthorization` path.
- Represent USDC amounts as exact six-decimal integer units before authorization. Floats are rejected.
- Require an explicit per-network token-contract allowlist; a chain name alone is not sufficient.
- The first pilot increment does not custody funds or broadcast transactions. It normalizes payment facts for existing authorization/enforcement layers.
- Real-money and production deployment actions remain out of scope unless explicitly approved.

## Implemented in this increment

- `core/usdc.py`: deterministic USDC normalization for supported EVM networks, exact integer units, address checks, token-contract allowlist binding and transaction-hash validation.
- `tests/test_usdc.py`: regression coverage for precision, floats, unsupported networks, address validation, contract allowlists and transaction references.

## Verification status

Tests have not yet been run in this environment after the GitHub branch writes. The next step is to run the full Python suite and targeted USDC tests against the branch checkout, then fix any failures before adding API wiring.
