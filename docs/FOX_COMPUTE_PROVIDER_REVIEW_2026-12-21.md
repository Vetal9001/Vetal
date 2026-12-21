# FOX COMPUTE MESH — Provider Review (2026-12-21)

## Executive decision

Do not connect Kaggle as a DARK TRACE production render worker. The current Kaggle Terms of Use describe use as internal, personal, non-commercial. A recent Kaggle staff product update also says non-data-science compute workloads, including image-generation services and compute farming, are not an appropriate use of Kaggle's no-cost compute and may be stopped or lead to account action.

Sources:
- https://www.kaggle.com/terms
- https://www.kaggle.com/product-feedback/766456
- https://www.kaggle.com/docs/notebooks
- https://www.kaggle.com/docs/efficient-gpu-usage

The notebook hardware and quotas are therefore irrelevant to this commercial production workload. No Kaggle runner will be built or activated for Blender rendering.

## Best product-fit candidate: SheepIt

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

SheepIt is therefore registered as a candidate, not an approved/active provider.

## Other providers

- **Google Colab Free:** not approved as a mesh worker or unattended production renderer. The official FAQ prohibits distributed-computing workers on free managed runtimes and says content-generation workflows that bypass the notebook UI may be terminated. Resources are dynamic and not guaranteed. A manual interactive code experiment is a different use case, but it does not solve the autonomous production requirement.
  - https://research.google.com/colaboratory/faq.html
- **Oracle Cloud Always Free:** possible CPU coordinator candidate, not a free GPU render endpoint. Billing and resource availability must be verified; do not attach paid resources or use promotional credits.
  - https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- **GitHub Actions:** retained for CI and lightweight repository validation only, not as a general compute farm.
  - https://docs.github.com/en/actions/reference/runners/github-hosted-runners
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
