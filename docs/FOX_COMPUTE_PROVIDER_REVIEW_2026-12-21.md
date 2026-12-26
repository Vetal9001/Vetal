# FOX COMPUTE MESH — Provider Review (2026-12-21)

## Executive decision

Do not connect Kaggle as a DARK TRACE production render worker. The current Kaggle Terms of Use describe use as internal, personal, non-commercial. A recent Kaggle staff product update also says non-data-science compute workloads, including image-generation services and compute farming, are not an appropriate use of Kaggle's no-cost compute and may be stopped or lead to account action.

Sources:
- https://www.kaggle.com/terms
- https://www.kaggle.com/product-feedback/766456
- https://www.kaggle.com/docs/notebooks
- https://www.kaggle.com/docs/efficient-gpu-usage

The notebook hardware and quotas are therefore irrelevant to this commercial production workload. No Kaggle runner will be built or activated for Blender rendering.

## New candidate: RenderBoost

Official pages advertise up to 22 free Render Hours, no credit card, no subscription, a three-frame free preview, and support for Blender 3.0–5.2 using Cycles or EEVEE. The FAQ says animation jobs can be uploaded as a self-contained .blend or ZIP and results can be downloaded as a ZIP and optionally MP4. Free hours are a one-time balance, not a recurring monthly allocation.

Sources:
- https://renderboost.io/
- https://renderboost.io/faq
- https://renderboost.io/de/terms

### Conditions and blockers

1. **Commercial use is not explicit enough.** The published terms permit upload and rendering of supported Blender projects, say the customer retains 100% of IP, and grant RenderBoost a limited processing license. They do not explicitly confirm commercial client work or monetized social-media production. Obtain written confirmation before using it for DARK TRACE.
2. **No supported automation API found.** Public materials describe browser upload, dashboard progress, and email completion notification. No public, supported render-job API, MCP tool, or documented automation contract was found. Do not reverse-engineer private endpoints or store credentials in the repository.
3. **Free allowance is finite.** Up to 22 Render Hours is a one-time free balance. After it is exhausted, rendering requires paid top-ups or a paid monthly plan. No paid fallback is allowed.
4. **No account or upload performed.** No account was created, no terms accepted, and no project file uploaded. Provider remains disabled pending owner-approved account setup, written commercial-use confirmation, and supported automation path.

RenderBoost is a promising manual test candidate, not an approved autonomous production provider.

## New candidate: ParalonCloud Blender beta

Official Blender documentation currently describes a beta with three free renders per day per account and no credit card. It accepts one packed .blend up to 100 MB and renders one still frame per job, up to 8K, on Blender 4.5.5 LTS. Animation frame ranges, a render API, and MCP render tools are described as planned/not yet live.

Sources:
- https://paraloncloud.com/render
- https://paraloncloud.com/render/blender
- https://paraloncloud.com/terms
- https://paraloncloud.com/resources/blender-render-on-gpus-serving-ai-inference

### Conditions and blockers

1. **Not an animation farm yet.** One frame per job means a four-second 60 FPS shot would require 240 separate jobs; current three-render daily allowance is inadequate for a sequence.
2. **Automation is not live.** The public render API and MCP render tools are explicitly described as future work. The currently documented provider API manages hardware nodes, not customer render jobs.
3. **Third-party compute and confidentiality.** Terms say compute instances run on independent third-party provider hardware and do not guarantee confidentiality, integrity, or availability of data stored on rented instances. The render product states that uploaded projects are processed for rendering, but owner approval is still required before transferring project files.
4. **Commercial use not explicitly resolved.** The published terms do not clearly state whether this specific free beta supports commercial client work or monetized content production. Obtain written clarification before production use.
5. **No account or upload performed.** No account was created, no terms accepted, and no project file uploaded. Keep disabled. A disposable public synthetic-scene test may be considered only after explicit owner approval.

ParalonCloud is a useful future candidate for isolated single-frame benchmarks, not a production worker today.

## SheepIt — best product-fit candidate, still blocked

SheepIt is a free community-powered Blender render farm. Its FAQ states that frames are distributed to community worker machines, projects spend points when other machines render frames, and points are earned by contributing one's own compute. A project may be soft-paused when its point balance becomes sufficiently negative. The service states that the project owner retains rights in rendered images when they own the source assets and comply with applicable rights.

Sources:
- https://client.sheepit-renderfarm.com/faq
- https://client.sheepit-renderfarm.com/index.php/termsofuse
- https://client.sheepit-renderfarm.com/getstarted

### Conditions and blockers

