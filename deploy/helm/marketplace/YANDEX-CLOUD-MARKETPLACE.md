# Yandex Cloud Marketplace preparation checklist

This is a preparation runbook, not evidence that a Marketplace listing exists
or has been approved.

## Current package

- Product type: application for Yandex Managed Service for Kubernetes.
- Chart: `deploy/helm/verigate`.
- Image: the existing root `Dockerfile`, built with the repository root as
  context.
- Product specification example:
  `deploy/helm/marketplace/yandex-cloud-kubernetes-spec.example.yaml`.
- Runtime state: one replica, persistent SQLite data and issuer-key volumes.
- Credentials: pre-created Kubernetes Secret; no credentials in chart values.

## Publisher actions still required

1. Obtain/confirm Yandex Cloud Marketplace publisher access and a publisher
   Container Registry.
2. Build the image from the exact reviewed source commit and push a versioned
   image path under that registry.
3. Package and push this Helm chart to the same publisher registry. Use a new
   chart version for every chart change.
4. Replace the registry ID and version placeholders in the product
   specification. Ensure every image is declared through `values.yaml` and
   the `helm_charts[].images` mapping.
5. Create the product in the Marketplace partner dashboard and submit it for
   approval. Product/version approval and technical/content moderation are
   Yandex Cloud decisions.
6. Confirm the installation workflow can provision the required Secret before
   the chart is installed, or document the supported operator pre-install
   procedure with the Marketplace manager.
7. Decide on a service plan only after costs, support obligations, license
   terms and the 20% Marketplace fee have been reviewed.

## Product limitations to disclose

- This package is a single-instance deployment, not a production hosted
  multi-tenant SaaS offering.
- SQLite is single-process storage. Do not scale replicas horizontally.
- Issuer keys are encrypted at rest using the configured passphrase, but the
  current deployment does not provide KMS/HSM-backed signing, automated key
  rotation or an independent security audit.
- The chart does not configure public ingress or TLS. Operators must provide
  a suitable private network or hardened gateway.
- The included external-agent MCP-shaped example is a local simulation, not
  a standalone MCP server or proof of a real external MCP tool invocation.

## Upstream requirements

Follow the current Yandex Cloud documentation for
[Managed Kubernetes Marketplace products](https://yandex.cloud/ru/docs/marketplace/concepts/kubernetes-product)
and [creating a Marketplace product](https://yandex.cloud/ru/docs/marketplace/operations/create-product).
