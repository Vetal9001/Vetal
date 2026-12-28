# NOCT Blockout Visual & Rig QC — 2026-12-28

**Target:** PR #36, current NOCT Blender build artifact from workflow run 52256354085.  
**Verdict:** FAIL — BLOCKOUT_RIG_V0 only. Not eligible for production animation or publication.

## Evidence inspected
- Artifact: `noct-blockout-rig-v0`
- Files: `NOCT_BLOCKOUT_RIG_v0.blend`, `noct_blockout_preview.png`, `asset_report.json`
- Build workflow: https://github.com/Vetal9001/Vetal/actions/runs/52256354085
- Reported geometry: 68 rigid mesh parts; armature: 34 bones; one 48-frame smoke-test action.

## Visual findings
1. **Silhouette / style — FAIL.** The render reads as a toy-like segmented mascot, not the approved near-3D T1 VELVET investigator with T2 PLUSH close-up treatment. Oversized spherical shoulders, cheeks, joints and hips create a cute/cartoon proportion language.
2. **Head / muzzle — FAIL.** The muzzle is assembled from separate primitives and does not provide a coherent deformable fox facial volume. Eye placement and cheek masses are visibly disconnected from a production facial topology.
3. **Left ear notch — FAIL.** The V-notch is approximated by a separate dark sphere; it is not a clean geometric notch in the ear silhouette.
4. **Tail — FAIL.** Tail segments are present in the scene report but are largely occluded in the portrait and do not read as a deliberate fox tail silhouette.
5. **Hands — FAIL.** Five small primitive fingers are visible, but they are not articulated phalange chains and do not demonstrate grasp, pinch, opposition or stable prop contact.
6. **Signature beads — FAIL.** The render shows two isolated bead-like endpoints and a short line, not the approved approximately 17 cm motority-bead prop with rounded ebonite plates, connecting line, weighted ends and engraved L.

## Rig / animation findings
- Mesh parts are rigidly assigned to single bones. There are no deformation-ready continuous skin weights.
- The current armature has 34 bones and does not meet the required anatomical/control hierarchy: no complete finger phalange chains, no clavicle/wrist/palm controls, no ankle/ball/toe chain, no IK/FK controls, pole targets, foot roll or contact solver.
- Face has no shape keys or equivalent deform controls, no viseme system and no eye/eyelid/brow performance controls.
- The only action is a 48-frame head/tail smoke test. It is not an acting library and does not test walking, planted turns, hand interaction, speech, sitting/crouching or prop handling.
- The metadata claims `height_m: 1.93`, but the procedural geometry extends from ground level to approximately z=2.57 Blender units. Scale calibration is not established; physical-height claims are therefore unverified.

## Why CI PASS is not asset PASS
The workflow proves that Blender can execute the script, save a .blend, render a PNG and upload an artifact. Existing validator tests verify a manifest contract using a synthetic complete fixture; they do not inspect the generated .blend for required topology, weights, face controls, animation curves or measured contact performance.

## Required rebuild sequence
1. **Canon geometry pass:** replace primitive assembly with coherent production topology and a controlled silhouette; preserve T1 VELVET / T2 PLUSH, no clothing, left-ear V-notch, muzzle/eyes and tail proportions. Calibrate actual height.
2. **Deformation pass:** production topology/UVs, deformation-ready skin weights, shoulder/elbow/wrist/hip/knee/ankle deformation tests; no rigid-part shortcuts.
3. **Face pass:** jaw, lips, muzzle, cheeks, eyelids and eye aim; required 12 visemes plus blink and expression controls; phoneme-rich speech test.
4. **Hand pass:** articulated thumb and four-finger phalange chains, independent curl/spread/opposition/pinch; grasp/release and bead manipulation.
5. **Control rig:** root/pelvis/spine, IK/FK arms and legs, pole targets, foot roll, toe pivot, planted-foot contacts and tail overlap.
6. **Performance pass:** all eight clips from the rig specification, rendered at the production target; validate foot drift, prop penetration and temporal continuity.
7. **Independent QC:** inspect turntable, face sheets, deformation poses and every performance clip. Only then may the asset manifest be promoted from BLOCKOUT to candidate production.

## Acceptance rule
Do not relabel this artifact, publish it, or use it as the final NOCT hero. A passing build job is necessary but never sufficient. Promotion requires real generated asset evidence and independent visual/technical QC against the canon.
