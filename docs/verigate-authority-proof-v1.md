# Verigate Authority Proof Protocol v1

## Status

This document defines the interoperable verification contract for `verigate-authority-proof-v1`.

A conforming verifier MUST be able to verify a portable proof from the supplied JSON package and a trusted issuer public key. It MUST NOT require Verigate SQLite state, an API server, authority caches, or the issuer's runtime.

## Trust model

The issuer public key is the trust anchor. A verifier MUST obtain it from an independent trusted channel. The public key embedded in the signed manifest identifies the issuer but is not, by itself, a trust decision.

The authority-lifecycle package also carries the governance policy and member public keys used for attestor registration. A verifier MUST cryptographically verify the policy fingerprint, every approval signature, member role, signer uniqueness, required roles, threshold, and historical validity window. This establishes that the action was approved by a quorum of the keys declared in that policy. It does **not** independently establish that those keys were the organisation's authorised governors. The standalone CLI accepts `--trusted-governance-policy-sha256 SHA256`; obtain each supplied digest through a separate trusted channel, not from the proof being verified. Repeat the flag for each policy version that is trusted, and the verifier requires every governance action in the attestor lineage to match one of those pinned digests. Without a supplied pin, the proof may still be cryptographically valid, but `governance_policy_trust_anchor.pinned` is `false` (the text report says `NOT PINNED`) and the embedded governor roster is not independently trusted. An issuer-signed policy node is evidence of which policy was presented, not an independent governance root of trust.

## Verification layers

A verifier MUST fail closed and perform these checks:

1. **Package integrity** — `package_sha256` equals the canonical SHA-256 of `package`.
2. **Manifest integrity** — `manifest_sha256` equals the canonical SHA-256 of `manifest`.
3. **Issuer signature** — the Ed25519 signature covers the canonical manifest payload.
4. **Trust anchor** — when a trusted public key is supplied, it equals the manifest issuer key.
5. **Graph integrity** — every node data hash, edge reference, node inventory, graph counts, and Merkle root match the signed manifest.
6. **Authority protocol** — authority-lifecycle proofs contain exactly the signed `verigate-authority-proof-v1` assertions and their assertion-set digest.
7. **Governance quorum and trust anchor** — for governed attestor lineage, the governance policy fingerprint and member-key fingerprints are valid; each Ed25519 approval signs the exact action; member roles, unique signers/nonces, required roles, and quorum threshold pass. Historical validity is evaluated at the latest issue time among the action and its approvals, when the complete quorum first existed, rather than against the verifier's current clock. When one or more `--trusted-governance-policy-sha256` values are supplied, every policy digest in the lineage MUST match that allowlist or verification fails. Without a pin, the verifier explicitly reports `pinned=false`; cryptographic quorum validation alone does not establish the organisation's trusted governor roster.
8. **Authorization** — the execution authorization signature, identity, capability, action, authority snapshot, policy bindings, timing, and execution graph bindings are valid.
9. **Historical authority** — the authorization's committed ledger head resolves to a valid historical ledger prefix; later ledger events MUST NOT invalidate the historical proof.
10. **Execution** — the execution receipt is cryptographically bound to the authorization.
11. **Outcome** — the outcome claim is bound to an independently generated `observed_effect` artifact, its exact observation digest/evidence reference/result digest, the execution receipt, and an independent attestation. The `observed_effect` artifact MUST be carried as a first-class proof node. The Ed25519 attestation signature MUST verify against the registered attestor key; its key fingerprint, type, and expiry scope MUST match the latest governance-approved registration or rotation, and expiry/revocation MUST be evaluated at `attested_at`.
12. **Learning** — the authority event MUST be deterministic from the terminal outcome: `SUCCEEDED → EXECUTION_CONFIRMED` and `FAILED → EXECUTION_FAILED`; its identity, claim reference, event id, attestation metadata, and exact ledger entry MUST agree.
13. **Historical authority** — the pre-execution authority snapshot MUST be reproducible from the signed authority policy and the committed historical ledger prefix; counters, state, multiplier, reason, and policy window MUST recompute exactly.
14. **Post-learning authority** — the resulting authority state MUST be reproducible from the complete ledger at its evaluation time and the same signed authority policy, including counters, state, multiplier, reason, timestamps, and learning-event ledger head.

