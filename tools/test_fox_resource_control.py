"""Regression checks for FOX MEDIA's written resource-control contract.

These tests guard the repository handoff instructions. They do not measure or
control external Claude/Cowork quotas and must not be presented as doing so.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
POLICY = (ROOT / "FOX_RESOURCE_CONTROL.md").read_text(encoding="utf-8")
CLAUDE = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
CONTEXT = (ROOT / "FOX_MEDIA_CONTEXT_PACK.md").read_text(encoding="utf-8")


class ResourceControlContractTests(unittest.TestCase):
    def test_zero_eur_and_paid_fallback_are_explicitly_blocked(self):
        self.assertIn("Owner budget:** 0 EUR", POLICY)
        self.assertIn("Never automatically fall back to a paid provider", POLICY)
        self.assertIn("Treat unknown billing as blocked", POLICY)

    def test_owner_only_operations_are_explicit(self):
        for phrase in ("Merge, deployment, migration", "Publishing, scheduling",
                       "Creating accounts/services", "Uploading private"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, POLICY)

    def test_bounded_context_and_audit_reuse_are_required(self):
        for phrase in ("only files required for the current task",
                       "Do not repeat an audit whose inputs have not changed",
                       "one focused repair attempt"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, POLICY)

    def test_quality_cannot_be_traded_for_credit_savings(self):
        self.assertIn("Do not lower render resolution", POLICY)
        self.assertIn("target 60 FPS", POLICY)

    def test_external_cowork_quota_is_not_falsely_claimed_as_controlled(self):
        self.assertIn("does not currently establish a live integration", POLICY)
        self.assertIn("Never claim to meter, cap, reserve or automatically stop Claude/Cowork", POLICY)

    def test_claude_entrypoint_requires_the_resource_policy(self):
        self.assertIn("FOX_RESOURCE_CONTROL.md", CLAUDE)
        self.assertIn("Do not reread the whole repository", CLAUDE)
        self.assertIn("one focused repair attempt", CLAUDE)

    def test_canonical_context_pack_carries_owner_autonomy_and_cost_boundary(self):
        self.assertIn("FOX RESOURCE CONTROL", CONTEXT)
        self.assertIn("Budget ceiling remains **0 EUR**", CONTEXT)
        self.assertIn("Claude/Cowork quota meter", CONTEXT)

    def test_no_permission_to_reduce_media_quality_is_implied(self):
        self.assertIn("preserve established output quality", POLICY)
        self.assertIn("No script, storyboard, code test", POLICY)


if __name__ == "__main__":
    unittest.main()
