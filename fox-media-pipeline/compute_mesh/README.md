# FOX COMPUTE MESH — Core v0.1

This package implements the first local/test-only scheduler core. It does **not** connect to any provider, launch a notebook/VM, create accounts, upload files, or run Blender.

## Included

- Typed provider/task models and explicit task states.
- Fail-closed provider eligibility and zero-cost checks.
- Deterministic provider ranking.
- Bounded per-task retries and provider failover.
- Chunk-level SHA-256 checkpoint records and immutable completion digests.
- Idempotent task submission and a durable SQLite-backed audit log (when configured).
- SQLite task persistence, restart restoration, and expiring exclusive worker leases.
- Local artifact verification from actual file bytes, with path traversal and symlink rejection.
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

## Current limitations — important

- This is a deterministic scheduler core with optional local SQLite persistence, not yet a hosted service or complete distributed worker protocol.
- SQLite is a single-coordinator local store; it is not a shared multi-host database. Worker leases are implemented as primitives but are not yet integrated into provider adapters or remote worker execution.
- Artifact verification checks actual locally staged bytes; it does not fetch remote artifacts or prove provider provenance. A provider adapter must download into a controlled staging root before verification.
- Provider adapters, live quota probes, Kaggle notebook, real failover, Blender execution, FFmpeg execution, and production QC are not implemented or verified.
- A provider marked eligible in a test fixture is not evidence that any real provider currently qualifies.
- No credentials or private assets are included.

Next milestones: durable task store and lease expiry; artifact staging/verification; manual Kaggle proof-of-capability; then provider-specific adapters only after policy and owner-authorization gates.