For `verigate-authority-proof-v1`, an authority-reset boundary that changes `history_start_at` must not be silently inferred from runtime state. Without a portable reset artifact and independently verifiable reset governance, the proof MUST fail closed rather than treating the reset boundary as trusted input.

## Governance policy pinning

Use an independently distributed policy digest as an additional trust anchor:

```text
python tools/verigate_proof_verifier.py proof.json --public-key issuer.pub --trusted-governance-policy-sha256 <trusted-policy-sha256>
```

For multiple explicitly trusted policy versions, repeat `--trusted-governance-policy-sha256` once per digest. The allowlist is checked against every governance action in the attestor lineage, not just the latest action. A digest is the canonical SHA-256 policy fingerprint carried by the signed governance action. An empty or malformed digest is rejected; a well-formed but untrusted digest invalidates the proof.

## Historical semantics

Authorization expiry is evaluated at the recorded execution time for a historical proof. A verifier MUST NOT compare an already executed authorization to the verifier's current wall clock and invalidate it solely because the authorization has expired since execution.

This preserves the distinction between:

- **live enforcement:** is this authorization executable now?
- **historical proof:** was this authorization valid when the recorded execution happened?

## Required authority assertions

An authority-lifecycle proof contains nine assertions plus deterministic semantic conformance checks for historical authority and learning transition:

- A1 identity possesses capability
- A2 intent proposed by agent
- A3 authority permits intent
- A4 authorization derived from authority
- A5 execution consumed authorization
- A6 outcome observes execution and is supported by the canonical observed-effect artifact
- A7 learning event justified by outcome claim
- A8 post-learning authority state produced by learning event
- A9 post-learning state ledger-bound

These are semantic protocol assertions, not UI labels. Their exact signed representation and digest MUST match the manifest evidence.

## Result contract

A conforming verifier should expose at minimum:

```text
valid
protocol
root_digest
package_sha256
assertion_set_sha256 (authority lifecycle only)
checks
```

`valid=true` MUST mean all applicable protocol checks passed. Partial verification MUST NOT be reported as valid.

## Browser ProofPackage verifier

The browser verifier source in `ui/verify-package-crypto.js` and `ui/verify-package-verify.js` implements the same fail-closed authority-lifecycle verification contract using WebCrypto Ed25519. The locally generated standalone reference page accepts the ProofPackage JSON, issuer public key (base64), and optional trusted governance policy SHA-256 digests. The generated HTML page and its build script still need to be committed so the page can be reproduced from a clean checkout. Verification is performed locally in the browser; the package and supplied trust inputs are not sent to a service. The UI MUST report `VALID` only after every applicable verification stage succeeds.

The issuer public key MUST still be obtained from an independent trusted channel. Matching the supplied key to the manifest is a trust-anchor check; it does not make an untrusted key trustworthy.

For the reference vector, the browser run on 2026-12-02 returned `VALID` with all 17 reported checks passing: package integrity, manifest integrity, issuer trust anchor, issuer signature, graph integrity, authority protocol, governance quorum, governance policy trust-anchor evaluation, historical attestor authority, authorization, execution, historical authority and semantics, outcome attestation signature, outcome, learning, and post-learning authority.

That reference run reported `governance_policy_pinned = NOT PINNED`. This is an explicit trust limitation, not a failed cryptographic check: the embedded governance policy and its quorum signatures were internally validated, but the governor roster was not independently anchored. For an independently trusted governance roster, supply the policy digest through a separate trusted channel. A `PASS` for the policy-trust-anchor evaluation MUST NOT be presented as an externally pinned policy when no trusted digest was supplied.

Reference digests:
- Root digest: `acf48b1bf734d0d71930bd53e6d319dd347ccd335d2b089f0c1b64fe82dd988d`
- Package SHA-256: `093ffac6800185a8c05597de3bb3009173f8161b6179d300eef294834f0145cd`
- Assertion-set SHA-256: `db44c24b4e52d08a071df5f0dfe86232302430a3f6e4581d93f8842841ed1161`

The browser Base64 decoder MUST accept valid padded and unpadded Base64, ignore permitted whitespace, and reject malformed lengths, padding, and characters. Regression tests cover the 32-byte Ed25519 public key and these Base64 cases.

## Reference test vector

The repository's `examples/authority-proof/authority-proof.json` is the reference authority-lifecycle test vector. `examples/authority-proof/issuer.pub` is its issuer trust anchor.

The expected result for the unmodified vector is `VALID`. Mutating any covered package field MUST result in `INVALID`.