1. **Not a zero-effort unlimited GPU pool.** Its point economy expects reciprocal compute contribution. The owner currently has an iPhone-only setup and no authorized worker computer; no contribution capacity is available. Do not assume a usable starting balance or sustainable free rendering until verified from the account.
2. **Third-party processing.** Project files and frames are distributed to community computers. This is not suitable for confidential/private assets by default. Keep SheepIt blocked for private NOCT source files, unreleased character assets, and confidential project material until the owner explicitly approves the exact data transfer and accepts the exposure.
3. **No arbitrary owner scripts.** SheepIt FAQ says its worker embeds its own single-frame Blender script and does not allow the project owner to run their own script. The current FOX Blender bootstrap generates a scene procedurally via `blender_scene.py`; that generation step cannot simply be uploaded as a farm script. A self-contained, baked `.blend` must be created first, with external assets packed and supported render settings.
4. **No direct adapter yet.** Public documentation reviewed does not establish a supported, stable API for automated upload, project control, and artifact download. Do not reverse-engineer private endpoints or store account credentials in the repository.
5. **Compatibility preflight required.** Test the exact Blender version, EEVEE/Cycles mode, frame splitting, compositing, output format, packed assets, and color management on a disposable non-confidential scene first.

SheepIt remains a candidate, not an approved/active provider.

## CPU packaging route: GitHub Actions

GitHub documents standard hosted runners as free and unlimited for public repositories. A standard Ubuntu runner provides 4 CPUs, 16 GB RAM, and 14 GB SSD; it has no GPU. Artifact storage remains quota-limited (GitHub Free currently lists 500 MB), and larger runners are billable.

Sources:
- https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- https://docs.github.com/en/actions/concepts/billing-and-usage
- https://docs.github.com/en/actions/reference/limits

A new draft workflow in the FOX Blender module installs the Ubuntu-packaged Blender, builds a self-contained .blend in package-only mode, verifies the saved scene's camera, 1080x1920 resolution, 60 FPS, and 240-frame duration, then uploads a short-lived artifact. It does not render frames, use a GPU, upload to a third-party render service, or require provider credentials. Workflow execution and artifact creation remain unverified until the workflow is actually run successfully.

This is a useful CPU preparation stage, not a render farm.

## Other providers

- **Google Colab Free:** not approved as a mesh worker or unattended production renderer. The official FAQ prohibits distributed-computing workers on free managed runtimes and says content-generation workflows that bypass the notebook UI may be terminated. Resources are dynamic and not guaranteed. A manual interactive code experiment is a different use case, but it does not solve the autonomous production requirement.
  - https://research.google.com/colaboratory/faq.html
- **Oracle Cloud Always Free:** possible CPU coordinator candidate, not a free GPU render endpoint. Billing and resource availability must be verified; do not attach paid resources or use promotional credits.
  - https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- **NVIDIA Brev:** cloud environment management does not guarantee free underlying GPU capacity. No activation.
  - https://brev.nvidia.com/

## Required provider onboarding gate

A provider cannot become active until all are confirmed:
- explicit owner-authorized account/integration;
- current terms permit this workload and commercial use;
- no payment method, trial credit, promotional credit, auto-upgrade, or billable overage;
- free capacity is confirmed for the actual task;
- workload and Blender version are compatible;
- checkpoint and artifact export are supported;
- private data transfer is separately approved if the provider distributes files to third-party machines;
- a disposable benchmark passes and results are reproducible.

If any item is unknown, the provider remains blocked. No paid fallback exists.

### NVIDIA NIM — remote inference candidate, not general GPU compute

NVIDIA Developer Program members can use NVIDIA-hosted NIM API endpoints accelerated by DGX Cloud for development, testing, research, and prototyping. Model-specific request limits vary and must be checked in the API Catalog. NVIDIA's NIM FAQ explicitly distinguishes this from production use, which requires an NVIDIA AI Enterprise license. Downloadable NIM containers may be used for development/testing on up to 16 GPUs, but the GPU infrastructure must be supplied by the user or a cloud provider; the software entitlement does not provide free cloud GPU machines.

**ROBOCOP classification:** potential third hosted-inference adapter for synthetic prompts and model evaluation only. It is not a Blender worker, persistent GPU node, arbitrary CUDA job runner, or guaranteed unlimited compute pool. Do not treat free API access as a permanent quota or production entitlement. No NVIDIA account was connected, no API key was created, and no request was sent.

Sources:
- https://docs.api.nvidia.com/nim/docs/product
- https://docs.api.nvidia.com/nim/docs/run-anywhere
- https://developer.nvidia.com/nim
- https://docs.nvidia.com/dgx-cloud/lepton/get-started/index.html
