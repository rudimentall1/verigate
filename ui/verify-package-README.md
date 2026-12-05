# Browser ProofPackage verification

The feature branch contains the browser-side verification pipeline for a complete
`verigate-proof-package-v1` authority-lifecycle package. It uses WebCrypto Ed25519,
mirrors the standalone verifier contract and fails closed.

**Reference vector verified locally on 2026-12-02:** `VALID`, 17/17 checks PASS.
The governance result is `governance_policy_pinned = NOT PINNED`; the embedded
quorum is cryptographically valid, but no independently trusted governance
digest was supplied.

Base64 decoder regression tests: **8/8 PASS** (user-run). The generated
standalone HTML and build script, browser negative tests, and final-head CI
remain required before merge. See [BROWSER-VERIFY-PACKAGE.md](BROWSER-VERIFY-PACKAGE.md).
