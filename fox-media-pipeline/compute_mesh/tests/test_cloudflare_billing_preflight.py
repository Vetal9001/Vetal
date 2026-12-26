import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).resolve().parents[3] / ".github" / "scripts" / "fox_cloudflare_billing_preflight.py"
SPEC = importlib.util.spec_from_file_location("fox_cloudflare_billing_preflight", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)

PreflightBlocked = MODULE.PreflightBlocked
evaluate_subscriptions = MODULE.evaluate_subscriptions


class BillingGateTests(unittest.TestCase):
    def test_empty_subscription_list_is_read_only_safe(self):
        self.assertEqual(
            evaluate_subscriptions([]),
            {"subscription_count": 0, "positive_price_subscriptions": 0},
        )

    def test_zero_price_provisioned_subscription_passes(self):
        self.assertEqual(
            evaluate_subscriptions([{"price": 0, "state": "Provisioned"}])["subscription_count"],
            1,
        )

    def test_positive_price_subscription_blocks(self):
        with self.assertRaisesRegex(PreflightBlocked, "paid_account_subscription_detected"):
            evaluate_subscriptions([{"price": 5, "state": "Paid"}])

    def test_unknown_price_blocks(self):
        with self.assertRaisesRegex(PreflightBlocked, "billing_state_not_provably_free"):
            evaluate_subscriptions([{"state": "Provisioned"}])

    def test_zero_price_paid_state_blocks(self):
        with self.assertRaisesRegex(PreflightBlocked, "billing_state_not_provably_free"):
            evaluate_subscriptions([{"price": 0, "state": "Paid"}])

    def test_invalid_subscription_blocks(self):
        with self.assertRaisesRegex(PreflightBlocked, "subscription_schema_invalid"):
            evaluate_subscriptions(["not-an-object"])


if __name__ == "__main__":
    unittest.main()
