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


## Free runtime assessment (2026-12-20)

No single free service is yet verified as an unattended, persistent, production-grade Blender render worker.

| Candidate | What is free | Limitation for FOX MEDIA | Current decision |
|---|---|---|---|
| Kaggle Notebooks | Official docs describe free NVIDIA GPU access, subject to availability; GPU quota is limited (commonly up to 30 hours/week) and sessions are time-limited. | Interactive notebook workflow, queue/availability limits and weekly quota make it unsuitable as a guaranteed always-on production worker. GPU rendering compatibility and automated invocation still need a real test. | Best candidate for a manually started GPU proof-of-capability, if account terms and runtime remain free. |
| Google Colab Free | Free notebooks and occasional GPU access. | Google states resource limits and hardware are dynamic and not guaranteed. Its free managed runtime restricts remote-control/background-worker style use and may terminate content-generation workloads that bypass interactive notebook use. | Do not use as an unattended production render service. |
| Oracle Cloud Always Free Ampere A1 | Official Always Free allowance is up to 2 OCPUs and 12 GB RAM on ARM, subject to region capacity. | CPU-only shape; no free GPU is included in this allowance. CPU render speed may be inadequate for fast 60 FPS scene production. | Possible persistent CPU fallback only after account/cost controls and ARM Blender compatibility are checked. |
| GitHub-hosted Actions | Public-repository standard runners are free; typical Linux runner is 4 CPU / 16 GB RAM. | No GPU on standard runners; not a suitable EEVEE render farm. | Keep for syntax, wrapper tests and lightweight CPU-only validation, not production rendering. |

Official references:
- Google Colab FAQ: https://research.google.com/colaboratory/faq.html
- Kaggle GPU usage: https://www.kaggle.com/docs/efficient-gpu-usage
- Kaggle Notebooks: https://www.kaggle.com/docs/notebooks
- Oracle Always Free resources: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- GitHub-hosted runner specifications: https://docs.github.com/en/actions/reference/runners/github-hosted-runners

Do not add a runtime integration until it has been checked for free-tier eligibility, commercial-use terms, hardware, session limits, storage, output persistence, automation policy and account billing safeguards. Never select a free trial or a plan that can silently roll into paid usage.
