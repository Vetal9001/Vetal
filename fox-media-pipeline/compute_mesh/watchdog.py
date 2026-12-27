"""Supervised watchdog loop for FOX COMPUTE MESH.

This module supplies a process-level loop; it does not connect providers or execute jobs.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Callable

from .scheduler import ComputeMesh


@dataclass(frozen=True)
class WatchdogHealth:
    running: bool
    sweeps: int
    last_sweep_at: float | None
    last_failed_tasks: tuple[str, ...]
    last_error: str | None


class WatchdogRunner:
    """Repeatedly reconciles leases while keeping the coordinator alive on sweep errors."""

    def __init__(
        self,
        mesh: ComputeMesh,
        interval_seconds: float = 5.0,
        on_error: Callable[[Exception], None] | None = None,
        on_sweep: Callable[[list[str]], None] | None = None,
    ) -> None:
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive")
        if mesh.state_store is None:
            raise ValueError("watchdog requires a durable StateStore")
        self.mesh = mesh
        self.interval_seconds = interval_seconds
        self.on_error = on_error
        self.on_sweep = on_sweep
        self._running = False
        self._sweeps = 0
        self._last_sweep_at: float | None = None
        self._last_failed_tasks: tuple[str, ...] = ()
        self._last_error: str | None = None

    def run_once(self, now: float | None = None) -> list[str]:
        failed = self.mesh.reconcile_expired_leases(now=now)
        self._sweeps += 1
        self._last_sweep_at = time.time() if now is None else now
        self._last_failed_tasks = tuple(failed)
        self._last_error = None
        if self.on_sweep is not None:
            self.on_sweep(failed)
        return failed

    def run_forever(self, stop_event: threading.Event) -> None:
        """Run until stop_event is set; errors are reported but do not kill the loop."""
        self._running = True
        try:
            while not stop_event.is_set():
                started = time.monotonic()
                try:
                    self.run_once()
                except Exception as exc:  # keep watchdog alive; expose degraded health
                    self._last_error = f"{type(exc).__name__}: {exc}"
                    if self.on_error is not None:
                        try:
                            self.on_error(exc)
                        except Exception as callback_error:
                            self._last_error = (
                                f"{self._last_error}; error callback failed: "
                                f"{type(callback_error).__name__}: {callback_error}"
                            )
                remaining = max(0.0, self.interval_seconds - (time.monotonic() - started))
                if stop_event.wait(remaining):
                    break
        finally:
            self._running = False

    def health(self) -> WatchdogHealth:
        return WatchdogHealth(
            running=self._running,
            sweeps=self._sweeps,
            last_sweep_at=self._last_sweep_at,
            last_failed_tasks=self._last_failed_tasks,
            last_error=self._last_error,
        )
