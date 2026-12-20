# FOX BLENDER MODULE

Status: **bootstrap / proof-of-capability**. This module is not yet a production renderer and has not been run in a Blender runtime.

## Purpose

Add Blender as a first-class, zero-software-cost scene and animation tool while retaining the current Python/Pillow renderer and FFmpeg final assembly as fallbacks. The first shot validates a reusable INK NOIR archive set, portrait camera movement, a moving evidence folder, crimson evidence thread, restrained lighting and deterministic 60 FPS PNG image-sequence output. Preview renders at 25% resolution.

The current scene deliberately does not invent a NOCT 3D model or handling choreography. The approved character model and prop-handling reference must be incorporated only after their approved assets/instructions are available.

## Requirements

- Official Blender 4.2 LTS or later desktop/headless distribution, installed separately on a machine or runtime with sufficient CPU/RAM/GPU. The scene uses the modern Principled BSDF emission inputs and EEVEE Next where available.
- Python 3.10+ for the wrapper and tests.
- FFmpeg from the existing FOX MEDIA pipeline for later image-sequence/video and audio assembly.
- No paid add-ons, asset packs, render farms, credits or cloud upgrades.

Blender's free licence does not make compute free. The current owner setup is iPhone-first; this repo does not yet prove an always-available free remote Blender runtime. Do not assume GitHub-hosted CI provides a suitable GPU or long-running render slot.

## Run

From this directory:

    python3 -m unittest discover -s tests -v
    python3 render_shot.py configs/archive_evidence_shot.json --preview
    python3 render_shot.py configs/archive_evidence_shot.json --final

If Blender is not on PATH, pass --blender /path/to/blender. The wrapper never installs Blender or provisions compute. It writes render_manifest.json, a .blend scene file and a numbered PNG image sequence. A successful wrapper exit only proves Blender returned exit code 0; it does not prove rendered frames are visually acceptable.

## Quality gates

1. Inspect preview frames for composition, readable evidence, black clipping and color consistency.
2. Run final render at configured dimensions and FPS.
3. Assemble the image sequence with the existing FFmpeg path and approved narration/audio.
4. Run FOX QC on the exact final MP4.
5. Manually review the full video for stutter, scene continuity, visual quality and audio.
6. Compare Blender against the existing renderer for render time per second of video and final perceived quality.

Preview output is never final QC evidence. No launch, publication or renderer replacement is authorized by this module.

## Cost policy

Use only official free Blender builds and built-in features. A free CPU/GPU runtime must be verified for actual hardware, quota, persistence, execution timeout, storage and commercial-use terms before production use. Never enter payment details or enable paid upgrades.
