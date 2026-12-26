"""Integration tests for the unified ROBOCOP control plane."""
import unittest

from compute_mesh import ComputeMesh, Provider, Task, Workload
from compute_mesh.intelligence import RobocopIntelligence
from compute_mesh.auto_bench import BenchmarkObservation
from compute_mesh.resource_intel import ResourceRequest, ResourceSnapshot
from compute_mesh.self_healing import FailureEvent


def provider(name, priority=10):
    return Provider(
        provider_id=name, display_name=name, enabled=True, provider_status="approved",
        owner_authorized=True, terms_reviewed=True, automation_permitted=True,
        commercial_use_permitted=True, free_capacity_confirmed=True,
        billing_behavior_verified=True, requires_payment_method=False,
        uses_trial_or_promotional_credit=False, may_generate_overage=False,
        supports_workloads=(Workload.CPU_PYTHON.value,), supports_checkpointing=True,
        supports_artifact_export=True, priority=priority,
    )


def snapshot(name, now, finish=10):
    return ResourceSnapshot(
        provider_id=name, observed_at=now, online=True, owner_authorized=True,
        terms_approved=True, automation_approved=True, commercial_use_approved=True,
        billing_verified=True, zero_cost_confirmed=True, may_overage=False,
        capabilities=frozenset({"cpu"}), free_cpu_cores=4, free_ram_gb=8,
        quota_remaining_seconds=1000, startup_seconds=0, queue_seconds=finish,
    )


class RobocopIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.mesh = ComputeMesh()
        self.mesh.register_provider(provider("worker-a", 1))
        self.mesh.register_provider(provider("worker-b", 2))
        self.mesh.submit(Task("task-1", "idem-1", Workload.CPU_PYTHON, ("chunk-1",)))
        self.control = RobocopIntelligence(self.mesh)

    def test_dispatcher_uses_resource_rank_but_scheduler_policy_remains_final_gate(self):
        request = ResourceRequest(frozenset({"cpu"}), 30, minimum_cpu_cores=2)
        plan = self.control.dispatch(
            "task-1", request,
            [snapshot("worker-a", 100, finish=50), snapshot("worker-b", 100, finish=1)],
            now=100,
        )
        self.assertEqual(plan, {"worker-b": ["chunk-1"]})

    def test_dispatcher_does_not_fall_back_when_no_verified_resource_exists(self):
        request = ResourceRequest(frozenset({"gpu"}), 30)
        plan = self.control.dispatch("task-1", request, [snapshot("worker-a", 100)], now=100)
        self.assertEqual(plan, {})
        self.assertIn("no fresh, verified", self.mesh.tasks["task-1"].blocked_reason)

    def test_auto_bench_is_used_as_secondary_ranking_signal(self):
        request = ResourceRequest(frozenset({"cpu"}), 30)
        samples = [
            BenchmarkObservation("worker-a", "cpu_python", 100, 10, 100, "a1"),
            BenchmarkObservation("worker-a", "cpu_python", 110, 10, 100, "a2"),
            BenchmarkObservation("worker-b", "cpu_python", 200, 10, 100, "b1"),
            BenchmarkObservation("worker-b", "cpu_python", 210, 10, 100, "b2"),
        ]
        # Resource score remains primary; benchmark tie-break is deterministic.
        choices = [snapshot("worker-a", 100), snapshot("worker-b", 100)]
        plan = self.control.dispatch("task-1", request, choices, now=100, benchmarks=samples)
        self.assertEqual(plan, {"worker-b": ["chunk-1"]})

    def test_watchdog_failures_feed_repair_proposals_without_applying_them(self):
        self.control.record_watchdog_failures(["x", "y", "z"], now=100)
        proposals = self.control.repair_proposals(now=101)
        self.assertEqual(len(proposals), 1)
        self.assertTrue(proposals[0].requires_owner_approval)
        self.assertFalse(proposals[0].auto_applied)

    def test_hunter_and_quota_are_exposed_through_one_facade(self):
        forecast = self.control.quota_forecast([], now=100)
        self.assertIsNone(forecast.exhaustion_at)


if __name__ == "__main__":
    unittest.main()
