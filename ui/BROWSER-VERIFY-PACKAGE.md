# Verigate browser ProofPackage verification

Target: `ui/verify-package.html` verifies a complete `verigate-proof-package-v1`
(`verigate-authority-proof-v1` authority-lifecycle profile) fully in the browser
via WebCrypto Ed25519, mirroring the standalone `verigate-verify` CLI contract.

## Verified reference result — 2026-12-02

- Local browser reference page returned **VALID — all authority-proof-v1 checks passed**.
- **17/17 checks passed**, including package/manifest integrity, issuer trust anchor and signature, graph integrity, authority protocol, governance quorum, historical attestor authority, authorization, execution, outcome attestation, learning and post-learning authority.
- Root digest: `acf48b1bf734d0d71930bd53e6d319dd347ccd335d2b089f0c1b64fe82dd988d`.
- Package SHA-256: `093ffac6800185a8c05597de3bb3009173f8161b6179d300eef294834f0145cd`.
- Assertion-set SHA-256: `db44c24b4e52d08a071df5f0dfe86232302430a3f6e4581d93f8842841ed1161`.

## Verification scope

- package/manifest integrity digests; issuer trust anchor and Ed25519 signature;
- graph integrity, Merkle root, authority protocol assertions A1-A9 and assertion-set digest;
- governance quorum (policy fingerprint, approvals, roles, threshold and historical quorum time) and optional pinned governance-policy digests;
- historical attestor authority at `attested_at`, outcome attestation signature;
- authorization/receipt signatures evaluated at recorded execution time;
- external-state scope, Genesis authority binding, authority ledger chain,
  historical authority semantics, learning transition and post-learning ledger head.

Fail-closed: partial verification is never valid. The local browser page makes no
remote network calls; package, issuer key and optional governance pins remain in
the page.

## Trust boundary

The successful reference run reported `governance_policy_pinned = NOT PINNED`.
The embedded governance policy and quorum signatures passed cryptographic
verification, but the governor roster was not independently anchored. Supply a
trusted policy digest obtained through a separate channel before describing the
governance roster as independently trusted. The issuer public key must likewise
come from an independent trusted channel.

## Current branch status

- Base64 decoder fix and regression tests are committed on
  `feature/browser-proof-package-verify`; user-run Node suite: **8/8 PASS**.
- The standalone HTML page and its build script were generated locally for the
  browser run but are not yet committed. Add them before merge so the page is
  reproducible from the repository.
- Browser negative tests (tampered package, issuer-key substitution, altered
  signature and wrong governance pin) and CI for the final branch head remain
  pending. Do not merge until these gates pass.
