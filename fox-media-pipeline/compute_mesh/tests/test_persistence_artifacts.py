"""Durable state, lease expiry, and artifact validation tests."""
import hashlib
import tempfile
import unittest
from pathlib import Path

from compute_mesh.artifacts import verify_artifact
from compute_mesh.models import Task, TaskState, Workload
from compute_mesh.state_store import StateStore


def make_task():
    return Task("durable-1", "key-1", Workload.BLENDER_EEVEE, ("frame-1", "frame-2"))


class StateStoreTests(unittest.TestCase):
    def test_task_survives_store_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "state.sqlite3"
            store = StateStore(db)
            task = make_task()
            task.completed_chunks["frame-1"] = "a" * 64
            task.attempts["frame-2"] = 1
            task.failed_providers.add("provider-a")
            task.state = TaskState.CHECKPOINTED
            store.save_task(task)
            reopened = StateStore(db).load_task("durable-1")
            self.assertEqual(reopened.state, TaskState.CHECKPOINTED)
            self.assertEqual(reopened.completed_chunks, {"frame-1": "a" * 64})
            self.assertEqual(reopened.failed_providers, {"provider-a"})
            self.assertEqual(reopened.attempts, {"frame-2": 1})

    def test_task_idempotency_collision_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.sqlite3")
            store.save_task(make_task())
            other = Task("durable-1", "different-key", Workload.BLENDER_EEVEE, ("frame-1",))
            with self.assertRaises(ValueError):
                store.save_task(other)

    def test_lease_is_exclusive_and_expired_lease_can_be_reclaimed(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.sqlite3")
            store.save_task(make_task())
            lease = store.acquire_lease("durable-1", "worker-a", 30, now=100)
            self.assertIsNotNone(lease)
            self.assertIsNone(store.acquire_lease("durable-1", "worker-b", 30, now=110))
            self.assertEqual(store.expire_leases(now=131), ["durable-1"])
            self.assertIsNotNone(store.acquire_lease("durable-1", "worker-b", 30, now=132))

    def test_lease_release_requires_matching_token(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.sqlite3")
            store.save_task(make_task())
            lease = store.acquire_lease("durable-1", "worker-a", 30, now=100)
            self.assertFalse(store.release_lease("durable-1", "wrong-token"))
            self.assertTrue(store.release_lease("durable-1", lease))

    def test_audit_events_are_durable_and_filterable(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.sqlite3")
            store.append_event("provider_failed", "durable-1", "timeout")
            self.assertEqual(len(StateStore(Path(tmp) / "state.sqlite3").list_events("durable-1")), 1)


class ArtifactTests(unittest.TestCase):
    def test_valid_artifact_is_verified_from_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "frame.png"
            file.write_bytes(b"actual frame bytes")
            digest = hashlib.sha256(file.read_bytes()).hexdigest()
            result = verify_artifact(tmp, "frame.png", digest)
            self.assertTrue(result.valid)
            self.assertEqual(result.sha256, digest)

    def test_hash_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "frame.png").write_bytes(b"actual frame bytes")
            result = verify_artifact(tmp, "frame.png", "0" * 64)
            self.assertFalse(result.valid)
            self.assertEqual(result.reason, "SHA-256 mismatch")

    def test_path_traversal_and_absolute_paths_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(verify_artifact(tmp, "../outside", "0" * 64).valid)
            self.assertFalse(verify_artifact(tmp, "/etc/passwd", "0" * 64).valid)

    def test_missing_and_empty_files_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(verify_artifact(tmp, "missing.png", "0" * 64).valid)
            empty = Path(tmp) / "empty.png"
            empty.write_bytes(b"")
            self.assertFalse(verify_artifact(tmp, "empty.png", hashlib.sha256(b"").hexdigest()).valid)


if __name__ == "__main__":
    unittest.main()
