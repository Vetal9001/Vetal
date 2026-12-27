import tempfile
import unittest
from pathlib import Path

from orchestrator.core import Store
from orchestrator.worker import run_until_idle


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "state.db")

    def tearDown(self):
        self.tmp.cleanup()

    def test_runs_dependency_chain_to_success(self):
        job = self.store.create_job("FM-TEST-001", "v1", [
            {"name": "research", "adapter": "research"},
            {"name": "render", "adapter": "render", "depends_on": ["research"]},
            {"name": "qc", "adapter": "qc", "depends_on": ["render"]},
        ])
        seen = []

        def adapter(name):
            def run(payload, checkpoint, context):
                seen.append(name)
                return {"artifact": name, "verified": True}
            return run

        adapters = {name: adapter(name) for name in ("research", "render", "qc")}
        results = run_until_idle(self.store, job, adapters)
        snapshot = self.store.snapshot(job)

        self.assertEqual([r["status"] for r in results], ["SUCCEEDED"] * 3)
        self.assertEqual(seen, ["research", "render", "qc"])
        self.assertEqual(snapshot["job"]["status"], "SUCCEEDED")
        self.assertTrue(all(t["status"] == "SUCCEEDED" for t in snapshot["tasks"]))

    def test_missing_adapter_fails_closed(self):
        job = self.store.create_job("FM-TEST-002", "v1", [
            {"name": "render", "adapter": "not-installed"},
        ])
        results = run_until_idle(self.store, job, {})
        self.assertEqual(results[0]["status"], "FAILED")
        self.assertEqual(self.store.snapshot(job)["tasks"][0]["status"], "BLOCKED")

    def test_step_limit_is_enforced(self):
        job = self.store.create_job("FM-TEST-003", "v1", [
            {"name": "a", "adapter": "a"},
            {"name": "b", "adapter": "b"},
        ])
        adapter = lambda payload, checkpoint, context: {"ok": True}
        results = run_until_idle(self.store, job, {"a": adapter, "b": adapter}, max_steps=1)
        self.assertEqual(len(results), 1)
        self.assertEqual(self.store.snapshot(job)["job"]["status"], "RUNNING")


if __name__ == "__main__":
    unittest.main()
