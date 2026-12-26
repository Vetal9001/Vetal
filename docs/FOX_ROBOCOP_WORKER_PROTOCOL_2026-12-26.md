# ROBOCOP Worker Protocol — implementation boundary

Status: implemented in PR #28; GitHub Actions CI passed on the PR merge ref.

## Included
- Canonical length-prefixed request signing with HMAC-SHA256.
- Worker identity allow-list, fixed method/endpoint, request ID and nonce validation.
- Timestamp skew limit, bounded request body, constant-time signature comparison.
- One-time nonce replay rejection with TTL cleanup.
- Strict JSON schema and a single deterministic allow-listed operation: SHA-256.
- Local scheduler-to-worker bridge: scheduler policy selects the provider, issues a
  durable lease, the simulator computes each supplied chunk digest, and the scheduler
  checkpoints results and finalizes only after all chunks complete.
- Idempotency keys are bound to payload digests; conflicting payload reuse is rejected.
- Adversarial protocol and scheduler integration tests.

## Verified CI evidence
GitHub Actions run 51939659991, job 160587074205, conclusion SUCCESS.
The test job ran 100 tests in 0.455 seconds, including the 12 worker-protocol tests
and the scheduler/policy, persistence, provider-adapter, watchdog and integration tests.
The run compiled all compute_mesh Python modules before executing the suite.

## Explicit non-claims
This is not a remote worker service and does not connect to Hugging Face,
Cloudflare, SheepIt, or any other provider. It does not open a network port,
transfer user assets, execute arbitrary code, create GPU capacity, or prove remote
checkpoint/resume. The simulator is local and deterministic.

The nonce and idempotency caches are process-memory only. Before real network use,
the protocol requires durable shared replay/idempotency storage, secret rotation and
revocation, authenticated transport, per-worker quotas, audit retention, request
authorization bound to task/lease/chunk, and independent security review. No worker
secret is generated or stored by this change.

No provider activation, remote data transfer, deployment, merge, billing action,
or paid fallback is authorized by this implementation.
