"""Unit tests for FOX COMPUTE MESH fail-closed scheduling."""
import unittest
import tempfile
from pathlib import Path

from compute_mesh import ComputeMesh, Provider, StateStore, Task, TaskState, Workload


def provider(name, priority=10, **overrides):
    values = dict(
        provider_id=name, display_name=name, enabled=True, provider_status="approved",
        owner_authorized=True, terms_reviewed=True,
        automation_permitted=True, commercial_use_permitted=True,
        free_capacity_confirmed=True, billing_behavior_verified=True,
        requires_payment_method=False, uses_trial_or_promotional_credit=False,
        may_generate_overage=False, supports_workloads=(Workload.CPU_PYTHON.value,),
        supports_checkpointing=True, supports_artifact_export=True, priority=priority,
    )
    values.update(overrides)
    return Provider(**values)


def task():
    return Task("task-1", "idem-1", Workload.CPU_PYTHON, ("chunk-a", "chunk-b"))


class ComputeMeshTests(unittest.TestCase):
    def test_selects_highest_priority_eligible_provider(self):
        mesh = ComputeMesh()
        mesh.register_provider(provider("slow", 20))
        mesh.register_provider(provider("fast", 1))
        mesh.submit(task())
        self.assertEqual(mesh.dispatch_plan("task-1"), {"fast": ["chunk-a", "chunk-b"]})

    def test_blocks_unapproved_provider_status(self):
        mesh = ComputeMesh()
        mesh.register_provider(provider("candidate", provider_status="candidate"))
        mesh.submit(task())
        self.assertEqual(mesh.dispatch_plan("task-1"), {})

    def test_blocks_third_party_processing_without_owner_approval(self):
        mesh = ComputeMesh()
        mesh.register_provider(provider("shared-farm", third_party_worker_processing=True))
        mesh.submit(task())
        self.assertEqual(mesh.dispatch_plan("task-1"), {})

    def test_blocks_barter_compute_without_available_contribution(self):
        mesh = ComputeMesh()
        mesh.register_provider(provider("barter", requires_non_monetary_contribution=True))
        mesh.submit(task())
        self.assertEqual(mesh.dispatch_plan("task-1"), {})

    def test_blocks_when_cost_state_is_unknown(self):
        mesh = ComputeMesh()
        mesh.register_provider(provider("unknown", billing_behavior_verified=False))
        mesh.submit(task())
        self.assertEqual(mesh.dispatch_plan("task-1"), {})
        self.assertEqual(mesh.tasks["task-1"].state, TaskState.BLOCKED_COST)

    def test_blocks_paid_overage_payment_and_trial_routes(self):
        for field, value in (
            ("requires_payment_method", True),
            ("uses_trial_or_promotional_credit", True),
            ("may_generate_overage", True),
        ):
            mesh = ComputeMesh()
            mesh.register_provider(provider("unsafe", **{field: value}))
            mesh.submit(task())
            self.assertEqual(mesh.dispatch_plan("task-1"), {}, field)

    def test_failover_uses_next_provider_and_only_pending_chunks(self):
        mesh = ComputeMesh()
        mesh.register_provider(provider("first", 1))
        mesh.register_provider(provider("second", 2))
        mesh.submit(task())
        self.assertEqual(mesh.dispatch_plan("task-1"), {"first": ["chunk-a", "chunk-b"]})
        mesh.mark_chunk_complete("task-1", "chunk-a", "a" * 64)
        mesh.provider_failed("task-1", "first", "worker disappeared")
        self.assertEqual(mesh.dispatch_plan("task-1"), {"second": ["chunk-b"]})

    def test_completed_chunk_digest_is_immutable(self):
        mesh = ComputeMesh()
        mesh.submit(task())
        mesh.mark_chunk_complete("task-1", "chunk-a", "a" * 64)
        with self.assertRaises(ValueError):
            mesh.mark_chunk_complete("task-1", "chunk-a", "b" * 64)

    def test_rejects_unknown_chunk_and_invalid_digest(self):
        mesh = ComputeMesh()
        mesh.submit(task())
        with self.assertRaises(ValueError):
            mesh.mark_chunk_complete("task-1", "missing", "a" * 64)
        with self.assertRaises(ValueError):
            mesh.mark_chunk_complete("task-1", "chunk-a", "not-a-hash")

    def test_retry_budget_exhaustion_is_terminal(self):
        mesh = ComputeMesh()
        mesh.register_provider(provider("first", 1))
        mesh.submit(task())
        mesh.tasks["task-1"].max_attempts_per_chunk = 1
        mesh.dispatch_plan("task-1")
        mesh.provider_failed("task-1", "first", "failed")
        self.assertEqual(mesh.tasks["task-1"].state, TaskState.FAILED_FINAL)
        self.assertEqual(mesh.dispatch_plan("task-1"), {})
        self.assertEqual(mesh.tasks["task-1"].state, TaskState.FAILED_FINAL)

    def test_idempotent_submit_does_not_duplicate_task(self):
        mesh = ComputeMesh()
        mesh.submit(task())
        mesh.submit(task())
        self.assertEqual(len(mesh.tasks), 1)
        with self.assertRaises(ValueError):
            mesh.submit(Task("task-1", "different", Workload.CPU_PYTHON, ("chunk-a",)))

    def test_all_chunks_must_be_checkpointed_before_success(self):
        mesh = ComputeMesh()
        mesh.submit(task())
        self.assertFalse(mesh.finalize("task-1"))
        mesh.mark_chunk_complete("task-1", "chunk-a", "a" * 64)
        mesh.mark_chunk_complete("task-1", "chunk-b", "b" * 64)
        self.assertTrue(mesh.finalize("task-1"))
        self.assertEqual(mesh.tasks["task-1"].state, TaskState.SUCCEEDED)

    def test_required_capabilities_and_data_scope_are_enforced(self):
        mesh = ComputeMesh()
        mesh.register_provider(provider("narrow", capabilities=("cpu",), allowed_data_classifications=("public",)))
        restricted = Task("restricted", "idem-restricted", Workload.CPU_PYTHON,
                          ("chunk-a",), required_capabilities=("gpu",),
                          data_classification="private")
        mesh.submit(restricted)
        self.assertEqual(mesh.dispatch_plan("restricted"), {})
        self.assertEqual(mesh.tasks["restricted"].state, TaskState.BLOCKED_COST)

    def test_scheduler_restores_persisted_task_after_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.sqlite3")
            first = ComputeMesh(state_store=store)
            first.submit(task())
            first.register_provider(provider("worker"))
            first.dispatch_plan("task-1")
            first.mark_chunk_complete("task-1", "chunk-a", "a" * 64, first.tasks["task-1"].active_lease_id)

            restarted = ComputeMesh(state_store=StateStore(Path(tmp) / "state.sqlite3"))
            restarted.submit(task())
            self.assertEqual(restarted.tasks["task-1"].completed_chunks, {"chunk-a": "a" * 64})
            self.assertEqual(restarted.tasks["task-1"].state, TaskState.CHECKPOINTED)

    def test_stateful_dispatch_acquires_exclusive_lease_and_blocks_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.sqlite3")
            mesh = ComputeMesh(state_store=store)
            mesh.register_provider(provider("worker"))
            mesh.submit(task())
            self.assertEqual(mesh.dispatch_plan("task-1"), {"worker": ["chunk-a", "chunk-b"]})
            self.assertIsNotNone(mesh.tasks["task-1"].active_lease_id)
            self.assertEqual(mesh.dispatch_plan("task-1"), {})

    def test_stateful_worker_must_present_current_lease_token(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.sqlite3")
            mesh = ComputeMesh(state_store=store)
            mesh.register_provider(provider("worker"))
            mesh.submit(task())
            mesh.dispatch_plan("task-1")
            with self.assertRaises(ValueError):
                mesh.mark_chunk_complete("task-1", "chunk-a", "a" * 64, "stale-token")
            lease = mesh.tasks["task-1"].active_lease_id
            mesh.mark_chunk_complete("task-1", "chunk-a", "a" * 64, lease)
            self.assertIn("chunk-a", mesh.tasks["task-1"].completed_chunks)

    def test_expired_worker_lease_fails_over_to_next_provider(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.sqlite3")
            mesh = ComputeMesh(state_store=store, lease_ttl_seconds=900)
            mesh.register_provider(provider("worker-a", 1))
            mesh.register_provider(provider("worker-b", 2))
            mesh.submit(task())
            mesh.dispatch_plan("task-1")
            store.expire_leases(now=__import__("time").time() + 10_000)
            self.assertEqual(mesh.dispatch_plan("task-1"), {"worker-b": ["chunk-a", "chunk-b"]})
            self.assertIn("worker-a", mesh.tasks["task-1"].failed_providers)

    def test_disabled_provider_is_never_selected(self):
        mesh = ComputeMesh()
        mesh.register_provider(provider("disabled", enabled=False))
        mesh.submit(task())
        self.assertEqual(mesh.dispatch_plan("task-1"), {})


if __name__ == "__main__":
    unittest.main()
