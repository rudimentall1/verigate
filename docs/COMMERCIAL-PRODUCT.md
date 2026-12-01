# Verigate Commercial Product Foundation

Status: foundation plan and operating boundary for the commercial product. This is not a declaration of production readiness. The verified implementation baseline, workstream status and acceptance gates are maintained in [`commercial/IMPLEMENTATION-ROADMAP.md`](../commercial/IMPLEMENTATION-ROADMAP.md).

## Product

Verigate is an authorization and enforcement control plane for autonomous agents and other automated systems that can move money or perform privileged actions.

The commercial promise is narrow and verifiable:

1. an agent proposes an exact action;
2. Verigate evaluates identity, delegated capability, policy and context;
3. Verigate issues a short-lived, action-bound, one-time authorization only when allowed;
4. an enforcement adapter checks that authorization before the side effect;
5. the organization receives portable, independently verifiable evidence.

Verigate does not claim to control effects that bypass a supported enforcement adapter.

## Product surfaces

### Core control plane

- policy and capability evaluation;
- signed decisions and one-time execution authorizations;
- replay, expiry and tamper protection;
- evidence manifests and offline verification;
- tenant isolation and audit history.

### Enterprise operations

- organization and tenant administration;
- role-based access control;
- API key lifecycle and rotation;
- policy versioning, approval and rollback;
- operational audit exports;
- health, readiness and service-level telemetry.

### Execution adapters

Adapters remain separate from the protocol-agnostic core. Existing x402, EVM, Solana, Arc, Anna, wallet and other integrations are preserved. Hackathon-specific and experimental work remains available but is not presented as part of the supported commercial surface until it meets the support matrix.

## Repository organization policy

No existing integration or experiment is deleted as part of commercial hardening.

- `core/`, `attest/` and the supported `api/` surface are product code.
- `enforcement/`, `integrations/`, `adapters/` and `x402/` are integration surfaces.
- `hackathons/`, `demo*.py`, experimental submissions and archived material are reference or experimental assets.
- `docs/` contains product, security and deployment documentation; claims must identify whether they are tested, pilot-only or planned.

Future cleanup should use small moves with characterization tests and documentation updates, never a destructive rewrite.

## Commercial readiness gates

A release is commercially supportable only when it has:

- a reproducible build and signed release artifact;
- dependency and secret scanning;
- passing unit, integration, contract and container checks;
- documented supported versions and migration path;
- production authentication enabled by default;
- tenant isolation tests;
- backup, restore and incident-response procedures;
- explicit adapter support and evidence status;
- an owner, SLO and escalation path.

SQLite remains a supported local and pilot mode. A managed relational database, migrations and a tested high-availability deployment are prerequisites for the hosted enterprise offering; they must not be implied by the local SQLite implementation.

## Buyer-oriented packages

- **Developer:** self-hosted control plane, SDKs, verifier and supported adapters.
- **Team:** tenant administration, policy workflows, audit exports, telemetry and managed deployment guidance.
- **Enterprise:** SSO/RBAC, KMS/HSM integration, HA/DR, support SLA, security documentation and contractually defined adapter coverage.

Pricing and packaging are commercial decisions, not security claims. Metering should be based on authorized actions and retained evidence only after the usage model is instrumented and tested.
