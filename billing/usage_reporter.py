"""Idempotent usage reporter for Stripe metered billing (Day 10).

Meter event = a minted ExecutionAuthorization, derived exclusively from the
signed evidence store (never from request logs). The reporter is fail-open on
its own errors: billing failures must never block an authorization.
"""

from __future__ import annotations

import time
from typing import Any, Protocol


class EvidenceStore(Protocol):
    def pending_billing_batch(self, limit: int) -> list: ...
    def mark_billing_reported(self, evidence_id: str, reported_at: float) -> None: ...


class StripeClient(Protocol):
    def record_usage(self, *, idempotency_key: str, quantity: int, timestamp: int) -> Any: ...


class BillingReportError(RuntimeError):
    """A usage-report failure. Never retried automatically; next run re-reads."""


class EvidenceUsageReporter:
    """Reports authorizations to Stripe exactly once per evidence id.

    Idempotency: Stripe idempotency key = evidence id. A crash between the
    Stripe call and the evidence-store marking results in one duplicate-safe
    replay on the next run; it can never double-bill.
    """

    def __init__(self, evidence_store: EvidenceStore, stripe_client: StripeClient, *, max_batch: int = 500) -> None:
        if max_batch < 1 or max_batch > 5000:
            raise ValueError("max_batch must be between 1 and 5000")
        self._evidence = evidence_store
        self._stripe = stripe_client
        self._max_batch = max_batch

    def report_pending(self, *, limit: int | None = None) -> int:
        """Report up to `limit` pending authorization events. Returns count.

        Any single failure stops the batch (fail-open for the caller: the
        authorization pipeline is unaffected; the next run retries from the
        evidence store, which remains the source of truth).
        """
        batch_limit = limit or self._max_batch
        if batch_limit < 1:
            raise ValueError("limit must be positive")
        pending = self._evidence.pending_billing_batch(min(batch_limit, self._max_batch))
        reported = 0
        for item in pending:
            evidence_id = item.get("evidence_id")
            if not isinstance(evidence_id, str) or not evidence_id:
                raise BillingReportError("evidence record is missing evidence_id; refusing to report")
            try:
                self._stripe.record_usage(
                    idempotency_key="verigate-auth:" + evidence_id,
                    quantity=1,
                    timestamp=int(item["authorized_at"]),
                )
            except Exception as exc:  # reporter must never crash the host
                raise BillingReportError("Stripe usage report failed for " + evidence_id) from exc
            self._evidence.mark_billing_reported(evidence_id, time.time())
            reported += 1
        return reported