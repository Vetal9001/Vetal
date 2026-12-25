"""Process-loop tests for the supervised watchdog."""
import threading
import unittest

from compute_mesh.watchdog import WatchdogRunner


class FakeStore:
    def __init__(self):
        self.tasks = []

    def list_tasks(self):
        return list(self.tasks)

    def expire_leases(self, now=None):
        return []

    def get_lease(self, task_id, now=None):
        return None


class FakeMesh:
    def __init__(self, failures=None):
        self.state_store = FakeStore()
        self.calls = 0
        self.failures = list(failures or [])

    def reconcile_expired_leases(self, now=None):
        self.calls += 1
        if self.failures:
            raise self.failures.pop(0)
        return ["task-1"] if self.calls == 1 else []


class WatchdogRunnerTests(unittest.TestCase):
    def test_run_once_updates_health(self):
        mesh = FakeMesh()
        runner = WatchdogRunner(mesh, interval_seconds=0.01)
        self.assertEqual(runner.run_once(now=123.0), ["task-1"])
        health = runner.health()
        self.assertEqual(health.sweeps, 1)
        self.assertEqual(health.last_sweep_at, 123.0)
        self.assertEqual(health.last_failed_tasks, ("task-1",))
        self.assertIsNone(health.last_error)

    def test_loop_survives_one_sweep_error_and_stops_cleanly(self):
        mesh = FakeMesh([RuntimeError("transient store issue")])
        stop = threading.Event()
        errors = []
        runner = WatchdogRunner(mesh, interval_seconds=0.001, on_error=errors.append)

        def stop_after_two_sweeps():
            while mesh.calls < 2:
                stop.wait(0.001)
            stop.set()

        stopper = threading.Thread(target=stop_after_two_sweeps)
        stopper.start()
        runner.run_forever(stop)
        stopper.join(timeout=1)

        self.assertGreaterEqual(mesh.calls, 2)
        self.assertEqual(len(errors), 1)
        self.assertIn("transient store issue", str(errors[0]))
        # A later successful sweep clears the transient degraded state.
        self.assertIsNone(runner.health().last_error)
        self.assertFalse(runner.health().running)

    def test_rejects_non_positive_interval_and_missing_store(self):
        with self.assertRaises(ValueError):
            WatchdogRunner(FakeMesh(), interval_seconds=0)
        mesh = FakeMesh()
        mesh.state_store = None
        with self.assertRaises(ValueError):
            WatchdogRunner(mesh)


if __name__ == "__main__":
    unittest.main()
