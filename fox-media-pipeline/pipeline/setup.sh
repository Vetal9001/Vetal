#!/usr/bin/env bash
# FOX MEDIA: one-time setup of a fresh Linux cloud container (free/open tooling).
set -euo pipefail

# FFmpeg and ffprobe must already be available in the container.
command -v ffmpeg >/dev/null 2>&1 || { echo "ERROR: ffmpeg is required" >&2; exit 1; }
command -v ffprobe >/dev/null 2>&1 || { echo "ERROR: ffprobe is required" >&2; exit 1; }

python3 -m pip install -q kokoro-onnx soundfile pillow numpy pycairo onnx pocketsphinx

mkdir -p /tmp/kokoro
cd /tmp/kokoro
for f in kokoro-v1.0.onnx voices-v1.0.bin; do
  if [ ! -s "$f" ]; then
    curl --fail --location --silent --show-error \
      -o "$f" "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/$f"
  fi
done

echo "FOX MEDIA dependencies and Kokoro model files are ready."
# Preferred evaluation renderer (caption alignment capable):
# python3 fox_ink_render.py ../scripts/FM-001.json fm001_scenes ../videos/FM-001 --model /tmp/kokoro/kokoro-v1.0.onnx --voices /tmp/kokoro/voices-v1.0.bin
# Alternative renderer (estimated word timings):
# python3 fox_render.py SCRIPT.json OUT_DIR --model /tmp/kokoro/kokoro-v1.0.onnx --voices /tmp/kokoro/voices-v1.0.bin
# QC:
# python3 fox_qc.py ../videos/FM-001/FM-001.mp4 > ../videos/FM-001/FM-001_qc.json
