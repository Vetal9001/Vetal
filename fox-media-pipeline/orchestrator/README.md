# FOX PRODUCTION ORCHESTRATOR — Core v0.1

This is an implemented **durable task-state core**, not yet a distributed worker fleet or a connected AI-agent runtime.

## Included
- SQLite-backed job/task registry with WAL.
- DAG dependency validation (including cycle rejection).
- Explicit adapter names and JSON payloads.
- Task claims, bounded retries, worker leases, checkpoint persistence and expired-lease recovery.
- Append-only event history for job/task transitions.

## Deliberate boundaries
- The core does not execute arbitrary shell commands or load arbitrary Python modules.
- Adapters must be explicitly registered in a future worker host and independently reviewed.
- No publication, deployment, paid fallback, credentials, data deletion or external uploads.
- A checkpoint is a resume pointer/metadata. Adapter-specific durable artifacts must be stored separately and referenced by immutable URI + SHA-256.
- SQLite is suitable for a single coordinator prototype, not a multi-host production queue. Multi-host operation requires a tested transactional database/queue and locking model.

## Minimal use
```python
from orchestrator.core import Store
s = Store("fox-orchestrator.sqlite3")
job = s.create_job("FM-007", "A", [
  {"name":"research", "adapter":"research"},
  {"name":"storyboard", "adapter":"storyboard", "depends_on":["research"]},
  {"name":"blender_shot", "adapter":"blender", "depends_on":["storyboard"]},
  {"name":"visual_finish", "adapter":"visual_finish", "depends_on":["blender_shot"]},
  {"name":"composite", "adapter":"compositor", "depends_on":["visual_finish"]},
  {"name":"qc", "adapter":"qc", "depends_on":["composite"]}
])
for task in s.ready(job):
    print(task["name"], task["adapter"], task["task_id"])
```

The host claims a task, runs only its registered adapter, writes checkpoints as work progresses, then completes or fails it. A restarted host calls `recover_expired(job_id)`; the adapter resumes from its last checkpoint rather than restarting completed upstream tasks.

## State model
`PENDING → RUNNING → SUCCEEDED`; retryable failure returns to `FAILED` while attempts remain; exhausted or non-retryable work becomes `BLOCKED`. Dependants are not claimable until all prerequisites are `SUCCEEDED`.
