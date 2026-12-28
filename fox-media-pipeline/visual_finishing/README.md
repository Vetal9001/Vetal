# FOX AI VISUAL FINISHING — v0.1

A dedicated post-Blender stage. It must not be a blind image-to-image filter applied independently to every frame.

## Input package
- Ordered image sequence with exact frame numbers and source hashes.
- Beauty, depth, normal, motion-vector, shadow/emission and Cryptomatte/object masks when available.
- Camera and color-management metadata.
- Character protection masks and approved NOCT identity/asset version.
- Shot prompt, factual/reconstruction label, allowed visual changes and forbidden changes.

## Processing stages
1. Validate and hash the source package.
2. Build a shot-level visual brief from the storyboard and verified research.
3. Generate/select keyframe treatments; do not independently invent every frame.
4. Run a registered AI adapter with conditioning maps and fixed identity references.
5. Propagate/interpolate treatment temporally; compare adjacent frames and protected masks.
6. Reject flicker, geometry drift, character identity drift, text corruption, invented evidence and unsupported historical detail.
7. Emit enhanced frames, adapter/model/version metadata, prompt hash, source/output hashes and QC report.
8. Hand approved shot output to the compositor.

## Protected invariants
- NOCT silhouette, proportions, face, eyes, ears, fur pattern, hands, fingers, mouth and props.
- Object positions and causal relationships relevant to the scene.
- Camera continuity and physically grounded occlusion.
- Evidence text, dates, documents and real-world identifiers.
- 60 fps timeline and exact frame count.

## Current implementation status
This folder defines the processing contract only. No generative model is connected or claimed to be available for free. The first implementation milestone is a deterministic pass-through/FFmpeg finishing adapter plus contract tests; generative adapters are enabled only after a real free runtime, licensing, privacy and temporal-consistency benchmark passes. A still-image model cannot be described as a video model.
