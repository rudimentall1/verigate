# Verigate browser verification — docs anchor (work in progress)

Target: `ui/verify-package.html` verifies a complete `verigate-proof-package-v1`
(`verigate-authority-proof-v1` authority-lifecycle profile) fully in the browser
via WebCrypto Ed25519, mirroring the standalone `verigate-verify` CLI contract.

Scope per GENESIS-PLAN (CFO-facing verification, Days 3-4):
- package/manifest integrity digests; trust anchor = pinned issuer public key;
- issuer signature; graph integrity + Merkle root;
- authority protocol assertions A1-A9 + assertion-set digest;
- governance quorum (policy fingerprint, approvals, roles, threshold, historical
  quorum time) + optional pinned governance policy digests (NOT PINNED shown otherwise);
- historical attestor authority at attested_at; outcome attestation signature;
- authorization/receipt signatures evaluated at recorded execution time;
- external-state scope, Genesis authority binding, authority ledger chain,
  historical authority semantics, learning transition, post-learning ledger head.

Fail-closed: partial verification is never valid. No network calls; the package
and keys never leave the page.

Status: in progress on this branch. Do not merge until page + docs + tests land
together and all four CI jobs pass on the branch head.