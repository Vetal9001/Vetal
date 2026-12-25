# FOX COMPUTE MESH — Core v0.1

This package implements the first local/test-only scheduler core. It does **not** connect to any provider, launch a notebook/VM, create accounts, upload files, or run Blender.

## Included

- Typed provider/task models and explicit task states.
- Fail-closed provider eligibility and zero-cost checks.
- Deterministic provider ranking.
- Bounded per-task retries and provider failover.
- Chunk-level SHA-256 checkpoint records and immutable completion digests.
- Idempotent task submission and a durable SQLite-backed audit log (when configured).
- SQLite task persistence, restart restoration, durable audit events, expiring exclusive worker leases, worker heartbeats, and watchdog reconciliation of expired leases with bounded failover.
- Local artifact verification from actual file bytes, with path traversal and symlink rejection.
- SheepIt preflight manifest validator and Blender-side asset inventory probe; neither uploads files or contacts SheepIt.
- Example provider registry with every provider disabled.

## Run tests

From the `fox-media-pipeline` directory:

```bash
python -m unittest discover -s compute_mesh/tests -v
```

Python 3.11+; standard library only.

## Safety model

A provider is rejected unless it is enabled, already owner-authorized, has reviewed terms, permits the workload automation and commercial use, has confirmed free capacity and billing behavior, requires no payment method, uses no trial/promotional credits, cannot create billable overage, supports the requested workload, checkpoints, and artifact export.

The scheduler does not treat provider discovery as authorization. All example adapters remain disabled. If no provider passes the checks, the task is blocked. There is no paid fallback.

## Worker heartbeat and failover timing

- The default worker lease TTL is 30 seconds. A worker should send a heartbeat at least every 10 seconds (one third of the TTL is the operational target).
- Heartbeats renew only a still-live lease with the exact task ID, lease token, and worker/provider ID. Expired or mismatched leases cannot be revived.
- The coordinator must call `ComputeMesh.reconcile_expired_leases()` on a short watchdog interval (recommended every 5 seconds). The sweep restores persisted task snapshots, expires leases, records provider failure, and leaves completed chunks intact for the next eligible provider.
- The current package does not start a background loop by itself; the future ROBOCOP service must own this polling loop and keep it alive under a supervisor.
- These are local coordinator primitives and deterministic tests, not a hosted always-on watchdog. Actual failover latency also includes the watchdog polling interval, provider eligibility checks, and worker startup time.

## Current limitations — important

- This is a deterministic scheduler core with optional local SQLite persistence, not yet a hosted service or complete distributed worker protocol.
- SQLite is a single-coordinator local store; it is not a shared multi-host database. Stateful scheduler dispatch acquires exclusive leases and rejects stale worker checkpoint submissions, but provider adapters and remote worker execution are not implemented.
- Artifact verification checks actual locally staged bytes; it does not fetch remote artifacts or prove provider provenance. A provider adapter must download into a controlled staging root before verification.
- Provider adapters, live quota probes, Kaggle notebook, real failover, Blender execution, FFmpeg execution, and production QC are not implemented or verified.
- A provider marked eligible in a test fixture is not evidence that any real provider currently qualifies.
- No credentials or private assets are included.

Provider review: see `docs/FOX_COMPUTE_PROVIDER_REVIEW_2026-12-21.md`. Kaggle is disqualified for commercial production rendering under the reviewed terms and staff guidance. SheepIt is the best Blender-specific candidate, but remains blocked pending contribution capacity, explicit approval for third-party worker processing, a baked self-contained `.blend`, and a supported integration path. The `blender_scene_probe.py` script runs inside Blender to inventory dependencies; pass its JSON output to `sheepit_preflight.py` for local checks. This is a preflight only, not a remote upload or provider approval.

Next milestones: integrate worker leases into a worker protocol; create a self-contained Blender scene package; run a non-confidential SheepIt compatibility preflight; then consider a provider adapter only after all policy and owner-authorization gates pass. No provider is currently active.
