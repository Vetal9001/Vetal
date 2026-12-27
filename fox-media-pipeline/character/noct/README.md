# NOCT Character Asset Package

## Current generated deliverable

A procedural Blender blockout has been generated and uploaded successfully by the `NOCT Blender Asset Build` GitHub Actions workflow.

- Workflow run: https://github.com/Vetal9001/Vetal/actions/runs/52190072138
- Artifact: `noct-blockout-rig-v0` (editable `.blend`, rendered preview PNG, `asset_report.json`)
- Artifact expires: 2027-01-10 (14-day Actions retention)
- Build status: PASS

This is a real editable Blender scene and rigged geometric blockout, not the finished NOCT hero. It establishes the first saved 3D asset milestone and visual baseline.

## Remaining character work

The generated blockout is explicitly not production-ready. It still requires:
- approved final topology, anatomy, deformation-ready skin weights and fur groom;
- functional facial shape keys and phoneme/viseme controls;
- IK/FK controls, reliable foot contact and prop interaction;
- hand/finger articulation and tested acting clips;
- visual review against the locked NOCT canon and independent QC.

Do not label the blockout as a final hero asset or use it for publication.

## Canonical final asset package

This remains the canonical location for the future approved NOCT source asset. Do not populate it with a substitute fox, generated redesign, flat overlay or unreviewed mesh.

Expected final package:
- `model/noct_base.blend` — approved mesh, UVs and material slots.
- `textures/` — source textures and hashes.
- `groom/` — fur guides/cache and render settings.
- `rig/noct_rig.blend` — armature, controls, constraints and face rig.
- `performance/` — required animation test clips.
- `manifests/asset.json` — canon version, source, license, Blender version, hashes and QC evidence.

The final asset remains BLOCKED until owner-approved geometry/reference and a complete rig pass the acceptance gates in `docs/architecture/NOCT_RIG_AND_PERFORMANCE_IMPLEMENTATION_v1.md`.
