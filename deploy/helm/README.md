# Verigate Kubernetes deployment

This chart packages the existing Verigate API container. It does not change
the authorization protocol or turn the project into a hosted multi-tenant SaaS.

## Security and state model

- The chart defaults to production mode, API-key authentication, signed
  ActionIntents and encrypted issuer keys.
- Credentials are read from a pre-created Kubernetes Secret. They are never
  embedded in chart values or the Marketplace product specification.
- SQLite data and issuer/governance key files use separate persistent volumes.
- Keep `replicaCount: 1`. The current SQLite storage and local-file issuer-key
  provider are single-process/single-writer; this chart does not support HA or
  horizontal scaling.
- The Service is ClusterIP only. Put an authenticated ingress, gateway or
  private network boundary in front of it. TLS termination and public ingress
  are intentionally left to the operator.
- Do not disable persistence in a real deployment: losing the keys volume can
  invalidate previously issued proofs; losing the data volume loses local
  authorization/audit state.

## Build and publish the container

Build from the repository root so the Dockerfile can copy the complete source:

```bash
docker build --pull -t cr.yandex/<registry-id>/rudimentall1/verigate/verigate:0.1.0 .
docker push cr.yandex/<registry-id>/rudimentall1/verigate/verigate:0.1.0
```

Use a versioned tag. Yandex Cloud Marketplace does not accept `latest` for
product images. The registry ID and image path must match the publisher
registry created for the Marketplace partner account.

## Create credentials outside Helm

Create a namespace and a protected local file containing the API key list and
the issuer-key encryption passphrase. Restrict local file permissions and do
not commit either file:

```bash
kubectl create namespace verigate
chmod 600 ./api-keys.txt ./key-passphrase.txt
kubectl -n verigate create secret generic verigate-secrets \
  --from-file=api-keys=./api-keys.txt \
  --from-file=key-passphrase=./key-passphrase.txt
```

The API key file contains the comma-separated `VERIGATE_API_KEYS` value.
Use a strong, independently generated passphrase in the second file. Manage
Secret access with Kubernetes RBAC and encryption at rest for the cluster's
Secret store.

## Install

```bash
helm upgrade --install verigate ./deploy/helm/verigate \
  --namespace verigate \
  --set image.registry=cr.yandex \
  --set image.name=<registry-id>/rudimentall1/verigate/verigate \
  --set image.tag=0.1.0
```

Verify the rollout and health endpoint:

```bash
kubectl -n verigate rollout status deployment/verigate
kubectl -n verigate port-forward service/verigate 8000:8000
curl http://127.0.0.1:8000/health
```

Protected API routes require `Authorization: Bearer <api-key>`. The health
route is intentionally public for Kubernetes probes. Review
[security configuration](../docs/security-configuration.md) before exposing
the service to other workloads.

## Package the chart for Yandex Cloud

From the repository root:

```bash
helm package deploy/helm/verigate
helm push verigate-0.1.0.tgz oci://cr.yandex/<registry-id>/rudimentall1/verigate
```

The resulting chart path is
`cr.yandex/<registry-id>/rudimentall1/verigate/verigate`, matching the
Marketplace product specification example. Upload the image and chart to the
publisher registry and replace all placeholders before submitting the product.

## Yandex Cloud Marketplace

See [the product specification example](marketplace/yandex-cloud-kubernetes-spec.example.yaml)
and the [Marketplace submission checklist](marketplace/YANDEX-CLOUD-MARKETPLACE.md).
The publisher must upload the chart and image to its Yandex Container Registry,
create the product in the partner dashboard, attach a service plan if needed,
and submit the version for technical/content moderation.

## MCP integration boundary

The repository includes an external-agent quickstart and example using the
`mcp.tool.call` action type. That example simulates the protected tool side
effect locally; it is not a standalone MCP server and does not call a real
third-party MCP tool. Do not market it as a production MCP server. A dedicated
MCP host adapter and end-to-end test against a real MCP client remain a
separate integration task.
