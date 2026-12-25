"""Local ROBOCOP watchdog service with a loopback-only health endpoint."""
from __future__ import annotations

import argparse
import json
import signal
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Type

from .scheduler import ComputeMesh
from .state_store import StateStore
from .watchdog import WatchdogRunner
from .intelligence import RobocopIntelligence


def health_payload(
    runner: WatchdogRunner, intelligence: RobocopIntelligence | None = None
) -> dict[str, object]:
    health = runner.health()
    return {
        "service": "FOX_ROBOCOP_WATCHDOG",
        "status": "degraded" if health.last_error else "ok",
        "running": health.running,
        "sweeps": health.sweeps,
        "last_sweep_at": health.last_sweep_at,
        "last_failed_tasks": list(health.last_failed_tasks),
        "last_error": health.last_error,
        "repair_proposals": [proposal.__dict__ for proposal in intelligence.repair_proposals(now=time.time())] if intelligence else [],
        "generated_at": time.time(),
    }


def make_handler(
    runner: WatchdogRunner, intelligence: RobocopIntelligence | None = None
) -> Type[BaseHTTPRequestHandler]:
    class HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path != "/health":
                self.send_error(404)
                return
            body = json.dumps(health_payload(runner, intelligence), sort_keys=True).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            return

    return HealthHandler


def serve(database: str | Path, interval_seconds: float = 5.0, port: int = 8765) -> None:
    if not 0 <= port <= 65535:
        raise ValueError("port must be between 0 and 65535")
    mesh = ComputeMesh(state_store=StateStore(database))
    intelligence = RobocopIntelligence(mesh)
    runner = WatchdogRunner(
        mesh, interval_seconds=interval_seconds,
        on_sweep=lambda failed: intelligence.record_watchdog_failures(failed, now=time.time()),
    )
    stop = threading.Event()
    watchdog_thread = threading.Thread(
        target=runner.run_forever, args=(stop,), name="fox-watchdog", daemon=True
    )
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(runner, intelligence))
    server_thread = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.2},
        name="fox-health-http", daemon=True,
    )

    def request_stop(signum: int, frame: object) -> None:
        stop.set()
        threading.Thread(target=server.shutdown, daemon=True).start()

    previous_int = signal.signal(signal.SIGINT, request_stop)
    previous_term = signal.signal(signal.SIGTERM, request_stop)
    watchdog_thread.start()
    server_thread.start()
    try:
        server_thread.join()
    finally:
        stop.set()
        server.shutdown()
        server.server_close()
        watchdog_thread.join(timeout=max(2.0, interval_seconds + 1.0))
        signal.signal(signal.SIGINT, previous_int)
        signal.signal(signal.SIGTERM, previous_term)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local FOX ROBOCOP watchdog.")
    parser.add_argument("--db", default="fox-compute-state.sqlite3")
    parser.add_argument("--interval", type=float, default=5.0)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    serve(args.db, args.interval, args.port)


if __name__ == "__main__":
    main()
