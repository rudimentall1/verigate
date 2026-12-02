# Metered billing metric (Day 10) — design

## The meter
Hosted Verigate charges **per authorization minted** (ALLOW decisions that mint
a one-time ExecutionAuthorization), not per API call. Rationale:

- `/v1/check` is free and unlimited in the Team tier: checking a policy must
  never be priced, or agents will skip checks.
- The scarce, valuable event is an *authorized side effect*. That is what a
  customer pays for, and it is exactly what Verigate counts already (nonce
  consumption is the enforcement-grade meter).
- BLOCK decisions cost nothing: the value delivered is "nothing happened",
  priced at zero — consistent with fail-closed philosophy.

## Metric source (enforcement-grade, not analytics-grade)
Meter event = successful nonce consumption in the ExecutionRouter (the same
event that produces the signed evidence record). The billing counter must be
derived from the evidence store, never from request logs: evidence is signed
and replay-proof; logs are not.

## Stripe mapping
- Team ($99/mo): flat subscription, metered authorizations billed at $0.004
  each above the 25,000/mo included allowance.
- Scale: metered item `verigate.authorizations` on the subscription, volume
  tiers via Stripe Prices (tier 1: <100k, tier 2: 100k-1M, tier 3: >1M).
- Event flow: evidence store append -> usage reporter (idempotent by evidence
  id) -> Stripe metered usage record. Idempotency key = evidence id, so a
  reporter crash or replay can never double-bill.

## Guards
- Usage reporting failures never block authorization (billing is not a
  security control; fail-open on reporting only, with alerting).
- No usage is reported without a corresponding signed evidence record.

## Open items (post-MVP)
- Console usage view per tenant.
- Enterprise: evidence export + contract pricing, no Stripe meter.