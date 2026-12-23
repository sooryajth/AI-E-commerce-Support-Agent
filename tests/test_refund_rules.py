import unittest
from datetime import datetime, timedelta, timezone

from backend.refund_rules import POLICY_VERSION, evaluate_refund


class RefundRulesTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 1, 15, tzinfo=timezone.utc)
        self.context = {
            "policy_version": POLICY_VERSION,
            "status": "DELIVERED",
            "delivered_at": (self.now - timedelta(days=14)).isoformat(),
            "refundable_qty": 1,
            "category": "apparel",
        }

    def test_return_window_includes_day_fourteen_but_not_after(self):
        self.assertTrue(evaluate_refund(self.context, self.now)["eligible"])
        self.context["delivered_at"] = (
            self.now - timedelta(days=14, seconds=1)
        ).isoformat()
        self.assertFalse(evaluate_refund(self.context, self.now)["eligible"])

    def test_missing_policy_or_excluded_items_fail_closed(self):
        self.context["policy_version"] = "unknown"
        self.assertFalse(evaluate_refund(self.context, self.now)["eligible"])
        self.context["policy_version"] = POLICY_VERSION
        self.context["category"] = "digital_goods"
        self.assertFalse(evaluate_refund(self.context, self.now)["eligible"])


if __name__ == "__main__":
    unittest.main()
