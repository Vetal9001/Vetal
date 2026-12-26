# ROBOCOP Worker Protocol — implementation boundary

Status: implemented and CI-tested in draft PR #28.

## Implemented
- Canonical length-prefixed request signing with HMAC-SHA256.
- Worker identity allow-list, fixed method/endpoint, request ID and nonce validation.
- Timestamp skew limit, bounded request body, constant-time signature comparison.
- One-time nonce replay rejection with TTL cleanup.
- Strict JSON schema and a single deterministic allow-listed operation: SHA-256.
- Scheduler-to-worker local bridge: policy selects an eligible worker, the scheduler
  issues a durable lease, the simulator processes each supplied chunk, the bridge
  checkpoints each digest and finalizes only after all chunks complete.
- Heartbeat renewal while processing and resume of pending chunks under the same
  still-valid lease after an interrupted execution.
- Idempotency keys are bound to payload digests; conflicting payload reuse is rejected.
- Adversarial protocol and scheduler integration tests.

## Verified CI evidence
GitHub Actions run 51939883601, job 160587782510, head commit
18a2cb63aa80c4bd712ce5b110aa6ea2bef8141e, conclusion SUCCESS.
The workflow compiled the compute_mesh Python modules and ran **106 tests in 0.560s**.
The passing suite includes protocol tamper/replay/clock/schema checks, scheduler
dispatch, durable lease, chunk checkpointing, interrupted-task resume, provider
policy, persistence, watchdog and integration coverage.

## Explicit non-claims
This is a local deterministic simulator, not a remote worker service. It does not
connect to Hugging Face, Cloudflare, SheepIt, or any other provider. It does not
open a network port, transfer user assets, execute arbitrary code, create GPU
capacity, or prove remote checkpoint/resume on a real provider.

The nonce and idempotency caches are process-memory only. Before real network use,
the protocol requires durable shared replay/idempotency storage, secret rotation and
revocation, authenticated transport, per-worker quotas, audit retention, request
authorization bound to task/lease/chunk, and independent security review. No worker
secret is generated or stored by this change.

No provider activation, remote data transfer, deployment, merge, billing action,
or paid fallback is authorized by this implementation.
