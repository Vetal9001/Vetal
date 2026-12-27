# ROBOCOP — Live Provider Test Plan (2026-12-26)

Status: PUBLIC DATA API SMOKE VERIFIED; live provider inference/GPU tests remain blocked pending account-side setup. No credentials used, no account changes, no provider inference calls, no assets uploaded.
Budget: EUR 0. Provider activation: NOT AUTHORIZED. Production use: NOT AUTHORIZED.

## 1. Confirmed account tiers

- Hugging Face: owner reports Free.
- Cloudflare: owner reports Workers Free.

## 2. Provider capability boundaries

### Hugging Face ZeroGPU
- Free-account daily ZeroGPU quota is 5 GPU minutes; quota resets 24 hours after first GPU use.
- Existing ZeroGPU Spaces can be used for free. Free personal accounts in good standing (verified email and account older than 30 days) may host up to two ZeroGPU Spaces.
- ZeroGPU is a dynamic GPU allocation mechanism for Spaces, not a general-purpose remote worker API. It is Gradio-SDK based; GPU work must be inside `@spaces.GPU` functions.
- Suitable test: one short, public/synthetic AI-inference request against an owner-controlled test Space, if/when explicitly approved and a supported endpoint is available.
- Not suitable: arbitrary Blender rendering, unrestricted shell jobs, durable background workers, private NOCT assets, or claims of persistent GPU capacity.
- Hard test cap: one invocation, target <= 20 seconds effective GPU time; stop after first quota/queue/auth error. Never attempt to consume the full daily quota.

Official documentation: https://huggingface.co/docs/hub/spaces-zerogpu

### Cloudflare Workers AI
- Workers Free includes 10,000 Neurons per UTC day at no charge. When the Free allocation is exceeded, further operations fail; there is no Free-plan paid overage. Workers Paid charges for usage above the free allocation.
- Some models require a paid billing method / Workers Paid. Those models are excluded, even if they appear in the model catalog.
- Workers AI is serverless model inference, not a general-purpose Blender/GPU worker or persistent VM.
- Suitable test: one small text-inference request using a model whose current model page explicitly permits Workers Free.
- Not suitable: arbitrary Blender rendering, persistent worker heartbeat, long-running background execution, or private asset processing.
- Hard test cap: one request, stop after first billing/plan/limit error. Never upgrade plan or add credits.

Official documentation:
- https://developers.cloudflare.com/workers-ai/platform/pricing/
- https://developers.cloudflare.com/workers-ai/platform/limits/
- https://developers.cloudflare.com/workers-ai/models/

## 3. Correct ROBOCOP architecture

Treat these as two separate AI-inference adapters, not two interchangeable compute workers:
- `huggingface_zerogpu_inference`: short-lived Space invocation, quota-aware, best-effort.
- `cloudflare_workers_ai_inference`: serverless inference, daily Neuron budget.

Do not advertise either as a Blender render node. Do not combine their GPU memory or represent them as one GPU pool. Cross-provider failover is valid only for a task with a common request/response contract and only after both adapters independently pass owner, terms, billing, automation, data-classification, quota and artifact checks.

## 4. Test sequence

### Gate A — static validation (no network, no credentials)
- Validate adapter schemas and provider registry.
- Verify Free plan policy rejects any model marked paid-only.
- Verify missing/unknown billing mode, quota, terms, automation permission, or commercial permission blocks dispatch.
- Verify credentials are read only from process environment / platform secret store and never logged or serialized.
- Verify request payloads contain synthetic public text only; reject file paths, binary assets, and private-data classifications.
- Verify retry policy is bounded; no automatic retry after quota, billing, auth, or terms errors.

### Gate B — connectivity preflight (read-only)
- Hugging Face: confirm the chosen Space is public/owner-controlled, ZeroGPU hardware is configured, Gradio API contract is documented, and no secret is needed in logs.
- Cloudflare: verify account plan is Free and the chosen model is Free-eligible. Do not deploy a Worker or change account settings during preflight.
- If the required metadata cannot be verified through supported official interfaces, mark provider BLOCKED_UNKNOWN; do not infer availability.

### Gate C — single-request smoke test (requires separate owner authorization)
- Use only a disposable synthetic prompt such as: "Return exactly: ROBOCOP_PROVIDER_TEST_OK".
- One request per provider; no concurrency, no file upload, no retry loop, no automatic fallback.
- Record provider/model identifier, UTC timestamp, latency, HTTP/result status, quota before/after if officially exposed, and output hash. Never record tokens or full account identifiers.
- Immediately stop on any indication of payment method requirement, paid plan, prepaid credits, overage, unexpected charge, policy restriction, or unavailable quota.
- Do not use any generated result in production.

### Gate D — bounded failover test (requires separate owner authorization)
- Only after both Gate C tests pass and both providers have a matching inference contract.
- Simulate provider A returning a transient availability error using a local test double first.
- Then perform at most one live primary request and one live secondary request, each within its own quota and no-retry budget.
- Verify idempotency, output validation, audit events, and no repeated paid/billable request.
- Do not call a live provider to simulate a crash; local fault injection is sufficient.

## 5. Required implementation before any live request

