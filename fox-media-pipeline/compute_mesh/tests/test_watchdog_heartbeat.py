"""Heartbeat renewal and watchdog-driven failover regression tests."""
import tempfile
import time
import unittest
from pathlib import Path

from compute_mesh import ComputeMesh, Provider, StateStore, Task, Workload


def approved_provider(name, priority):
    return Provider(
        provider_id=name,
        display_name=name,
        enabled=True,
        owner_authorized=True,
        terms_reviewed=True,
        automation_permitted=True,
        commercial_use_permitted=True,
        free_capacity_confirmed=True,
        billing_behavior_verified=True,
        provider_status="approved",
        requires_payment_method=False,
        uses_trial_or_promotional_credit=False,
        may_generate_overage=False,
        supports_workloads=(Workload.CPU_PYTHON.value,),
        supports_checkpointing=True,
        supports_artifact_export=True,
        priority=priority,
    )


def make_task(task_id="watchdog-task"):
    return Task(task_id, f"idem-{task_id}", Workload.CPU_PYTHON, ("chunk-1", "chunk-2"))


class LeaseHeartbeatTests(unittest.TestCase):
    def test_live_lease_renews_only_for_matching_worker_and_token(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.sqlite3")
            store.save_task(make_task())
            lease = store.acquire_lease("watchdog-task", "worker-a", 30)
            before = store.get_lease("watchdog-task")["expires_at"]

            self.assertFalse(store.renew_lease("watchdog-task", lease, "worker-b", 60))
            self.assertFalse(store.renew_lease("watchdog-task", "wrong-token", "worker-a", 60))
            self.assertTrue(store.renew_lease("watchdog-task", lease, "worker-a", 60))
            after = store.get_lease("watchdog-task")["expires_at"]
            self.assertGreater(after, before)

    def test_expired_lease_cannot_be_resurrected(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.sqlite3")
            store.save_task(make_task())
            lease = store.acquire_lease("watchdog-task", "worker-a", 10, now=100)
            self.assertFalse(store.renew_lease("watchdog-task", lease, "worker-a", 30, now=111))
            self.assertIsNone(store.get_lease("watchdog-task", now=111))

    def test_scheduler_heartbeat_rejects_mismatch_and_renews_valid_worker(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.sqlite3")
            mesh = ComputeMesh(state_store=store, lease_ttl_seconds=30)
            mesh.register_provider(approved_provider("worker-a", 1))
            mesh.submit(make_task())
            self.assertEqual(mesh.dispatch_plan("watchdog-task")["worker-a"], ["chunk-1", "chunk-2"])
            lease = mesh.tasks["watchdog-task"].active_lease_id

            self.assertFalse(mesh.heartbeat("watchdog-task", "worker-b", lease))
            self.assertFalse(mesh.heartbeat("watchdog-task", "worker-a", "stale-token"))
            self.assertTrue(mesh.heartbeat("watchdog-task", "worker-a", lease))
            events = [event["event"] for event in mesh.audit_log]
            self.assertIn("heartbeat_accepted", events)
            self.assertIn("heartbeat_rejected", events)

    def test_watchdog_reconciles_expired_lease_and_dispatches_only_pending_chunks(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.sqlite3")
            mesh = ComputeMesh(state_store=store, lease_ttl_seconds=20)
            mesh.register_provider(approved_provider("worker-a", 1))
            mesh.register_provider(approved_provider("worker-b", 2))
            mesh.submit(make_task())
            self.assertEqual(mesh.dispatch_plan("watchdog-task")["worker-a"], ["chunk-1", "chunk-2"])
            lease = mesh.tasks["watchdog-task"].active_lease_id
            mesh.mark_chunk_complete("watchdog-task", "chunk-1", "a" * 64, lease)

            failed = mesh.reconcile_expired_leases(now=time.time() + 100)
            self.assertEqual(failed, ["watchdog-task"])
            self.assertIn("worker-a", mesh.tasks["watchdog-task"].failed_providers)
            self.assertEqual(
                mesh.dispatch_plan("watchdog-task"),
                {"worker-b": ["chunk-2"]},
            )

    def test_watchdog_restores_persisted_tasks_before_reconciliation(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "state.sqlite3"
            store = StateStore(db)
            first = ComputeMesh(state_store=store, lease_ttl_seconds=10)
            first.register_provider(approved_provider("worker-a", 1))
            first.submit(make_task())
            first.dispatch_plan("watchdog-task")

            restarted = ComputeMesh(state_store=StateStore(db), lease_ttl_seconds=10)
            restarted.register_provider(approved_provider("worker-a", 1))
            restarted.register_provider(approved_provider("worker-b", 2))
            failed = restarted.reconcile_expired_leases(now=time.time() + 100)
            self.assertEqual(failed, ["watchdog-task"])
            self.assertEqual(restarted.dispatch_plan("watchdog-task"), {"worker-b": ["chunk-1", "chunk-2"]})


if __name__ == "__main__":
    unittest.main()
