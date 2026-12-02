# Issuer key management: Vault Transit

Status: adapter and live Vault Transit API contract are tested against an ephemeral Vault dev server in CI. A customer/production Vault deployment and HSM-backed custody are not yet validated.

## Why this exists

The local Ed25519 file provider remains the default for development and self-hosted use. A hosted deployment can instead delegate issuer signing to Vault Transit. Verigate receives the public key and signature; private key material is not loaded into the Verigate process.

The adapter uses the existing Ed25519 signature format. It sends the canonical message bytes to Transit as base64 input and verifies the returned signature locally against the public key for the same pinned key version. Vault Transit returns Ed25519 public keys as base64-encoded raw 32-byte values; the adapter decodes that format (and retains PEM parsing for compatible Vault responses). Payloads are not pre-hashed or converted to Ed25519ph.

This choice avoids an important compatibility trap in some remote KMS APIs: signing a pre-hash can produce a different signature scheme from the standard Ed25519 signatures used by Verigate's existing receipts and offline verifiers.

## Create the key in Vault

Enable Transit and create an Ed25519 key out of band:

```sh
vault secrets enable transit
vault write -f transit/keys/verigate-issuer type=ed25519
```

For tenant isolation, create one key per tenant, for example:

```sh
vault write -f transit/keys/verigate-acme type=ed25519
vault write -f transit/keys/verigate-globex type=ed25519
```

Do not enable key export or plaintext backup. Verigate reads the public key from the key-version metadata endpoint and uses only the sign endpoint.

## Least-privilege Vault policy

For a single issuer key:

```hcl
path "transit/keys/verigate-issuer" {
  capabilities = ["read"]
}

path "transit/sign/verigate-issuer" {
  capabilities = ["update"]
}
```

For tenant keys, scope the paths to the exact key prefix used by the deployment:

```hcl
path "transit/keys/verigate-*" {
  capabilities = ["read"]
}

path "transit/sign/verigate-*" {
  capabilities = ["update"]
}
```

Do not grant the Verigate runtime token key creation, deletion, rotation, private-key export, or policy-management permissions. Provision and rotate keys through a separate operator identity.

## Configure single-tenant mode

Inject the Vault token through the deployment's secret manager; do not commit it to Git or put it in a public Compose file.

```dotenv
VERIGATE_VAULT_ADDR=https://vault.internal
VERIGATE_VAULT_TOKEN=<runtime-secret>
VERIGATE_VAULT_TRANSIT_MOUNT=transit
VERIGATE_VAULT_ISSUER_KEY=verigate-issuer
VERIGATE_VAULT_TIMEOUT_SECONDS=5
```

Optional `VERIGATE_VAULT_KEY_VERSION` pins a specific positive key version. If omitted, the provider reads the latest version on first use and caches that version for the process lifetime.

## Configure tenant mode

Provide a separate Vault Transit key and API credential for every tenant:

```dotenv
VERIGATE_VAULT_ADDR=https://vault.internal
VERIGATE_VAULT_TOKEN=<runtime-secret>
VERIGATE_TENANT_VAULT_KEYS={"acme":"verigate-acme","globex":"verigate-globex"}
VERIGATE_TENANT_API_KEYS={"acme":"<acme-api-key>","globex":"<globex-api-key>"}
```

The tenant map activates tenant-key mode. The authenticated tenant selects both its issuer key and its isolated SQLite database. An unknown tenant has no default-key fallback. Do not configure a shared global issuer key as a substitute for tenant-specific keys.

## Failure and rotation semantics

- Vault is unavailable, the key is missing, the key type is not Ed25519, the public key is malformed, or the signature response is invalid: signing fails closed.
- Once Vault variables are configured, Verigate does not fall back to a local issuer key if Vault fails.
- The provider pins the selected Transit key version in memory. A Vault rotation does not silently change the key used by a running process.
- Before rotation, stop issuing new authorizations and allow existing short-lived authorizations to be consumed or expire. Rotate through the operator identity, update the configured version or restart the service to pick up the latest version, then verify a newly signed receipt.
- Archive each version's public key and its trust metadata outside the Verigate runtime. Historical proofs must continue to be checked against the issuer public key that signed them. Do not delete or trim old Transit key versions while evidence still depends on them.

## Scope and limitations

This adapter is a Vault Transit KMS integration. It does not by itself prove that signing operations execute inside a physical HSM. HSM-backed custody depends on the Vault deployment's own supported HSM/managed-key configuration and must be independently validated by the operator.

The adapter has both deterministic mock tests and a CI integration test against an ephemeral Vault dev server. The CI test creates an Ed25519 Transit key, signs and verifies a payload larger than 4 KiB, rotates the key, proves that a cached signer remains pinned to the old version, and verifies a new signer uses the new version. No customer/production Vault instance, production token, or physical HSM is configured in this repository. A deployment-specific rotation/recovery drill remains a release gate.

Official API references:
- [Vault Transit API](https://developer.hashicorp.com/vault/api-docs/secret/transit)
- [Vault Transit overview](https://developer.hashicorp.com/vault/docs/secrets/transit)
