"""SQLite-backed task state, audit events, and expiring worker leases."""
from __future__ import annotations

import json
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path
from typing import Any

from .models import Task, TaskState, Workload


class StateStore:
    """Small durable coordinator store; SQLite is local, not a distributed DB."""

    def __init__(self, database: str | Path):
        self.database = str(database)
        if self.database != ":memory:":
            Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                PRAGMA foreign_keys=ON;
                CREATE TABLE IF NOT EXISTS tasks (
                    task_id TEXT PRIMARY KEY,
                    idempotency_key TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at REAL NOT NULL,
                    event TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    detail TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS leases (
                    task_id TEXT PRIMARY KEY REFERENCES tasks(task_id) ON DELETE CASCADE,
                    lease_id TEXT NOT NULL UNIQUE,
                    worker_id TEXT NOT NULL,
                    expires_at REAL NOT NULL
                );
            """)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.database, timeout=15, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    @staticmethod
    def _payload(task: Task) -> str:
        value: dict[str, Any] = {
            "task_id": task.task_id,
            "idempotency_key": task.idempotency_key,
            "workload": task.workload.value,
            "chunks": list(task.chunks),
            "required_capabilities": list(task.required_capabilities),
            "data_classification": task.data_classification,
            "max_attempts_per_chunk": task.max_attempts_per_chunk,
            "state": task.state.value,
            "completed_chunks": task.completed_chunks,
            "attempts": task.attempts,
            "active_provider": task.active_provider,
            "active_lease_id": task.active_lease_id,
            "failed_providers": sorted(task.failed_providers),
            "blocked_reason": task.blocked_reason,
        }
        return json.dumps(value, sort_keys=True, separators=(",", ":"))

    @staticmethod
    def _from_payload(payload: str) -> Task:
        value = json.loads(payload)
        return Task(
            task_id=value["task_id"],
            idempotency_key=value["idempotency_key"],
            workload=Workload(value["workload"]),
            chunks=tuple(value["chunks"]),
            required_capabilities=tuple(value["required_capabilities"]),
            data_classification=value["data_classification"],
            max_attempts_per_chunk=value["max_attempts_per_chunk"],
            state=TaskState(value["state"]),
            completed_chunks=dict(value["completed_chunks"]),
            attempts={key: int(count) for key, count in value["attempts"].items()},
            active_provider=value["active_provider"],
            active_lease_id=value["active_lease_id"],
            failed_providers=set(value["failed_providers"]),
            blocked_reason=value["blocked_reason"],
        )

    def save_task(self, task: Task) -> None:
        payload = self._payload(task)
        now = time.time()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT idempotency_key FROM tasks WHERE task_id=?", (task.task_id,)
            ).fetchone()
            if row and row["idempotency_key"] != task.idempotency_key:
                db.rollback()
                raise ValueError("task_id collision with a different idempotency key")
            db.execute("""
                INSERT INTO tasks(task_id,idempotency_key,payload,updated_at)
                VALUES(?,?,?,?)
                ON CONFLICT(task_id) DO UPDATE SET
                    payload=excluded.payload, updated_at=excluded.updated_at
            """, (task.task_id, task.idempotency_key, payload, now))
            db.commit()

    def load_task(self, task_id: str) -> Task | None:
        with self._connect() as db:
            row = db.execute("SELECT payload FROM tasks WHERE task_id=?", (task_id,)).fetchone()
        return self._from_payload(row["payload"]) if row else None

    def append_event(self, event: str, subject: str, detail: str) -> None:
        with self._connect() as db:
            db.execute(
                "INSERT INTO audit_events(created_at,event,subject,detail) VALUES(?,?,?,?)",
                (time.time(), event, subject, detail),
            )

    def list_events(self, subject: str | None = None) -> list[dict[str, Any]]:
        query = "SELECT event_id,created_at,event,subject,detail FROM audit_events"
        params: tuple[Any, ...] = ()
        if subject is not None:
            query += " WHERE subject=?"
            params = (subject,)
        query += " ORDER BY event_id"
        with self._connect() as db:
            rows = db.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def acquire_lease(self, task_id: str, worker_id: str, ttl_seconds: int,
                      now: float | None = None) -> str | None:
        if not worker_id.strip() or ttl_seconds < 1:
            raise ValueError("worker_id and positive ttl_seconds are required")
        current = time.time() if now is None else now
        lease_id = str(uuid.uuid4())
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM tasks WHERE task_id=?", (task_id,)).fetchone():
                db.rollback()
                raise KeyError(task_id)
            existing = db.execute(
                "SELECT expires_at FROM leases WHERE task_id=?", (task_id,)
            ).fetchone()
            if existing and existing["expires_at"] > current:
                db.rollback()
                return None
            db.execute("DELETE FROM leases WHERE task_id=?", (task_id,))
            db.execute(
                "INSERT INTO leases(task_id,lease_id,worker_id,expires_at) VALUES(?,?,?,?)",
                (task_id, lease_id, worker_id, current + ttl_seconds),
            )
            db.commit()
        return lease_id

    def get_lease(self, task_id: str, now: float | None = None) -> dict[str, Any] | None:
        current = time.time() if now is None else now
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT task_id,lease_id,worker_id,expires_at FROM leases WHERE task_id=? AND expires_at>?",
                (task_id, current),
            ).fetchone()
        return dict(row) if row else None

    def renew_lease(self, task_id: str, lease_id: str, worker_id: str,
                    ttl_seconds: int, now: float | None = None) -> bool:
        """Extend a live lease only for its current token and worker; expired leases cannot revive."""
        if not worker_id.strip() or ttl_seconds < 1:
            raise ValueError("worker_id and positive ttl_seconds are required")
        current = time.time() if now is None else now
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            cursor = db.execute(
                "UPDATE leases SET expires_at=? "
                "WHERE task_id=? AND lease_id=? AND worker_id=? AND expires_at>?",
                (current + ttl_seconds, task_id, lease_id, worker_id, current),
            )
            db.commit()
        return cursor.rowcount == 1

    def list_tasks(self) -> list[Task]:
        """Return durable task snapshots in stable order for watchdog reconciliation."""
        with closing(self._connect()) as db:
            rows = db.execute("SELECT payload FROM tasks ORDER BY task_id").fetchall()
        return [self._from_payload(row["payload"]) for row in rows]

    def release_lease(self, task_id: str, lease_id: str) -> bool:
        with self._connect() as db:
            cursor = db.execute(
                "DELETE FROM leases WHERE task_id=? AND lease_id=?", (task_id, lease_id)
            )
            return cursor.rowcount == 1

    def expire_leases(self, now: float | None = None) -> list[str]:
        current = time.time() if now is None else now
        with self._connect() as db:
            rows = db.execute(
                "SELECT task_id FROM leases WHERE expires_at<=? ORDER BY task_id", (current,)
            ).fetchall()
            task_ids = [row["task_id"] for row in rows]
            db.execute("DELETE FROM leases WHERE expires_at<=?", (current,))
        return task_ids
