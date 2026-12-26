# ROBOCOP Worker Protocol — implementation boundary

Status: implemented locally in this branch; CI and independent review pending.

## Included
- Canonical length-prefixed request signing with HMAC-SHA256.
- Worker identity allow-list, fixed method/endpoint, request ID and nonce validation.
- Timestamp skew limit, bounded request body, constant-time signature comparison.
- One-time nonce replay rejection with TTL cleanup.
- Strict JSON schema and a single deterministic allow-listed operation: SHA-256.
- Local simulator with idempotent result handling per worker/request ID.
- Adversarial tests for tampering, replay, stale timestamps, unknown identities,
  endpoint confusion, schema injection, malformed base64 and size limits.

## Explicit non-claims
This is not a remote worker service and does not connect to Hugging Face,
Cloudflare, SheepIt, or any other provider. It does not open a network port,
transfer user assets, execute arbitrary code, create GPU capacity, or prove remote
checkpoint/resume. The simulator is local and deterministic.

The nonce cache and idempotency result cache are process-memory only. Before a
real network deployment, the protocol requires durable shared replay/idempotency
storage, secret rotation/revocation, authenticated transport, per-worker quotas,
audit retention, request authorization bound to task/lease/chunk, and independent
security review. No worker secret is generated or stored by this change.

Test command:
cd fox-media-pipeline && python -m unittest discover -s compute_mesh/tests -v

No provider activation, remote data transfer, deployment, merge, billing action,
or paid fallback is authorized by this implementation.