- Separate provider adapters with strict allowlisted model IDs.
- Provider-specific free-plan capability checks and a denylist for paid-only models.
- Quota snapshot interface with UNKNOWN treated as BLOCKED.
- Per-provider daily request ceiling and circuit breaker.
- Secret redaction in logs, errors, traces and audit events.
- Explicit task data classification; public synthetic payload only.
- No generic URL fetcher, private API reverse engineering, account creation, plan upgrade, billing mutation, or upload workflow.
- Default configuration remains disabled. No auto-enable after discovery.

## 6. Current blockers

1. No Cloudflare account connector is available to this session; account billing state and tokens cannot be read. Public Hugging Face ZeroGPU Space metadata can be checked without a token.
2. No live adapter exists in the current ROBOCOP branch; current scheduler is local and provider-agnostic only.
3. Hugging Face test requires a supported Space endpoint. A generic ZeroGPU quota does not itself provide a callable worker.
4. Cloudflare test requires a Free-eligible model and an account-scoped API credential supplied through an approved secret mechanism. GitHub Actions secret write access is unavailable to this session.
5. The public documentation does not by itself establish the account's live quota, current model eligibility, or owner-specific billing state.

## 7. Owner action required for live execution

No action is required for static design and local CI tests.

Before any live request, owner must explicitly approve:
- the exact Hugging Face Space / Cloudflare model to be called;
- one synthetic public-text request per provider;
- the official credential handoff mechanism (never paste secrets into chat);
- the maximum request count and quota cap.

Until then: adapters disabled, no provider calls, no account changes, no deployment, no production access.

## 8. Evidence corrections applied in PR #11

- Hugging Face smoke no longer treats a successful queue submission or Gradio completion event as GPU proof. It requires the exact `/robocop_gpu_attestation` contract and validates CUDA device, GPU name, synchronized CUDA workload duration (maximum 20 seconds), challenge, and checksum.
- Added an owner-deployable ZeroGPU Space template at `fox-media-pipeline/compute_mesh/providers/hf_zerogpu_attestation_space.py`. It is source only; it has not been uploaded or deployed.
- Cloudflare smoke now validates the exact expected model completion instead of merely checking that a result object exists. Cloudflare's response does not expose per-request GPU device telemetry, so a pass is labeled hosted inference confirmed / GPU device unattested.
- The smoke runner writes a compact sanitized GitHub Actions job summary. No raw provider response, credential, or full account identifier is included.
- Offline contract tests cover CUDA attestation rejection cases and Gradio completion parsing.
- These changes improve evidence quality but do not themselves establish live provider availability, account billing state, free quota, or successful remote execution. Gate C remains blocked until the owner selects the existing HF Space, provides the exact approved secret configuration through GitHub's official UI, and separately authorizes one request per provider.


## 9. Public data API smoke — executed

**Run:** https://github.com/Vetal9001/Vetal/actions/runs/51866038842  
**Commit:** `5dac7ee9eb4381cdd91209fa79bee40a696619c2`  
**Result:** **3/3 PASS**, job completed successfully on GitHub-hosted runner. One bounded unauthenticated GET per endpoint; no retries, secrets, account changes, or private payloads.

| Source | HTTP | Latency | Response | Validation |
|---|---:|---:|---:|---|
| Eurostat statistics API (CZ GDP dataset) | 200 | 854 ms | 2,931 bytes | JSON-stat structure |
| NASA Images API (Apollo 11 image search) | 200 | 172 ms | 1,621 bytes | `collection.items` structure |
| Hugging Face public datasets catalogue | 200 | 95 ms | 1,257 bytes | Dataset-list structure |

These measurements are a single-run availability snapshot, not an SLA, throughput benchmark, data-license approval, or compute-capacity test. No dataset content was persisted; only response size, latency, HTTP status, and schema pass/fail were reported.


## 10. Reduced owner setup friction

- Hugging Face smoke now requires a **public** owner-controlled ZeroGPU Space and exact Space slug/host. A Hugging Face token is optional for public Space metadata and invocation; private Spaces are deliberately rejected by the runner. This avoids collecting an unnecessary token.
- The owner still must create/deploy the Space once from the included template, because this session has no Hugging Face write connector and cannot deploy it.
- Cloudflare still requires `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` in GitHub Actions Secrets. The connected GitHub integration can read repository files and workflow results but cannot write repository secrets or dispatch the provider workflow.
- Public data API smoke run is separate from the provider smoke workflow and does not authorize or consume HF GPU minutes / Cloudflare Neurons.


## 11. Current verification after public-HF smoke hardening

- Public ZeroGPU runner now accepts unauthenticated access only for a Space whose Hub metadata explicitly reports `private=false`; optional HF token support remains available but is not required for public Spaces.
- Current public API workflow run: https://github.com/Vetal9001/Vetal/actions/runs/51866184728 — **SUCCESS**.
- In the same run: Python syntax validation PASS; **8/8** offline provider contract tests PASS; public API checks **3/3 PASS** (Eurostat, NASA Images API, Hugging Face datasets).
- Compute Mesh core workflow after provider-runner changes: **84 tests PASS**; Blender wrapper workflow: SUCCESS.
- Cloudflare's official model changelog lists `@cf/zai-org/glm-4.7-flash` as available on Workers Free. This validates model eligibility in general, not this account's live plan/quota/billing state: https://developers.cloudflare.com/changelog/post/2026-07-28-models-require-workers-paid/
