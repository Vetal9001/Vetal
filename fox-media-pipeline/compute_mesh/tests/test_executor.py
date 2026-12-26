"""Scheduler-to-worker local end-to-end integration tests."""
import hashlib
import tempfile
import unittest
from pathlib import Path

from compute_mesh import ComputeMesh, Provider, StateStore, Task, TaskState, Workload
from compute_mesh.executor import execute_local_dispatch
from compute_mesh.worker_protocol import HMACRequestVerifier, LocalWorkerSimulator, ProtocolError


class LocalExecutorTests(unittest.TestCase):
    def setUp(self):
        self.secret = b"w" * 32
        self.temp = tempfile.TemporaryDirectory()
        self.store = StateStore(Path(self.temp.name) / "state.sqlite3")
        self.mesh = ComputeMesh(state_store=self.store, lease_ttl_seconds=60)
        self.mesh.register_provider(Provider(
            provider_id="worker-a", display_name="local worker", enabled=True,
            owner_authorized=True, terms_reviewed=True, automation_permitted=True,
            commercial_use_permitted=True, free_capacity_confirmed=True,
            billing_behavior_verified=True, provider_status="approved",
            requires_payment_method=False, uses_trial_or_promotional_credit=False,
            may_generate_overage=False, supports_workloads=(Workload.CPU_PYTHON.value,),
            supports_checkpointing=True, supports_artifact_export=True,
        ))
        self.verifier = HMACRequestVerifier({"worker-a": self.secret})
        self.worker = LocalWorkerSimulator(self.verifier)

    def tearDown(self):
        self.temp.cleanup()

    def add_task(self):
        task = Task("integration-task", "integration-key", Workload.CPU_PYTHON,
                    ("chunk-1", "chunk-2"))
        self.mesh.submit(task)
        return task

    def test_scheduler_dispatches_executes_and_checkpoints_every_chunk(self):
        task = self.add_task()
        inputs = {"chunk-1": b"frame-one", "chunk-2": b"frame-two"}
        results = execute_local_dispatch(self.mesh, self.worker, worker_id="worker-a",
            worker_secret=self.secret, task_id=task.task_id, chunk_inputs=inputs)
        self.assertEqual(len(results), 2)
        self.assertEqual(task.state, TaskState.SUCCEEDED)
        self.assertEqual(task.completed_chunks["chunk-1"], hashlib.sha256(b"frame-one").hexdigest())
        self.assertEqual(task.completed_chunks["chunk-2"], hashlib.sha256(b"frame-two").hexdigest())
        self.assertIsNone(self.store.get_lease(task.task_id))

    def test_missing_chunk_input_is_rejected_before_lease_acquisition(self):
        task = self.add_task()
        with self.assertRaisesRegex(ProtocolError, "exactly match"):
            execute_local_dispatch(self.mesh, self.worker, worker_id="worker-a",
                worker_secret=self.secret, task_id=task.task_id, chunk_inputs={"chunk-1": b"x"})
        self.assertIsNone(task.active_lease_id)
        self.assertIsNone(self.store.get_lease(task.task_id))

    def test_unapproved_provider_cannot_reach_worker(self):
        task = self.add_task()
        self.mesh.providers["worker-a"] = Provider(
            provider_id="worker-a", display_name="unapproved", enabled=False,
        )
        with self.assertRaisesRegex(ProtocolError, "did not authorize"):
            execute_local_dispatch(self.mesh, self.worker, worker_id="worker-a",
                worker_secret=self.secret, task_id=task.task_id,
                chunk_inputs={"chunk-1": b"x", "chunk-2": b"y"})
        self.assertIsNone(task.active_lease_id)

    def test_partial_progress_resumes_under_same_live_lease(self):
        task = self.add_task()
        inputs = {"chunk-1": b"frame-one", "chunk-2": b"frame-two"}

        class FailOnSecondCall:
            def __init__(self, delegate):
                self.delegate = delegate
                self.calls = 0
            def handle(self, request):
                self.calls += 1
                if self.calls == 2:
                    raise RuntimeError("simulated worker interruption")
                return self.delegate.handle(request)

        failing = FailOnSecondCall(self.worker)
        with self.assertRaisesRegex(RuntimeError, "interruption"):
            execute_local_dispatch(self.mesh, failing, worker_id="worker-a",
                worker_secret=self.secret, task_id=task.task_id, chunk_inputs=inputs)
        self.assertIn("chunk-1", task.completed_chunks)
        self.assertNotIn("chunk-2", task.completed_chunks)
        self.assertEqual(task.active_provider, "worker-a")
        self.assertIsNotNone(self.store.get_lease(task.task_id))

        resumed = execute_local_dispatch(self.mesh, self.worker, worker_id="worker-a",
            worker_secret=self.secret, task_id=task.task_id, chunk_inputs={"chunk-2": b"frame-two"})
        self.assertEqual(len(resumed), 1)
        self.assertEqual(task.state, TaskState.SUCCEEDED)
        self.assertIsNone(self.store.get_lease(task.task_id))

    def test_invalid_chunk_type_is_rejected_before_lease_acquisition(self):
        task = self.add_task()
        with self.assertRaisesRegex(ProtocolError, "bytes-like"):
            execute_local_dispatch(self.mesh, self.worker, worker_id="worker-a",
                worker_secret=self.secret, task_id=task.task_id,
                chunk_inputs={"chunk-1": "not-bytes", "chunk-2": b"valid"})
        self.assertIsNone(task.active_lease_id)

    def test_execution_requires_durable_lease_store(self):
        mesh = ComputeMesh()
        task = Task("no-store", "no-store-key", Workload.CPU_PYTHON, ("chunk",))
        mesh.submit(task)
        with self.assertRaisesRegex(ProtocolError, "durable lease store"):
            execute_local_dispatch(mesh, self.worker, worker_id="worker-a",
                worker_secret=self.secret, task_id=task.task_id, chunk_inputs={"chunk": b"x"})


if __name__ == "__main__":
    unittest.main()
