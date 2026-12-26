"""VM-style stress tests for durable ROBOCOP state across process restarts."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from compute_mesh.models import Task, TaskState, Workload
from compute_mesh.state_store import StateStore


class VmStressTests(unittest.TestCase):
    def test_100_task_persist_reopen_cycles(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "robocop.sqlite3"
            for index in range(100):
                task_id = f"vm-stress-{index:03d}"
                task = Task(task_id, f"idem-{index:03d}", Workload.CPU_PYTHON,
                            ("chunk-a", "chunk-b"))
                task.completed_chunks["chunk-a"] = f"{index:064x}"
                task.state = TaskState.CHECKPOINTED
                StateStore(db).save_task(task)
                restored = StateStore(db).load_task(task_id)
                self.assertIsNotNone(restored, task_id)
                self.assertEqual(restored.state, TaskState.CHECKPOINTED)
                self.assertEqual(restored.completed_chunks, {"chunk-a": f"{index:064x}"})
            self.assertEqual(len(StateStore(db).list_tasks()), 100)

    def test_committed_state_survives_abrupt_worker_process_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "crash.sqlite3"
            code = """
import os, sys
from compute_mesh.models import Task, Workload
from compute_mesh.state_store import StateStore
store = StateStore(sys.argv[1])
store.save_task(Task('crash-survivor', 'crash-idem', Workload.CPU_PYTHON, ('unit',)))
os._exit(23)
"""
            env = dict(os.environ)
            env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2])
            result = subprocess.run([sys.executable, "-c", code, str(db)],
                                    cwd=Path(__file__).resolve().parents[2],
                                    env=env, check=False, timeout=15)
            self.assertEqual(result.returncode, 23)
            restored = StateStore(db).load_task("crash-survivor")
            self.assertIsNotNone(restored)
            self.assertEqual(restored.idempotency_key, "crash-idem")

    def test_100_exclusive_lease_contention_attempts(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "leases.sqlite3")
            task = Task("lease-stress", "lease-idem", Workload.CPU_PYTHON, ("unit",))
            store.save_task(task)
            winner = store.acquire_lease(task.task_id, "worker-primary", 60, now=100)
            self.assertIsNotNone(winner)
            for index in range(100):
                self.assertIsNone(store.acquire_lease(
                    task.task_id, f"contender-{index}", 60, now=101
                ))
            self.assertEqual(store.get_lease(task.task_id, now=102)["lease_id"], winner)


if __name__ == "__main__":
    unittest.main(verbosity=2)
