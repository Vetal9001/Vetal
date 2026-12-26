"""Safe local end-to-end bridge from the scheduler to the worker simulator."""
from __future__ import annotations
import base64
import hashlib
import json

from .scheduler import ComputeMesh
from .worker_protocol import LocalWorkerSimulator, ProtocolError, WorkerResult, sign_request


def execute_local_dispatch(
    mesh: ComputeMesh,
    worker: LocalWorkerSimulator,
    *,
    worker_id: str,
    worker_secret: bytes,
    task_id: str,
    chunk_inputs: dict[str, bytes],
) -> list[WorkerResult]:
    """Dispatch one scheduler lease to the local simulator and checkpoint verified digests.

    Requires durable scheduler leases. This is a deterministic integration test path,
    not a remote provider adapter.
    """
    if mesh.state_store is None:
        raise ProtocolError("durable lease store is required for worker execution")
    if not isinstance(worker_secret, bytes) or len(worker_secret) < 32:
        raise ProtocolError("worker secret must be bytes with at least 32 bytes")
    if not worker_id:
        raise ProtocolError("worker_id is required")
    if any(not isinstance(value, (bytes, bytearray, memoryview))
           for value in chunk_inputs.values()):
        raise ProtocolError("all chunk inputs must be bytes-like")
    task = mesh.tasks[task_id]
    pending = [chunk for chunk in task.chunks if chunk not in task.completed_chunks]
    if set(chunk_inputs) != set(pending):
        raise ProtocolError("chunk input keys must exactly match all pending task chunks")
    if task.active_provider is None:
        plan = mesh.dispatch_plan(task_id)
        chunks = plan.get(worker_id)
        if not chunks:
            raise ProtocolError("scheduler did not authorize this worker")
    elif task.active_provider == worker_id:
        active_lease = mesh.state_store.get_lease(task_id)
        if (not task.active_lease_id or not active_lease
                or active_lease["lease_id"] != task.active_lease_id
                or active_lease["worker_id"] != worker_id):
            raise ProtocolError("worker lease is missing, expired, or mismatched")
        chunks = pending
    else:
        raise ProtocolError("task is leased to a different worker")
    lease_id = task.active_lease_id
    if not lease_id:
        raise ProtocolError("scheduler did not issue a durable worker lease")

    results: list[WorkerResult] = []
    for chunk_id in chunks:
        if not mesh.heartbeat(task_id, worker_id, lease_id):
            raise ProtocolError("worker lease heartbeat was rejected")
        raw = bytes(chunk_inputs[chunk_id])
        payload = json.dumps({
            "operation": "sha256",
            "input_b64": base64.b64encode(raw).decode("ascii"),
        }, sort_keys=True, separators=(",", ":")).encode("utf-8")
        request_id = hashlib.sha256(
            (task_id + "\0" + chunk_id).encode("utf-8")
        ).hexdigest()[:32]
        request = sign_request(
            worker_id=worker_id, request_id=request_id, secret=worker_secret, body=payload,
        )
        result = worker.handle(request)
        if result.request_id != request_id or result.status != "completed":
            raise ProtocolError("worker response does not match the request")
        digest = result.result.get("sha256")
        if not isinstance(digest, str):
            raise ProtocolError("worker result is missing a SHA-256 digest")
        mesh.mark_chunk_complete(task_id, chunk_id, digest, lease_id)
        results.append(result)
    mesh.finalize(task_id)
    return results
