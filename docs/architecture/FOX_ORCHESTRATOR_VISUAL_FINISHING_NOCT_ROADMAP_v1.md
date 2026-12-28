# FOX Orchestrator + AI Visual Finishing + NOCT — Implementation Roadmap v1

## Delivery status
- Orchestrator: SQLite DAG state core implemented; distributed workers, adapter registry, agent connectors and live health monitoring are NOT implemented.
- Visual finishing: deterministic FFmpeg finishing baseline and adapter contract implemented; generative model connection and temporal AI enhancement are NOT implemented.
- NOCT: canonical asset acceptance validator and full rig/performance specification implemented; approved production mesh, skinning, facial rig, groom and animation clips are NOT present. Character remains BLOCKED.

## Dependency order
1. Establish approved source mesh, topology, UVs and material slots for NOCT.
2. Build body armature, IK/FK, foot roll, hand/finger controls and facial deformation/visemes.
3. Validate the required performance clips and prop interactions.
4. Connect Blender shot adapter to the orchestrator with resumable frame-range checkpoints.
5. Connect deterministic finishing adapter; establish baseline visual metrics and reference frames.
6. Evaluate free AI image/video enhancement runtimes against fixed test shots, checking license, privacy, terms, throughput and temporal stability before enabling any adapter.
7. Add temporal consistency checks and protected NOCT masks.
8. Integrate compositor and QC; release stays owner-gated.

## Non-negotiable gates
- Do not use a generated/stock fox as NOCT.
- Do not substitute PNG overlays for a 3D character.
- Do not label a skeleton or validator as a finished rig.
- Do not send project assets to external services without owner approval.
- Do not use an AI model with unknown commercial-use rights or hidden credits.
- Never relax 60 fps, 1080x1920+, 9:16 or creative-quality standards to make a workflow appear to pass.
- A render cannot skip editorial, factual, character and owner-approval gates.

## What is still needed to complete the hero
The repository evidence from the Blender bootstrap PR explicitly states that no approved NOCT 3D asset exists. The validator intentionally fails closed until an approved mesh, hashes, rig bones, visemes, animation clips and character QC evidence are supplied. Creating an armature without a valid character mesh would be a misleading demo, not completion.
