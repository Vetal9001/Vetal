"""Deterministic, fail-closed scheduler with bounded chunk failover."""
from __future__ import annotations

from dataclasses import dataclass, field

from .models import Provider, Task, TaskState
from .policy import evaluate_provider
from .state_store import StateStore


@dataclass
class ComputeMesh:
    providers: dict[str, Provider] = field(default_factory=dict)
    tasks: dict[str, Task] = field(default_factory=dict)
    audit_log: list[dict[str, str]] = field(default_factory=list)
    state_store: StateStore | None = None

    def register_provider(self, provider: Provider) -> None:
        if not provider.provider_id or provider.provider_id in self.providers:
            raise ValueError("provider_id must be non-empty and unique")
        self.providers[provider.provider_id] = provider
        self._audit("provider_registered", provider.provider_id, "registration only; no connection made")

    def submit(self, task: Task) -> None:
        if self.state_store is not None:
            persisted = self.state_store.load_task(task.task_id)
            if persisted is not None:
                if persisted.idempotency_key != task.idempotency_key:
                    raise ValueError("task_id collision with a different idempotency key")
                self.tasks[task.task_id] = persisted
                self._audit("task_restored", task.task_id, "restored from durable state")
                return
        if task.task_id in self.tasks:
            existing = self.tasks[task.task_id]
            if existing.idempotency_key != task.idempotency_key:
                raise ValueError("task_id collision with a different idempotency key")
            return
        self.tasks[task.task_id] = task
        self._persist_task(task)
        self._audit("task_submitted", task.task_id, task.idempotency_key)

    def eligible_providers(self, task: Task) -> list[Provider]:
        eligible = []
        for provider in self.providers.values():
            if provider.provider_id in task.failed_providers:
                continue
            result = evaluate_provider(provider, task)
            self._audit("eligibility", provider.provider_id, result.reason)
            if result.allowed:
                eligible.append(provider)
        return sorted(eligible, key=lambda item: (item.priority, item.provider_id))

    def dispatch_plan(self, task_id: str) -> dict[str, list[str]]:
        task = self.tasks[task_id]
        if task.state in (TaskState.SUCCEEDED, TaskState.FAILED_FINAL, TaskState.CANCELLED):
            return {}
        pending = [chunk for chunk in task.chunks if chunk not in task.completed_chunks]
        if not pending:
            task.state = TaskState.SUCCEEDED
            self._persist_task(task)
            return {}
        candidates = self.eligible_providers(task)
        if not candidates:
            task.state = TaskState.BLOCKED_COST
            task.blocked_reason = "no provider passed the fail-closed cost and policy checks"
            self._audit("dispatch_blocked", task_id, task.blocked_reason)
            self._persist_task(task)
            return {}
        provider = candidates[0]
        task.state = TaskState.READY
        task.active_provider = provider.provider_id
        self._audit("dispatch_planned", task_id, f"{provider.provider_id}: {','.join(pending)}")
        self._persist_task(task)
        return {provider.provider_id: pending}

    def mark_chunk_complete(self, task_id: str, chunk_id: str, sha256: str) -> None:
        task = self.tasks[task_id]
        if chunk_id not in task.chunks:
            raise ValueError("unknown chunk")
        if len(sha256) != 64 or any(c not in "0123456789abcdefABCDEF" for c in sha256):
            raise ValueError("a valid SHA-256 digest is required")
        previous = task.completed_chunks.get(chunk_id)
        if previous and previous != sha256:
            raise ValueError("completed chunk digest is immutable")
        task.completed_chunks[chunk_id] = sha256.lower()
        task.state = TaskState.CHECKPOINTED
        self._audit("chunk_checkpointed", task_id, f"{chunk_id}:{sha256.lower()}")
        self._persist_task(task)

    def provider_failed(self, task_id: str, provider_id: str, reason: str) -> None:
        task = self.tasks[task_id]
        if task.active_provider != provider_id:
            raise ValueError("failure does not match the active provider lease")
        task.active_provider = None
        task.failed_providers.add(provider_id)
        pending = [chunk for chunk in task.chunks if chunk not in task.completed_chunks]
        for chunk in pending:
            task.attempts[chunk] = task.attempts.get(chunk, 0) + 1
        exhausted = [chunk for chunk in pending
                     if task.attempts.get(chunk, 0) >= task.max_attempts_per_chunk]
        if exhausted:
            task.state = TaskState.FAILED_FINAL
            task.blocked_reason = f"retry budget exhausted for: {','.join(exhausted)}"
        else:
            task.state = TaskState.RETRYABLE_FAILURE
            task.blocked_reason = reason
        self._audit("provider_failed", task_id, f"{provider_id}: {reason}")
        self._persist_task(task)

    def finalize(self, task_id: str) -> bool:
        task = self.tasks[task_id]
        if all(chunk in task.completed_chunks for chunk in task.chunks):
            task.state = TaskState.SUCCEEDED
            task.active_provider = None
            self._audit("task_succeeded", task_id, "all chunks have verified SHA-256 records")
            self._persist_task(task)
            return True
        return False

    def _persist_task(self, task: Task) -> None:
        if self.state_store is not None:
            self.state_store.save_task(task)

    def _audit(self, event: str, subject: str, detail: str) -> None:
        self.audit_log.append({"event": event, "subject": subject, "detail": detail})
        if self.state_store is not None:
            self.state_store.append_event(event, subject, detail)
