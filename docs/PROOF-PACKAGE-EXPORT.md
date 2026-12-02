# ProofPackage API export

Verigate already builds and verifies the versioned ProofPackage envelope in `core/proof_package.py`. The hosted API exposes it as a single deterministic download.

## Endpoint

```http
GET /v1/evidence/proof-package/{authorization_id}
Authorization: Bearer <tenant-api-key>
```

Successful response:

- HTTP 200
- `Content-Type: application/vnd.verigate.proof-package+json`
- `Content-Disposition: attachment; filename="verigate-proof-{authorization_id}.json"`
- canonical UTF-8 JSON bytes, suitable for archiving and forwarding
- `Cache-Control: private, no-store`

The route is authenticated. It does not appear on the public-route allowlist. Missing authorization evidence returns 404. If the stored evidence cannot form a valid ProofPackage envelope, the export fails with 422 rather than returning a partial or malformed package.

## Download

```sh
curl --fail --silent --show-error \
  -H "Authorization: Bearer $VERIGATE_API_KEY" \
  "$VERIGATE_BASE_URL/v1/evidence/proof-package/$AUTHORIZATION_ID" \
  -o "verigate-proof-$AUTHORIZATION_ID.json"
```

The API response is deterministic for the same signed manifest. The `package_sha256` binds the package envelope; the embedded manifest remains signed by the issuer.

## Verify independently

Install the standalone verifier:

```sh
pip install verigate-verify
verigate-verify "verigate-proof-$AUTHORIZATION_ID.json" --public-key issuer.pub
```

Or use the repository module:

```sh
python tools/verigate_proof_verifier.py \
  "verigate-proof-$AUTHORIZATION_ID.json" \
  --public-key issuer.pub
```

The issuer public key must be obtained and pinned through a channel the verifier trusts. The embedded key alone is not a trust anchor. For authority-lifecycle proofs, the verifier also checks the signed authority assertions, required artifact inventory, historical authority binding and outcome-attestation chain.

## Scope

This endpoint exports evidence for an authorization already recorded by Verigate. It does not create an authorization, execute a payment, move funds, or independently establish that an unsupported execution adapter was enforced. The package is a portable evidence transport around the existing signed manifest, not a second proof format.
