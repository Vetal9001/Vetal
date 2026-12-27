# FOX COMPUTE MESH — Core v0.2 / ROBOCOP Intelligence

This package implements a local/test-only scheduler and resource-intelligence core. It does **not** connect to any provider, launch a notebook/VM, create accounts, upload files, or run Blender.

## Included

- Typed provider/task models and explicit task states.
- Fail-closed provider eligibility and zero-cost checks.
- Deterministic provider ranking, bounded retries and provider failover.
- SQLite task persistence, durable audit events, expiring exclusive worker leases, heartbeats, and watchdog reconciliation.
- Local artifact verification from actual file bytes, with path traversal and symlink rejection.
- SheepIt preflight manifest validator and Blender-side asset inventory probe; neither uploads files or contacts SheepIt.
- Adaptive frame chunk planning from supplied worker telemetry.
- **FOX AUTO-BENCH:** robust median throughput ranking from supplied benchmark observations; only fresh samples for explicitly authorized provider IDs are included. Relative score is normalized to 100 for the fastest eligible candidate.
- **FOX QUOTA PREDICTOR:** median positive quota-burn forecast from supplied snapshots; quota resets, stale samples and non-decreasing intervals do not inflate burn estimates.
- **FOX SELF-HEALING:** recurring-failure aggregation and allowlisted remediation suggestions. It never edits files, restarts services, retries jobs, or applies changes.
- **FOX RESOURCE HUNTER:** fail-closed intake screening for candidate metadata. Missing proof of no payment method, permanent free capacity, no overage, automation rights or commercial-use rights blocks a candidate. Passing screening still only produces NEEDS_REVIEW.
- **Unified ROBOCOP control plane:** `RobocopIntelligence` exposes benchmark reports, quota forecasts, candidate screening, watchdog failure aggregation and intelligence-ranked dispatch. Dispatch ranking uses resource-fit score first and same-workload benchmark throughput as a tie-breaker; the scheduler's independent policy gate remains final. If no fresh verified resource fits, ROBOCOP does not dispatch.
- Example provider registry with every provider disabled.

## Run tests

From the `fox-media-pipeline` directory:

```bash
python -m unittest discover -s compute_mesh/tests -v
```

Python 3.11+; standard library only.

## Safety model

A provider is rejected unless it is enabled, already owner-authorized, has reviewed terms, permits workload automation and commercial use, has confirmed free capacity and billing behavior, requires no payment method, uses no trial/promotional credits, cannot create billable overage, supports the requested workload, checkpoints, and artifact export.

Discovery, benchmarking, or screening never grants authorization. All example adapters remain disabled. If no provider passes the checks, the task is blocked. There is no paid fallback.

## Worker heartbeat and failover timing

- Default worker lease TTL: 30 seconds; heartbeat target: at least every 10 seconds.
- Heartbeats renew only a live lease with the exact task ID, lease token, and worker/provider ID. Expired or mismatched leases cannot be revived.
- The coordinator should call `ComputeMesh.reconcile_expired_leases()` every 5 seconds.
- Actual failover requires an independently running, eligible replacement worker. No remote worker protocol is currently connected.

## ROBOCOP watchdog service (local prototype)

Run on a machine with Python 3.11+:

```bash
cd fox-media-pipeline
python -m compute_mesh.service --db ./fox-compute-state.sqlite3 --interval 5 --port 8765
```

The read-only health endpoint binds to `127.0.0.1` only. SIGINT/SIGTERM request graceful stop. This is not an installed always-on daemon; an OS supervisor is needed for automatic process restart. SQLite remains a local single-coordinator store.

## Intelligence contracts and limitations

