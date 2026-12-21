# FOX COMPUTE MESH — Architecture Blueprint

**Status:** proposed implementation blueprint  
**Date:** 2026-12-21  
**Budget:** hard zero EUR; no paid resources, trials, credits, auto-renewals, or chargeable fallback.

## 1. Mission

FOX COMPUTE MESH is a provider-agnostic scheduler for compliant, free compute capacity. It discovers candidate providers, evaluates current capabilities and policy constraints, schedules work, checkpoints progress, and retries unfinished work on another eligible provider when capacity disappears.

It is not a mechanism to evade quotas, account limits, session limits, or provider acceptable-use rules. A provider is ineligible if the proposed automation or workload is not permitted by its current terms.

## 2. Autonomy boundary

The system may autonomously maintain a catalog of documented provider capabilities; run permitted non-invasive availability checks; rank already-authorized providers; dispatch, checkpoint, retry, and fail over tasks within the approved zero-cost envelope; and pause when policy, identity, quota, or cost state is uncertain.

It must NOT autonomously create accounts, projects, workspaces, GPU instances, paid resources, trials, or subscriptions; accept terms; change billing settings; add payment methods; create or rotate credentials; bypass queues, quotas, session limits, captchas, or interactive-use requirements; upload private media to a new provider; deploy production infrastructure; merge code; or publish content.

Discovery does not imply activation. Provider onboarding requiring account linking, credentials, terms acceptance, or private-data transfer requires owner approval.

## 3. Architecture

1. **Compute Manager:** policy engine, scheduler, task state machine, provider selection.
2. **Provider Registry:** versioned capabilities, terms-review date, free-tier constraints, region, GPU/CPU/RAM/storage, session model, automation permission, persistence, artifact egress.
3. **Provider Adapters:** isolated integrations with a common interface; disabled until reviewed and authorized.
4. **Task Queue:** priorities, idempotency keys, dependencies, retry budget, deadlines.
5. **Checkpoint Store:** durable task manifests and completed frame/chunk artifacts.
6. **Benchmark Lab:** standardized scene and codec tests with measured performance and failure rates.
7. **Artifact Verifier:** hashes, frame counts, dimensions, FPS, missing/corrupt frame detection.
8. **Cost Guard:** deny-by-default billing policy; blocks any uncertain or chargeable path.
9. **Quality Gate:** technical QC before handoff to FOX Production Line.
10. **Audit Log:** discovery, eligibility, scheduling, retries, provider failures, and decisions.

## 4. Provider eligibility and failover

A provider may receive a task only when free usage is documented and sufficient; workload, automation, and commercial use are permitted; access is already authorized; no payment method, trial credit, paid fallback, or billable overage is required; runtime, architecture, GPU/driver, storage, and artifact export are compatible; data classification is allowed; and the session can accommodate safe checkpoint intervals.

Failover sequence:
1. Detect terminal or recoverable failure.
2. Expire the worker lease; reconcile artifacts before assuming the task failed.
3. Verify and checksum completed chunks.
4. Requeue only missing chunks using the same idempotency keys.
5. Re-evaluate provider eligibility at dispatch time.
6. Select the highest-ranked eligible provider; if none exists, pause and notify the owner.

Never silently switch to a paid service. If free capacity is exhausted, pause the queue.

## 5. Task manifest and states

Each task records task ID and idempotency key; project, asset, and source revision hashes; workload type; immutable input/config references; output contract; chunk/frame ranges and checkpoints; priority, timeout, retry limit, resource requirements; provider eligibility and data classification; quality profile; worker lease; timestamps; and audit events.

States: QUEUED, ELIGIBILITY_CHECK, READY, RUNNING, CHECKPOINTED, RETRYABLE_FAILURE, VERIFYING, SUCCEEDED, BLOCKED_POLICY, BLOCKED_COST, FAILED_FINAL, CANCELLED.

## 6. Workload routing

- **Blender EEVEE:** GPU only after headless display/driver compatibility is demonstrated; otherwise benchmark CPU or pause.
- **Blender Cycles:** GPU only with verified device/driver support; CPU fallback only if measured time is acceptable.
- **Python orchestration, scene preparation, unit tests:** CPU.
- **FFmpeg encoding:** benchmark CPU and hardware encoders independently; verify codec/profile and output quality.
- **AI inference/generation:** separate model-specific adapters; a general GPU notebook is not a guaranteed inference endpoint.
- **GitHub Actions:** CI/tests and lightweight validation, not an assumed free GPU renderer.

No provider is production-ready based on marketing claims alone. A benchmark and policy review are mandatory.

## 7. Initial provider evaluation queue

