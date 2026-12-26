# FOX ROBOCOP — Open Resource Intelligence

**Revision:** 0.1  
**Date:** 2026-12-26  
**Status:** research inventory / draft implementation  
**Budget:** 0 EUR. No trials, prepaid credits, payment methods, paid fallback, or overage.

## Mission

Discover and verify four distinct resource classes without confusing them:

1. **Remote compute workers** — arbitrary CPU/GPU code execution with a worker lifecycle.
2. **Hosted inference** — a provider runs a model, but does not expose a general-purpose GPU worker.
3. **Public data APIs / datasets** — data retrieval, not compute capacity.
4. **Open-source libraries** — software that still requires hardware supplied elsewhere.

A successful HTTP/API test proves endpoint availability and schema compatibility only. It does not prove a GPU, commercial-use permission, production entitlement, durable capacity, or a zero-cost billing configuration.

## Candidate register

| Candidate | Class | Free capability / constraint | ROBOCOP decision |
|---|---|---|---|
| Hugging Face Spaces ZeroGPU | Shared GPU for Gradio Space functions | Free account quota is 5 GPU minutes/day; quota resets 24h after first GPU use. Free personal accounts in good standing (verified email, account older than 30 days) may host up to 2 ZeroGPU Spaces. Gradio-only compatibility. Not a persistent generic worker. | **BEST GPU EXPERIMENT CANDIDATE**; one short synthetic CUDA attestation at a time. Never use paid credits. |
| Cloudflare Workers AI | Hosted model inference | Workers Free includes 10,000 Neurons/day. On Workers Free, exceeding the free allocation fails; Paid plan charges above the included allocation. Some models require a paid billing method. Cloudflare's model changelog explicitly lists `@cf/zai-org/glm-4.7-flash` among models available on Workers Free. No arbitrary CUDA/Blender worker. | **INFERENCE CANDIDATE**; selected model is documented Free-eligible, but account plan/quota still need owner verification. One-shot synthetic test only. |
| NVIDIA NIM API Catalog | Hosted model inference | NVIDIA Developer Program provides free API access for prototyping; model limits vary. Downloadable NIM containers require user-supplied GPU infrastructure. Production use of downloadable NIM requires NVIDIA AI Enterprise licensing. | **INFERENCE / PROTOTYPE ONLY**; not remote general GPU capacity. |
| Google Colab Free | Interactive notebook compute | GPU availability is dynamic and not guaranteed. Free managed runtimes prohibit distributed-computing workers and remote-control/web-service patterns. | **BLOCKED FOR MESH WORKERS**; may be used only for compliant interactive experiments, not autonomous ROBOCOP workers. |
| Eurostat REST API | Public data API | Free programmatic access to official EU statistics and metadata; REST/JSON-stat and SDMX interfaces. | **APPROVED DATA SOURCE**; public GET smoke test, no credentials. |
| NASA APIs / Images API | Public data API | Public exploration available without authentication; service-specific rate limits apply. API catalogue notes that some legacy endpoints are being retired/replaced. | **APPROVED DATA SOURCE WITH ENDPOINT VERSIONING**; test current Images API, avoid retired endpoints. |
| Hugging Face Hub Datasets API | Dataset catalogue / metadata | Public dataset metadata can be queried without turning the Hub into a compute provider. Dataset terms remain dataset-specific. | **APPROVED DISCOVERY SOURCE**; metadata-only smoke test; license review required before using any dataset. |
| BOINC volunteer projects | Volunteer distributed compute | Project-specific rules; generally research/non-commercial contexts. Not suitable for proprietary or commercial DARK TRACE assets absent explicit project permission. | **BLOCKED FOR DARK TRACE PRODUCTION**; possible separate public-science workloads only after project review. |

## Current source evidence

- Hugging Face ZeroGPU: https://huggingface.co/docs/hub/spaces-zerogpu
- Hugging Face pricing / hardware: https://huggingface.co/pricing
- Cloudflare Workers AI pricing: https://developers.cloudflare.com/workers-ai/platform/pricing/
- Cloudflare Workers Free model eligibility: https://developers.cloudflare.com/changelog/post/2026-07-28-models-require-workers-paid/
- Cloudflare REST API: https://developers.cloudflare.com/workers-ai/get-started/rest-api/
- NVIDIA NIM FAQ: https://docs.api.nvidia.com/nim/docs/product
- NVIDIA NIM run anywhere / licensing: https://docs.api.nvidia.com/nim/docs/run-anywhere
- Google Colab FAQ / restricted activities: https://research.google.com/colaboratory/faq.html
- Eurostat API introduction: https://ec.europa.eu/eurostat/web/user-guides/data-browser/api-data-access/api-introduction
- NASA API catalogue: https://api.nasa.gov/
- NASA Images API: https://images.nasa.gov/docs/images.nasa.gov_api_docs.pdf
- Hugging Face Datasets loading: https://huggingface.co/docs/datasets/loading

## State model

- `DISCOVERED`: source found; no compliance proof.
- `NEEDS_REVIEW`: technical fit exists; account, terms, quota, commercial-use or billing proof incomplete.
- `VERIFIED_FREE`: current plan and billing behavior verified, no payment method required, no overage path, terms permit the exact workload, and a real bounded test passed.
- `BLOCKED`: prohibited workload, payment dependency, unacceptable terms, or unsupported execution model.
- `EXPIRED`: evidence or quota/pricing information is stale and must be rechecked.

No candidate is auto-activated. Every record must retain source URL, checked date, region, account tier, payment-method requirement, quota, reset policy, overage behavior, automation rights, commercial-use rights, data policy, workload class, persistence, and last successful test.

## Live-test policy

- Public data API smoke tests use one bounded GET request per endpoint, no credentials, no retries, strict timeout and response-size caps.
- Provider inference/GPU tests use synthetic public text only, one request, explicit owner approval, and no retry.
- Never send DARK TRACE scripts, private assets, user data, credentials, or proprietary project files to an unapproved provider.
- Cloudflare/NVIDIA inference success must never be reported as proof of GPU device attestation.
- Hugging Face GPU success requires a CUDA workload executed inside the selected ZeroGPU Space; a normal model response is insufficient.
- A smoke test must not silently upgrade a plan, consume prepaid credits, or continue after a free quota is exhausted.

## First implementation milestone

1. Run the public API smoke suite (Eurostat, NASA Images API, Hugging Face dataset metadata).
2. Record HTTP status, latency, schema validation and timestamp; do not retain raw datasets.
3. Then prepare one HF ZeroGPU attestation Space and one Cloudflare Workers AI inference test, each behind separate account/billing gates.
4. Only after a live test passes, add the provider to the candidate registry. Keep the provider disabled until separate owner activation approval.
