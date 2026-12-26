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
    task = mesh.tasks[task_id]
    pending = [chunk for chunk in task.chunks if chunk not in task.completed_chunks]
    if set(chunk_inputs) != set(pending):
        raise ProtocolError("chunk input keys must exactly match all pending task chunks")
    if task.active_provider is not None:
        raise ProtocolError("task already has an active worker lease")
    plan = mesh.dispatch_plan(task_id)
    chunks = plan.get(worker_id)
    if not chunks:
        raise ProtocolError("scheduler did not authorize this worker")
    lease_id = task.active_lease_id
    if not lease_id:
        raise ProtocolError("scheduler did not issue a durable worker lease")

    results: list[WorkerResult] = []
    for chunk_id in chunks:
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
        digest = result.result.get("sha256")
        if not isinstance(digest, str):
            raise ProtocolError("worker result is missing a SHA-256 digest")
        mesh.mark_chunk_complete(task_id, chunk_id, digest, lease_id)
        results.append(result)
    mesh.finalize(task_id)
    return results
