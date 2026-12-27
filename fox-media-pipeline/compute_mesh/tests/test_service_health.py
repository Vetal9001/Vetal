"""Read-only local health payload tests."""
import json
import unittest
from http.server import HTTPServer
from threading import Thread
from urllib.request import urlopen

from compute_mesh.service import health_payload, make_handler
from compute_mesh.watchdog import WatchdogRunner


class FakeStore:
    def list_tasks(self):
        return []

    def expire_leases(self, now=None):
        return []

    def get_lease(self, task_id, now=None):
        return None


class FakeMesh:
    state_store = FakeStore()

    def reconcile_expired_leases(self, now=None):
        return []


class ServiceHealthTests(unittest.TestCase):
    def test_health_payload_reports_idle_service(self):
        runner = WatchdogRunner(FakeMesh())
        payload = health_payload(runner)
        self.assertEqual(payload["service"], "FOX_ROBOCOP_WATCHDOG")
        self.assertEqual(payload["status"], "ok")
        self.assertFalse(payload["running"])
        self.assertEqual(payload["sweeps"], 0)
        self.assertIn("generated_at", payload)

    def test_health_payload_reports_degraded_watchdog(self):
        runner = WatchdogRunner(FakeMesh())
        runner._last_error = "sqlite temporarily unavailable"
        payload = health_payload(runner)
        self.assertEqual(payload["status"], "degraded")
        self.assertEqual(payload["last_error"], "sqlite temporarily unavailable")


    def test_loopback_health_endpoint_returns_json(self):
        runner = WatchdogRunner(FakeMesh())
        server = HTTPServer(("127.0.0.1", 0), make_handler(runner))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urlopen(f"http://127.0.0.1:{server.server_port}/health", timeout=2) as response:
                self.assertEqual(response.status, 200)
                payload = json.loads(response.read().decode("utf-8"))
            self.assertEqual(payload["service"], "FOX_ROBOCOP_WATCHDOG")
            self.assertEqual(payload["status"], "ok")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