| Provider | Candidate role | Initial status | Important constraint |
|---|---|---|---|
| SheepIt | Blender frame rendering | Candidate; disabled | Community worker machines, point balance earned by contributing compute, third-party project processing, self-contained .blend required; owner approval and compatibility preflight required |
| Kaggle Notebooks | None for DARK TRACE production | Disqualified for commercial production | Current terms describe personal non-commercial use; recent Kaggle staff guidance says image-generation services and compute farming are not appropriate for free compute |
| Google Colab Free | No unattended production role | Restricted candidate | Dynamic availability and restrictions; commercial workload and exact use must be reviewed before any use |
| Hugging Face Spaces | Hosted model/demo workloads | Workload-specific candidate | Hardware may be limited or paid; public Space does not imply free GPU |
| Lightning AI | Notebook/compute experiments | Unverified candidate | Verify current free allowance, session rules, and billing safeguards |
| Oracle Cloud Always Free | CPU coordinator or CPU fallback | Candidate | No GPU assumption; ARM compatibility and regional capacity must be tested |
| GitHub Actions | CI, tests, packaging | Suitable for lightweight CI | No GPU assumption; not a rendering farm |
| NVIDIA Brev | Cloud environment management | Not a free compute provider | Underlying cloud GPU instances may be billable; never enable as fallback without explicit owner approval |

This list does not claim that every service currently offers usable free compute. Re-check official terms, quotas, regions, commercial-use conditions, and billing behavior before activation. Free trials and introductory credits do not qualify as zero-cost capacity.

## 8. Benchmark protocol

Run a small reproducible archive/evidence-room scene before production workloads. Verify Blender version/build, headless startup, render engine availability, CPU/GPU model, memory, driver, runtime, session constraints, output count, dimensions, frame timing, visual consistency, checksums, cold-start/render/upload/download time, and repeatability.

Label each result PASS, LIMITED, or FAIL with evidence. The first scene must not invent or lock the final NOCT model, rig, or prop choreography.

## 9. Reliability and data integrity

Split render jobs into deterministic frame ranges. Write outputs to temporary paths and mark chunks complete only after verification. Store SHA-256 manifests. A file-exists check is not proof of a valid render. Reconcile output before retrying to prevent duplicate work. Use bounded retries and backoff. Preserve logs without secrets. Do not upload private references without explicit authorization. Missing evidence is UNKNOWN, never PASS.

## 10. Zero-cost enforcement

The cost guard is deny-by-default. Allow only explicitly approved free-tier routes; reject paid plans, trials, promotional credits, billable overages, and automatic upgrades; reject unclear billing behavior; never attach payment methods or modify billing settings; stop dispatch when quota or cost status cannot be verified; log every blocked task.

A free-tier label alone is insufficient. The exact selected resource and workload must be verified as non-billable.

## 11. Implementation sequence

1. Provider policy registry and task manifest schema.
2. Local/test-only scheduler and deterministic failover simulation.
3. Checkpoint and artifact verification.
4. Cost Guard and policy tests.
5. Provider-specific review; Kaggle is excluded from commercial production rendering. SheepIt compatibility preflight is prepared, but it remains blocked until point economy, third-party processing, project packaging, and integration constraints are resolved.
6. Add provider adapters only after current terms and technical compatibility are verified.
7. Benchmark Blender EEVEE/Cycles and FFmpeg independently on a permitted environment.
8. Production integration only after end-to-end render, artifact verification, and owner review.

## 12. Acceptance criteria

- Provider outage resumes only missing chunks on another eligible provider.
- No task dispatches when cost/policy state is unknown.
- No paid/trial/credit route can be selected.
- Provider adapters cannot create accounts or change billing/access settings.
- All dispatch and failover decisions are auditable.
- Tests cover eligibility, cost denial, third-party processing/data scope, durable state restoration, lease expiry, artifact integrity, retry exhaustion, and SheepIt preflight.
- Actual Blender rendering remains UNVERIFIED until a real render is produced and inspected.
- Production readiness requires real end-to-end render and technical/editorial QC; unit tests are not render evidence.

## 13. Current limitations

This blueprint is not an implemented autonomous service. No provider is connected or authorized by this document. The existing Blender bootstrap PR remains separate and unmerged. Implemented in the current draft PR: local scheduler core, optional SQLite persistence, durable audit events, exclusive worker leases integrated into stateful dispatch, stale-worker checkpoint rejection, artifact verification, provider policy gates, and SheepIt preflight. CI verifies code and unit tests only. No provider is connected. Kaggle is disqualified for the production use case. SheepIt remains a candidate and requires a baked self-contained .blend, contribution capacity, explicit owner approval for third-party processing, and a supported integration path. Actual Blender rendering remains UNVERIFIED.
