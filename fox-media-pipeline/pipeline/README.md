# FOX MEDIA / DARK TRACE render pipeline (backup copy)

This directory contains two renderer implementations. They are **not interchangeable**:

- `fox_ink_render.py` — preferred evaluation candidate for accurate captions. Uses Kokoro model-derived word durations and attempts forced alignment against the finished narration with PocketSphinx. It renders 60 fps, 1080×1920, H.264 and AAC 48 kHz.
- `fox_render.py` — simpler/legacy renderer. Word timings are estimated from text length and scene duration; do not describe these timings as measured alignment.
- `fox_voice.py` — Kokoro voice, pronunciation lexicon, model timings, and optional PocketSphinx forced alignment.
- `ink.py` — drawing engine; `fm001_scenes.py` — FM-001 scene module.
- `fox_qc.py` — technical QC. The master version is the older baseline; check the separate QC-hardening PR before relying on newer exit-code semantics.

## Setup

Run `bash setup.sh` in a fresh Linux container with FFmpeg/ffprobe available. The script installs Python dependencies and downloads the Kokoro model files. No paid service is required by this setup.

## Preferred evaluation command

```bash
python3 fox_ink_render.py ../scripts/FM-001.json fm001_scenes ../videos/FM-001 \
  --model /tmp/kokoro/kokoro-v1.0.onnx \
  --voices /tmp/kokoro/voices-v1.0.bin
```

Then inspect the actual MP4 and run the repository QC tool. A successful render command or unit test is not proof of export quality. Record whether captions used forced alignment or model-duration fallback.

## Alternative renderer

```bash
python3 fox_render.py SCRIPT.json OUT_DIR \
  --model /tmp/kokoro/kokoro-v1.0.onnx \
  --voices /tmp/kokoro/voices-v1.0.bin
```

Use this only when its estimated caption timing is acceptable for the test. Do not silently substitute it for the alignment-capable renderer.