- AUTO-BENCH consumes benchmark observations supplied by an already-authorized measurement process. It does not launch benchmarks or contact providers. The score is a relative comparison for the same workload, not a universal hardware rating.
- QUOTA PREDICTOR consumes supplied quota snapshots. It does not poll provider APIs, and its forecast is an estimate, not a guaranteed reset/exhaustion time.
- SELF-HEALING emits proposals only. Every proposal requires human/owner review; no automatic code mutation or production remediation occurs. The local watchdog records expired-lease events into this proposal pipeline and exposes proposals on its loopback health response.
- RESOURCE HUNTER screens candidate metadata only. It does not crawl the web, verify live provider terms, create accounts, register providers, or enable them. Current primary-source review and explicit owner authorization remain mandatory.
- No live quota adapter, provider adapter, remote worker, distributed database, production render, or end-to-end remote failover is implemented or verified.
- A provider marked eligible in a test fixture is not evidence that any real provider currently qualifies.
- No credentials or private assets are included.

Provider review: see `docs/FOX_COMPUTE_PROVIDER_REVIEW_2026-12-21.md`. Kaggle is disqualified for commercial production rendering under the reviewed terms and staff guidance. SheepIt remains blocked pending contribution capacity, explicit approval for third-party worker processing, a baked self-contained `.blend`, and a supported integration path.

## Current release gate

Budget: **0 EUR**. Providers requiring payment methods, trial credits, overage exposure, unapproved third-party processing, or unverified terms remain blocked. Keep PR #11 in **DRAFT**. Do not merge, deploy, activate providers, upload private assets, or change billing/access settings without separate owner approval.

## Opt-in inference adapter boundary (offline-tested only)

`provider_adapters.py` contains narrowly scoped Cloudflare Workers AI and Hugging Face ZeroGPU adapters. Both default to disabled and require explicit owner approval, reviewed terms, verified free-tier status, verified absence of a payment method, verified no-overage behavior, public synthetic text, and a one-request ceiling. The adapters have no built-in HTTP client; a host must inject a transport/invoker. Exceptions are sanitized so credentials/provider response details are not echoed.

- Cloudflare uses the documented account-scoped Workers AI route and requires an explicit reviewed free-model allowlist. No model is pre-approved or assumed free.
- Hugging Face requires an exact owner-selected public Space slug and its documented Gradio `api_name`; private Space authentication and generic ZeroGPU endpoints are deliberately unsupported.
- These are inference adapters only, not Blender workers, persistent compute nodes, or pooled GPU capacity.
- Offline tests use fake transports and make no provider requests. Live execution remains blocked until provider-specific account state, Space/model selection, official secret handling, and separate owner approval are established.

## Manual one-shot provider smoke workflow (prepared; not executed)

Workflow: `.github/workflows/robocop-provider-smoke.yml`; runner: `.github/scripts/fox_provider_smoke.py`.

- Manual `workflow_dispatch` only. No push, pull-request, schedule, or automatic trigger.
- Exactly one provider per run, one synthetic public-text request, no retry/resubmission, strict timeouts, 3-minute job ceiling.
- **Hugging Face now requires real CUDA attestation**, not merely an HTTP 200 or Gradio `complete` event. The selected Space must implement `/robocop_gpu_attestation` using the included `providers/hf_zerogpu_attestation_space.py` template. The runner validates `device=cuda`, CUDA availability, GPU name, synchronized GPU runtime <=20 seconds, challenge and checksum. This is a benchmark template only; it is not deployed to Hugging Face.
- Cloudflare uses `@cf/zai-org/glm-4.7-flash` and validates the exact synthetic completion. Its API response confirms hosted model inference, **not the exact GPU device used**; the result is explicitly labeled `GPU_DEVICE_UNATTESTED`.
- Hugging Face requires an exact owner-selected public Space slug, exact `.hf.space` host, and ZeroGPU metadata tag. The workflow pins the API name to `/robocop_gpu_attestation`.
- Credentials are read only from GitHub Actions secrets and are never printed. The workflow emits a compact GitHub Actions summary with sanitized status, latency, and evidence.
- The manual confirmation input must affirm Free-plan/no-billing/no-overage status. This is an owner assertion; the workflow cannot independently inspect account billing settings.
- Required repository secrets: `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, and `HF_TOKEN`. Add only through GitHub repository Settings → Secrets and variables → Actions; never paste credentials into chat or commit them.
- No live provider request, quota consumption, provider activation, merge, or deployment has occurred. GitHub connector access available to this session does not include adding repository secrets or dispatching a workflow.

