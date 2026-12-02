import unittest

from billing.usage_reporter import BillingReportError, EvidenceUsageReporter


class _Store:
    def __init__(self, items):
        self.items = list(items)
        self.reported = []

    def pending_billing_batch(self, limit):
        return self.items[:limit]

    def mark_billing_reported(self, evidence_id, reported_at):
        self.reported.append(evidence_id)


class _Stripe:
    def __init__(self, fail_on=None):
        self.calls = []
        self.fail_on = fail_on or set()

    def record_usage(self, *, idempotency_key, quantity, timestamp):
        self.calls.append(idempotency_key)
        if idempotency_key in selffail_on_marker:
            raise ConnectionError("stripe down")
        return {"ok": True}


class UsageReporterTest(unittest.TestCase):
    def test_reports_each_evidence_once_with_idempotent_keys(self):
        store = _Store([
            {"evidence_id": "e1", "authorized_at": 100},
            {"evidence_id": "e2", "authorized_at": 101},
        ])
        stripe = _Stripe()
        reported = EvidenceUsageReporter(store, stripe).report_pending()
        self.assertEqual(reported, 2)
        self.assertEqual(stripe.calls, ["verigate-auth:e1", "verigate-auth:e2"])
        self.assertEqual(store.reported, ["e1", "e2"])

    def test_missing_evidence_id_refuses_to_report(self):
        store = _Store([{"authorized_at": 100}])
        stripe = _Stripe()
        with self.assertRaises(BillingReportError):
            EvidenceUsageReporter(store, stripe).report_pending()
        self.assertEqual(stripe.calls, [])

    def test_stripe_failure_stops_batch_and_marks_nothing(self):
        store = _Store([
            {"evidence_id": "e1", "authorized_at": 100},
            {"evidence_id": "e2", "authorized_at": 101},
        ])
        stripe = _Stripe(fail_on={"verigate-auth:e1"})
        with self.assertRaises(BillingReportError):
            EvidenceUsageReporter(store, stripe).report_pending()
        self.assertEqual(store.reported, [])

    def test_bad_batch_size_rejected(self):
        store, stripe = _Store([]), _Stripe()
        with self.assertRaises(ValueError):
            EvidenceUsageReporter(store, stripe, max_batch=0)


if __name__ == "__main__":
    unittest.main()
