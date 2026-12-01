# Commercial product workspace

This directory contains product-level specifications, implementation tracking, release checklists and customer-facing operational assets that must remain separate from adapters and hackathon submissions.

- [Commercial implementation roadmap](IMPLEMENTATION-ROADMAP.md) — verified baseline, readiness matrix, implementation phases and acceptance gates.
- [Commercial product foundation](../docs/COMMERCIAL-PRODUCT.md) — product boundary, operating model and readiness rules.
- [Production runbook](../docs/PRODUCTION-RUNBOOK.md) — current deployment checks and operational limitations.

The runtime remains in the existing packages to preserve public interfaces. New commercial code must introduce a tested seam before changing core behavior.