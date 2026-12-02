# Browser Receipt Verification (Day 6)

`ui/verify.html` is a single-file, zero-dependency web page that verifies
a signed Verigate receipt **entirely in the browser** using WebCrypto
Ed25519. No network calls, no server involvement, no Verigate runtime.

## What it proves

Given a signed attestation/receipt `{payload, signature, algorithm}` and
the pinned issuer public key, the page proves:

- the payload was signed by the holder of the issuer private key, and
- it has not been altered since signing.

This is the same contract as `attest/sign.py` and `verigate-verify`
(PyPI): anyone — an auditor, customer, insurer or partner — can check a
receipt offline with only the public key. Trust moves from "believe our
dashboard" to "check the math."

## How to use

1. Open `ui/verify.html` in any modern browser (WebCrypto Ed25519
   requires a secure context: `file://`, `https://` or `localhost`).
2. Paste the receipt JSON and the issuer public key (base64, 32 bytes).
3. Press **Verify signature**.

## Canonicalization contract

The signed bytes are `json.dumps(payload, sort_keys=True,
separators=(",", ":"))` encoded UTF-8. The page reproduces this exactly,
including key sorting, compact separators and RFC-conformant string
escaping. `scripts/test_verify_page.mjs` verifies the page's
`canonical()` against reference vectors from the Python contract:

```bash
node scripts/test_verify_page.mjs
```

## Fails closed

Every malformed input (invalid JSON, wrong shape, unsupported algorithm,
wrong key length, wrong signature length, unsupported types) rejects with
an explicit INVALID message — the page never reports success on
ambiguous input.

## Notes and follow-ups

- The page verifies the **signature** of a decision/execution receipt.
  Semantics such as expiry, nonce consumption and chain verification are
  enforced by the core engine and the execution router — the browser page
  is evidence verification, not an authorization oracle.
- A README section pointing to this page is a follow-up for the operator
  (README is large; the update is noted in the pull request).
- Hosted deployment can serve this page at `/verify` via nginx or the
  static-files mount without code changes.
