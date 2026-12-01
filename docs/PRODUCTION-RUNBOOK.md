# Verigate Production Runbook

This runbook is for a production deployment of the current supported API. It does not turn experimental integrations into supported integrations.

## Before deployment

- pin the release tag and record the commit;
- set `VERIGATE_ENV=production`;
- configure `VERIGATE_API_KEYS` or the tenant key mode;
- set a strong `VERIGATE_KEY_PASSPHRASE` outside the repository;
- provide persistent, encrypted storage for `/app/data` and `/app/keys`;
- restrict the API behind TLS, an ingress or API gateway, and network policy;
- disable demo endpoints and insecure development mode;
- back up the database and issuer keys, and test restoration;
- document the selected enforcement adapters and their actual guarantees.

## Deployment checks

1. Start the container with production configuration.
2. Confirm `/health` is reachable only as intended.
3. Confirm protected routes return `401` without credentials.
4. Confirm a valid credential is tenant-scoped where tenant mode is enabled.
5. Confirm public-key retrieval and offline verification work.
6. Run a low-risk authorization test in a non-production environment.
7. Confirm BLOCK produces no authorization, broadcast or nonce consumption.
8. Confirm ALLOW, replay rejection, expiry rejection and tamper rejection.
9. Record logs, metrics and the release identifier.

## Incident response

Immediately disable affected API credentials or freeze the affected policy. Preserve signed receipts, authorization payloads, audit records and deployment metadata. Do not delete evidence while investigating. Rotate issuer keys only with an explicit governance decision and a documented verifier migration plan.

## Recovery

Restore the database and key material together from a known-good backup. Verify public-key continuity, replay state and evidence manifests before accepting new production traffic. If key continuity cannot be established, fail closed and require a governed key rotation.

## Current limitation

The repository's default storage path is SQLite. It is suitable for local and pilot deployments, not a claim of hosted high availability. The hosted enterprise deployment requires a separately implemented and tested relational storage backend, migrations, backup automation and multi-instance coordination.
