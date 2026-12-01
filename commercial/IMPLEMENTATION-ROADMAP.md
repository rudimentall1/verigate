# Verigate Commercial Implementation Roadmap

Updated: 2026-12-01
Working branch: `commercial/product-foundation`
Base: current `main` (includes the hosted USDC pilot merge, PR #89)
Status: implementation baseline and acceptance plan; this document does not claim the product is production-ready.

## Product objective

Turn Verigate into a company-buyable authorization and enforcement control plane for autonomous agents that can move money or perform privileged actions.

The product boundary stays narrow:

1. An agent proposes an exact action.
2. Verigate verifies identity, delegated capability, policy and context.
3. Verigate issues a short-lived, one-time, action-bound authorization only on ALLOW.
4. A supported enforcement adapter consumes that authorization before the side effect.
5. Verigate records signed evidence that a customer or third party can independently verify.

Do not turn Verigate into an agent framework, wallet, generic risk-scoring product or collection of unrelated hackathon demos.

## Verified repository baseline

The following points were checked against the repository and branch contents on 2026-12-01:

- Default branch is `main`. The hosted USDC pilot was merged by PR #89 at merge commit `8dc65756f8e9e3e424a07d54fd7d4f1bd1b01ee5`.
- `commercial/product-foundation` is based on that current main commit and contains four additional commercial-foundation commits. It is the working branch for this roadmap; do not make product changes directly on `main`.
- The repository already has a large protocol core: identity/capability/delegation, deterministic policy, signed one-time execution authorization, execution routing, receipts/evidence, governance and offline verification.
- FastAPI exposes versioned `/v1` routes, including authorization, execution consumption, governance and evidence endpoints.
- API-key authentication defaults to deny. Tenant mode currently uses tenant-specific API keys, tenant key directories and separate SQLite files through `TenantScopedStorage`.
- `core/storage.py` is a 2,173-line SQLite implementation with a large synchronous persistence surface and SQLite-specific transaction/schema behavior. It is not a PostgreSQL abstraction.
- Existing CI has four jobs: Python/API tests and demos, contract tests, Anna UI/Executa checks, and container/authentication checks.
- `requirements.txt` currently contains `httpx`, not the previously suspected `httpx2` entry.
- Commercial positioning and a basic production runbook exist. The runbook itself explicitly says SQLite is not a hosted high-availability database.
- The hosted USDC code path and Base Sepolia network registration are merged to main. Generating and testing the authorization/calldata path is not the same as independently proving a live Base Sepolia transfer through the hosted path. Do not claim that acceptance gate is complete without a transaction and independent receipt verification.

## Readiness matrix

| Area | Verified state | Required outcome |
|---|---|---|
| Authorization core | Implemented protocol core and extensive tests | Preserve; add conformance and integration coverage only where gaps are demonstrated |
| Hosted USDC pilot | Authorization, exact six-decimal amounts, token allowlist, calldata binding and Base Sepolia registry are present | Run controlled testnet execution, verify on-chain outcome and signed receipt independently |
| Database | SQLite only; tenant isolation is currently file-per-tenant SQLite | Backend interface, PostgreSQL implementation, schema migrations, pooling, concurrency and backup/restore tests; retain SQLite |
| Organizations and RBAC | Tenant IDs and API-key tenant binding exist; no complete organization/user/role/invitation lifecycle verified | Organizations, users, roles, membership, invitations, audit events and authorization scopes |
| SSO | Not verified as implemented | OIDC first; SAML only where a target buyer requires it |
| Key management | Local encrypted key files and tenant key directories exist | Key-provider interface, KMS integration, rotation/revocation lifecycle, recovery and tenant separation; never commit secrets |
| Web console | Anna is an existing human-facing interface; a complete general SaaS admin console is not verified | Tenant admin, agent/capability management, policies, approvals, keys, usage, evidence and incident views |
| API/SDK | FastAPI `/v1` API and Python-facing integration surfaces exist | OpenAPI contract, compatibility policy, idempotency, stable Python SDK; TypeScript/Go only against validated demand |
| Reliability | Basic container deployment and health endpoint exist | Multi-instance deployment, worker/queue only where async work requires it, graceful shutdown, retries, backpressure, HA and tested DR |
| Rate limits/quotas | SQLite-backed per-agent rate/spend tracking exists | Tenant-aware API quotas, abuse controls, distributed rate limiting and explicit 429 semantics |
| Observability | Basic application/container surface exists; production telemetry not verified | Structured logs, metrics, traces, dashboards, alerting and SLOs |
| Blockchain operations | EVM/Solana/Arc and other adapters exist at differing maturity levels | Per-adapter support matrix; finality/reorg/RPC failover/nonce/gas recovery only for adapters promoted to supported |
| Smart contracts | Existing contracts and contract CI are preserved | Independent audit, property/fuzz tests, deployment registry, multisig and emergency procedures before enterprise claims |
| Billing | No complete billing/metering lifecycle verified | Meter authorized actions/evidence, plans/limits, trial, invoices, provider webhooks and customer portal |
| Supply chain/release | CI and container build exist | Dependency/secret scanning, SBOM, signed artifacts, provenance, reproducible releases and migration/rollback notes |
| Compliance/legal | Threat model and security documentation exist | Data inventory/retention, DPA/Terms/SLA templates, GDPR workflows and SOC 2/ISO readiness plan; legal review remains external |
| Operations/support | Basic runbook exists | Incident response, on-call ownership, support process, backup/restore drills and customer escalation |
| Go-to-market | Buyer hypotheses and partner materials exist | Validate pain and budget with design partners; secure 2-3 reference pilots; publish evidence-backed case study and ROI |

## Implementation sequence

### Phase 0 — Baseline and preservation

- Keep all work on `commercial/product-foundation`.
- Reconcile branch history with current `main` before each integration.
- Inventory every integration, contract, deployment, demo and hackathon entry.
- Label each integration: supported, pilot, experimental or archived/reference.
- Do not delete, rename or rewrite existing integrations as a cleanup shortcut.
- Establish CI baseline and attach actual run links to the checkpoint.

Exit gate: branch is current with main; integration inventory exists; baseline CI is green.

### Phase 1 — SaaS identity and tenant model

- Define Organization, User, Membership, Role, Invitation and API Credential entities.
- Make tenant ownership explicit on every tenant-owned record.
- Add scoped RBAC checks at API boundaries; tenant identity must come from authenticated credentials, not an untrusted tenant header alone.
- Add API-key create/list/revoke/rotate operations with one-time secret display and hashed-at-rest storage.
- Add audit events for administrative and security-sensitive actions.
- Preserve the current tenant-key mode as a compatibility adapter during migration.

Exit gate: cross-tenant access tests cover every tenant-owned route and storage operation; legacy single-tenant behavior remains compatible.

### Phase 2 — Storage abstraction and PostgreSQL

- First characterize the current Storage API and transaction invariants with tests.
- Introduce a narrow repository/unit-of-work boundary without changing business semantics.
- Keep the existing SQLite backend and tests.
- Implement PostgreSQL schema and versioned migrations; do not attempt a mechanical SQLite-to-PostgreSQL SQL replacement.
- Add connection pooling, transaction isolation, uniqueness constraints and concurrency tests for one-time nonce consumption and spend limits.
- Add backup/restore automation and a tested recovery procedure.

Exit gate: the same contract tests pass against SQLite and PostgreSQL; concurrency tests prove single-use authorization cannot be consumed twice; restore drill passes.

### Phase 3 — Key lifecycle

- Introduce a provider interface around issuer and attestor key operations.
- Keep local encrypted files for development/self-hosted mode.
- Add one KMS integration behind configuration, with tenant-scoped key identifiers.
- Implement rotation, revocation, key-version metadata, recovery and historical verification.
- Keep governance keys in a separate trust domain.
- Fail closed if the configured KMS/provider is unavailable or returns an unexpected key identity.

Exit gate: key rotation/revocation tests, tenant isolation tests and historical receipt verification pass.

### Phase 4 — Production API and runtime reliability

- Freeze the OpenAPI v1 contract and publish compatibility rules.
- Add idempotency keys to mutating API operations where retries can otherwise duplicate state.
- Add tenant-aware rate limits and quotas with clear 429 responses.
- Add structured request/audit logs, metrics, tracing, readiness and liveness semantics.
- Add worker/queue infrastructure only for operations that need asynchronous processing.
- Add graceful shutdown, bounded retries, backpressure and multi-instance tests.

Exit gate: load and fault-injection tests meet declared SLO targets; no duplicate authorization or side effect under retry/restart scenarios.

### Phase 5 — Customer console and SDKs

- Build the commercial console as a separate presentation layer over the stable API.
- Deliver organization, user, agent, capability, policy, key, authorization, evidence and incident workflows.
- Preserve Anna as an existing interface; do not make the commercial console depend on Anna.
- Generate and test a Python SDK from OpenAPI; add TypeScript after API compatibility is stable.
- Publish runnable quickstarts and integration examples.

Exit gate: a new organization can onboard, connect an agent, define policy, inspect an authorization and verify evidence without operator intervention.

### Phase 6 — Billing and packaging

- Define usage as auditable billable units (for example, successful authorization decisions and retained evidence), not raw API calls alone.
- Add plans, quotas, trials, usage ledger, invoice generation and payment-provider webhook verification.
- Keep billing failure separate from the authorization trust boundary; do not silently grant execution authority because billing is unavailable.
- Add Docker image, Python package/release workflow, changelog, SBOM, provenance and signed release artifacts.

Exit gate: test-mode subscription lifecycle, usage reconciliation, webhook replay protection and reproducible release verification pass.

### Phase 7 — Enterprise and supported integrations

- Publish a support matrix for EVM, Solana, Arc, x402, Anna, wallet and other adapters.
- For each supported chain adapter, define finality, reorg, RPC failover, nonce/gas recovery and stuck-transaction behavior.
- Keep hackathon adapters discoverable but clearly experimental unless they pass support criteria.
- Complete external contract/security review and remediate findings.
- Prepare DPA, Terms, SLA, retention and security questionnaire materials with legal review.

Exit gate: every commercial claim maps to a tested control, a documented operational procedure or an explicit external dependency.

### Phase 8 — Paid design partners

- Validate the agent-wallet/payment authorization problem with engineering/product/security buyers.
- Treat Circle Agent Stack, Coinbase Agentic/CDP, Crossmint, Valta, Openfort, Catena Labs, Natural, AgentCash, Privy and Ampersend/Sponge as discovery prospects only, not confirmed leads.
- Offer a narrow two-week USDC authorization pilot only after the end-to-end execution gate is proven.
- The USD 5,000–15,000 range (working target USD 8,000–12,000) is a hypothesis to test, not established pricing.
- Capture measurable integration time, blocked invalid actions, auditability and operational savings.

Exit gate: signed pilot scope, one successful customer integration, independent evidence and a customer-approved reference.

## Non-negotiable preservation rules

- Never delete existing hackathon or ecosystem integrations as part of commercial cleanup.
- Never silently change public API behavior or SDK contracts.
- Prefer adapters, compatibility layers, migrations and deprecation windows.
- Do not put private keys, funded-wallet material, RPC secrets, billing secrets or customer data in Git.
- Do not broadcast a real-money transaction or deploy/upgrade a production contract without explicit user approval.
- Do not claim KMS, HA, SSO, billing, compliance certification, live payment or production readiness until implemented and independently verified.

## External dependencies and limits

Code, tests, schemas, API contracts, migrations, console implementation, deployment templates, CI, runbooks and customer materials can be prepared in the repository.

Actual cloud/KMS/billing accounts, funded test wallets, paid infrastructure, external security audits, legal review, compliance certification, on-call staffing and customer commitments require operator-controlled accounts, budget or third parties. Repository code alone cannot honestly complete those external obligations.

## Current next execution target

Start with the SaaS tenant model and storage contract, but do not implement PostgreSQL before characterizing the existing Storage transaction semantics. In parallel, establish an integration support inventory and CI evidence baseline. Keep the hosted USDC path as the first customer-facing reference flow, not as a substitute for the wider SaaS work.
