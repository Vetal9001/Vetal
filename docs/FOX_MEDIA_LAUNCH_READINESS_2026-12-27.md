# FOX MEDIA launch readiness — 2026-12-27

## Current evidence from `master`

- FM-001 (Dyatlov Pass) is the only registry item with export metadata: 64.97 s, 1080x1920, 60 fps, 15.49 Mbps, AAC 48 kHz, -15.6 LUFS, technical QC marked PASS.
- The same registry row says owner approval is pending, ChatGPT audit is pending, and both TikTok and YouTube publication flags are `no`.
- There is a version mismatch: the registry labels FM-001 as v4, while the tracked `scripts/FM-001.json` identifies itself as v3 (FM-TEST-03 revision). The v4 export cannot be assumed to have been produced from the currently tracked script without its exact source package.
- The registry points to `fox-media/videos/FM-001-v4-test03/FM-001.mp4`, but the repository tree contains no tracked MP4, WAV, SRT, font assets, ONNX model, or voice pack. The QC PASS is therefore a historical registry assertion, not a file re-verified in this audit.
- FM-002 (Somerton Man) has an English script v2 with 13 narration beats and named sources, but the registry explicitly says visuals pending and no export metadata. It is a script candidate, not a render-ready video.
- The INK NOIR renderer exists and expects three positional arguments: script, scenes module, output directory. The README example currently supplies only two positional arguments after the script and is not runnable as written.
- The renderer requires runtime dependencies and assets not provisioned by `setup.sh`: ffmpeg/ffprobe, font files under `fox-media/brand/fonts/`, and Natural Earth data at `/tmp/geo/land50.geojson`. The current setup script downloads Kokoro model files and pip packages but does not install/provision all these requirements.
- The repository contains a separate `fox_render.py` renderer with a different visual approach. The canonical production entry point must be explicitly selected; do not silently substitute one renderer for another.

## Immediate launch blockers

1. Resolve the FM-001 v3/v4 source mismatch, then recover and verify the exact MP4 and its QC JSON, or render a fresh export from the canonical renderer.
2. Provision and checksum the exact model, voice pack, fonts, Natural Earth dataset, Python packages, ffmpeg and ffprobe in the approved free environment.
3. Fix and test the documented render command, then run technical QC against the actual exported MP4.
4. Perform a human visual/audio review of the complete MP4. Technical QC does not establish storytelling quality, visual coherence, character canon, or factual accuracy.
5. Complete independent content audit and owner approval before publication.
6. Build FM-002 visuals and export; it is not launch-ready based on the current registry.

## Read-only command

From the repository root:

```bash
python3 fox-media-pipeline/preflight.py --repo-root .
```

It reports missing files and tools without downloading, modifying, rendering, publishing, or spending.

## Launch gate

A video is `READY_FOR_OWNER_APPROVAL` only when all of the following are true:
- source script and factual sources are reviewed;
- canonical renderer and all runtime assets are available;
- exported MP4 exists and passes technical QC;
- complete video and audio have passed human review;
- platform-specific title, description, caption and disclosure are prepared;
- publication remains blocked until explicit owner approval.

This audit does not change the roadmap, brand canon, FPS, quality targets, or owner-approval rules.
