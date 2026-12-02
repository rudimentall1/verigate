# Browser ProofPackage verification (ui/verify-package.html) — work in progress

This branch implements CFO-facing verification for GENESIS Day 3–4: a browser
page that fully verifies a `verigate-proof-package-v1` with the
`verigate-authority-proof-v1` authority-lifecycle profile, entirely offline via
WebCrypto Ed25519, mirroring the standalone `verigate-verify` CLI contract.

Status: in progress. Do not merge until the page, docs and tests land in this
same branch and all four CI jobs pass on the branch head.
