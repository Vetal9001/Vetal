# FOX MEDIA Integrated Architecture v1
**Status:** proposal / implementation demonstration  
**Date:** 2026-12-27  
**Base:** master at 362b0966ae94256a8b1a473db20e06560722f1c7  
**Scope:** documentation and contracts only. No production code is switched, no PR is merged, no deployment, publication, paid resource, or data deletion.

## 1. Decision
Adopt a staged **D → C** approach:
1. D — consolidate source-of-truth, inventory, identifiers, versioning, and release evidence.
2. C — connect research/editorial, 2D INK, 3D Blender/NOCT, audio, compositing, QC, and owner release gate through explicit contracts.

Do not replace working components until a parity test proves the replacement is better. Do not treat a branch, prototype, successful CI run, or generated MP4 as an approved release.

## 2. System boundaries
### Control plane
- Project policy, owner approvals, resource limits, task state, branch/PR governance.
- FOX CONTROL audits evidence; Claude may coordinate work but cannot override owner gates.
- WATCHDOG observes state; it does not silently merge, deploy, publish, spend, or delete.

### Intelligence plane
- Trend discovery and source collection.
- Claim ledger: each factual claim has source(s), status, confidence, and wording constraints.
- Editorial development and platform-specific packaging.
- VIRAL DNA is an input to editorial prioritization only when source coverage and freshness are visible. A scorer is not a crawler.

### Production plane
- INK engine: 2D illustrations, typography, diagrams, evidence graphics, atmosphere, selected transitions.
- Blender engine: spatial scenes, NOCT character performance, object interaction, physically coherent lighting/shadows/occlusion.
- Audio: Kokoro/voice generation, pronunciation, alignment, sound design.
- Compositor: assembles shots/audio/subtitles into final platform master.
- QC and release package.

## 3. Target repository structure
This is the target organization; it is not a claim that every directory already exists.

```text
/
├── CLAUDE.md                         # short operating entrypoint
├── FOX_MEDIA_CONTEXT_PACK.md         # current state + links, no duplicated specs
├── docs/
│   ├── governance/                   # approvals, budget, roles, release policy
│   ├── architecture/                 # system design and contracts
│   ├── editorial/                    # story standards, claim ledger rules
│   ├── character/NOCT/               # single canonical character bible/assets
│   ├── operations/                   # runbooks, recovery, cost/resource limits
│   └── decisions/                    # dated ADRs; superseded decisions retained
├── fox-media-pipeline/
│   ├── registry/                     # canonical content and production registry
│   ├── projects/<content_id>/
│   │   ├── research/                 # source manifest + claim ledger
│   │   ├── editorial/                # script versions + platform variants
│   │   ├── storyboard/               # shot list + shot manifests
│   │   ├── assets/                   # referenced, licensed, hashed assets
│   │   ├── audio/                    # voice, alignment, sound design
│   │   ├── renders/                  # intermediate outputs (not source of truth)
│   │   ├── qc/                       # machine and human review evidence
│   │   └── release/                  # final MP4, subtitles, metadata, manifest
│   ├── engines/
│   │   ├── ink/                      # canonical 2D engine adapter
│   │   ├── blender/                  # canonical 3D engine adapter
│   │   ├── audio/
│   │   ├── compositor/
│   │   └── qc/
│   └── schemas/                      # versioned JSON schemas
├── tools/                            # orchestration, validation, reporting
├── tests/                            # unit, contract, integration, regression
└── .github/workflows/                # CI, validation, manually gated render jobs
```

## 4. Canonical identifiers and versioning
- Content ID: stable ID such as `FM-007`; never reuse it for a different story.
- Editorial version: immutable, e.g. `FM-007A`, `FM-007B`, or semver for script schema.
- Shot ID: stable within an editorial version, e.g. `S010`.
- Render ID: unique run ID; records exact source commit, script hash, engine version, config hash, asset hashes, audio hashes, and output hash.
- Release ID: immutable package identity; may only point to one exact final MP4 SHA-256.
- Registry rows are state pointers, not substitutes for immutable evidence files.

No workflow may resolve "latest" by filename alone. It must consume an explicit content ID + version + manifest.

