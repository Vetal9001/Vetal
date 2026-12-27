#!/usr/bin/env python3
"""Small, explicit adapter runner for the FOX orchestration state core.

Only adapters supplied by the embedding application can execute. No shell,
dynamic imports, network access, publication, deployment or spending is provided.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Callable

from .core import OrchestratorError, Store


@dataclass(frozen=True)
class WorkerContext:
    store: Store
    task_id: str

    def checkpoint(self, value: dict) -> None:
        if not isinstance(value, dict):
            raise OrchestratorError("checkpoint must be a JSON object")
        self.store.checkpoint(self.task_id, value)


Adapter = Callable[[dict, dict | None, WorkerContext], dict]


def run_one(store: Store, job_id: str, adapters: dict[str, Adapter],
            lease_seconds: int = 900) -> dict | None:
    """Claim and execute one ready task; return None when the DAG is idle."""
    ready = store.ready(job_id)
    if not ready:
        return None

    task = ready[0]
    store.claim(task["task_id"], lease_seconds=lease_seconds)
    context = WorkerContext(store=store, task_id=task["task_id"])
    try:
        adapter = adapters.get(task["adapter"])
        if adapter is None:
            raise OrchestratorError("adapter is not registered: " + task["adapter"])
        payload = json.loads(task["payload"])
        checkpoint = json.loads(task["checkpoint"]) if task["checkpoint"] else None
        output = adapter(payload, checkpoint, context)
        if not isinstance(output, dict):
            raise OrchestratorError("adapter output must be a JSON object")
        store.complete(task["task_id"], output)
        return {"task": task["name"], "status": "SUCCEEDED", "output": output}
    except Exception as exc:
        # Missing adapters and malformed outputs are configuration failures,
        # not transient worker failures. Other adapter errors may be retried.
        retryable = not isinstance(exc, OrchestratorError)
        store.fail(task["task_id"], str(exc), retryable=retryable)
        return {"task": task["name"], "status": "FAILED", "error": str(exc)}


def run_until_idle(store: Store, job_id: str, adapters: dict[str, Adapter],
                   max_steps: int = 100, lease_seconds: int = 900) -> list[dict]:
    """Run at most max_steps ready tasks; never spins on blocked dependencies."""
    if not isinstance(max_steps, int) or isinstance(max_steps, bool) or max_steps < 1:
        raise OrchestratorError("max_steps must be a positive integer")
    results = []
    for _ in range(max_steps):
        result = run_one(store, job_id, adapters, lease_seconds)
        if result is None:
            break
        results.append(result)
    return results
