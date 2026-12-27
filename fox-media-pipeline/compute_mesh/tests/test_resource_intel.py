"""Resource ranking and quota forecast tests."""
import unittest

from compute_mesh.resource_intel import (
    ResourceRequest,
    ResourceSnapshot,
    forecast_quota_exhaustion,
    rank_resources,
)


def resource(provider_id, **overrides):
    values = dict(
        provider_id=provider_id,
        observed_at=1000.0,
        online=True,
        owner_authorized=True,
        terms_approved=True,
        automation_approved=True,
        commercial_use_approved=True,
        billing_verified=True,
        zero_cost_confirmed=True,
        may_overage=False,
        capabilities=frozenset({"cpu", "ffmpeg"}),
        free_cpu_cores=4,
        free_ram_gb=8,
        free_gpu_memory_gb=0,
        quota_remaining_seconds=3600,
        startup_seconds=5,
        queue_seconds=2,
    )
    values.update(overrides)
    return ResourceSnapshot(**values)


class ResourceIntelTests(unittest.TestCase):
    def setUp(self):
        self.request = ResourceRequest(
            required_capabilities=frozenset({"cpu", "ffmpeg"}),
            estimated_runtime_seconds=300,
            minimum_cpu_cores=2,
            minimum_ram_gb=4,
            quota_safety_seconds=60,
        )

    def test_ranks_fastest_eligible_resource_first(self):
        choices = rank_resources(
            [resource("slow", startup_seconds=30), resource("fast", startup_seconds=2)],
            self.request,
            now=1001,
        )
        self.assertEqual([x.provider_id for x in choices], ["fast", "slow"])

    def test_fails_closed_for_unverified_or_billable_resources(self):
        candidates = [
            resource("unapproved", owner_authorized=False),
            resource("overage", may_overage=True),
            resource("billing-unknown", billing_verified=False),
            resource("trial", zero_cost_confirmed=False),
        ]
        self.assertEqual(rank_resources(candidates, self.request, now=1001), [])

    def test_rejects_stale_incompatible_underpowered_and_low_quota(self):
        candidates = [
            resource("stale", observed_at=900),
            resource("wrong-capability", capabilities=frozenset({"cpu"})),
            resource("weak-cpu", free_cpu_cores=1),
            resource("weak-ram", free_ram_gb=2),
            resource("low-quota", quota_remaining_seconds=320),
        ]
        self.assertEqual(rank_resources(candidates, self.request, now=1001), [])

    def test_quota_forecast(self):
        self.assertEqual(forecast_quota_exhaustion(100, 1000, 50), 173800)
        self.assertIsNone(forecast_quota_exhaustion(100, 1000, 0))

    def test_rejects_invalid_runtime_and_negative_quota(self):
        with self.assertRaises(ValueError):
            rank_resources([], ResourceRequest(frozenset(), 0), now=1000)
        with self.assertRaises(ValueError):
            forecast_quota_exhaustion(-1, 1000, 1)


if __name__ == "__main__":
    unittest.main()