## 5. Production state machine
```text
IDEA
 -> RESEARCHING
 -> RESEARCH_VERIFIED
 -> SCRIPT_DRAFT
 -> EDITORIAL_APPROVED
 -> STORYBOARD_LOCKED
 -> ASSETS_READY
 -> AUDIO_READY
 -> RENDER_QUEUED
 -> RENDERED
 -> TECH_QC_PASS
 -> EDITORIAL_QC_PASS
 -> FACT_QC_PASS
 -> RELEASE_CANDIDATE
 -> OWNER_APPROVED
 -> PUBLISHED
 -> PERFORMANCE_CAPTURED
```

Failure transitions go to `BLOCKED` or `REWORK_REQUIRED` with a reason and evidence reference. A technical QC pass cannot skip editorial/fact QC. A release candidate cannot become published without owner approval. Publishing itself remains outside this proposal and requires a separately approved integration.

## 6. Engine contracts
Every engine receives a versioned shot manifest and emits:
- output files and SHA-256;
- engine name/version and runtime;
- source commit and config hash;
- frame rate, resolution, color space, duration;
- warnings/errors;
- deterministic or nondeterministic build declaration.

INK and Blender are shot producers, not independent final-release pipelines. The compositor owns timeline assembly. No PNG overlay is accepted as a substitute for spatially grounded NOCT performance.

## 7. NOCT constraints
The canonical NOCT design is owned by the character bible and approved assets, not recreated ad hoc in individual scripts. Blender shots must prove:
- stable full-body identity and approved silhouette/materials;
- rigged body, hands/paws, face, jaw, eyes, ears;
- intentional acting and readable physical actions;
- foot contact/weight transfer and hand-object contact;
- consistent perspective, lighting, shadows, occlusion, and continuity;
- no foot sliding, clipping, limb popping, double silhouettes, or teleporting props.

Until an approved 3D asset and reproducible render runtime exist, Blender remains an experimental engine. INK can still produce non-character shots, but must not fake NOCT using a flat overlay.

## 8. QC gates
1. Technical: decodable file, dimensions, FPS, codec, bitrate, audio, duration, black/frozen frames, sync.
2. Editorial: hook, comprehension, pacing, scene purpose, payoff, platform fit.
3. Factual: source traceability, claim wording, uncertainty labels, rights review.
4. Character/art: NOCT canon, acting, integration, visual continuity.
5. Release: exact output hash, metadata, subtitles, platform package, owner approval.

Release threshold proposed: >=8.5/10 creative score, with no critical factual, rights, character, or technical defect. A high average never cancels a critical failure.

## 9. Resource policy
- 0 EUR by default.
- No paid fallback, credits, new account, API key, or service without explicit owner approval.
- GitHub Actions artifacts are temporary transport/review outputs, not permanent archival storage. GitHub documents a default retention of 90 days for artifacts, subject to repository settings. [GitHub documentation](https://docs.github.com/en/actions/using-workflows/storing-workflow-data-as-artifacts).
- No background compute provider is assumed available until its actual terms, quota, runtime, and persistence have been tested.

## 10. Migration rules
- Preserve all historical drafts and branches until an inventory maps them.
- No mass rename or deletion during consolidation.
- Pick one canonical implementation only after feature-parity and output comparison.
- Keep Blender and INK as separate adapters behind a shared shot contract.
- Reconcile registry status from verified artifact evidence, never by inference.
- Every integration PR must include tests, migration notes, rollback path, and a list of intentionally untouched components.

## 11. Acceptance criteria for this architecture
- Every content item resolves to one explicit version and evidence chain.
- Every shot declares its engine and expected outputs.
- The same compositor can assemble INK and Blender shots without format guessing.
- A render can be reproduced or its nondeterministic inputs can be identified.
- QC results attach to exact file hashes.
- Owner approval attaches to the exact release hash.
- No paid resource or publication can be triggered by an ordinary render/test workflow.

## 12. Current limitation
This document defines the target architecture. It does not claim that the current repository already implements the target directories, registry, orchestrator, Blender NOCT asset, or end-to-end release gate. The companion inventory records what is known to exist and what still needs direct verification.
