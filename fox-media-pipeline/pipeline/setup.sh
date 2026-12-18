#!/usr/bin/env bash
# FOX MEDIA: one-time setup of a fresh cloud container (all free / open licences)
set -e
pip install -q kokoro-onnx soundfile pillow numpy pycairo onnx
mkdir -p /tmp/kokoro && cd /tmp/kokoro
for f in kokoro-v1.0.onnx voices-v1.0.bin; do
  [ -s $f ] || curl -sL -o $f "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/$f"
done
echo "ready"
# Render:  python3 fox_render.py ../scripts/FM-00X.json ../videos/FM-00X --model /tmp/kokoro/kokoro-v1.0.onnx --voices /tmp/kokoro/voices-v1.0.bin
# QC:      python3 fox_qc.py ../videos/FM-00X/FM-00X.mp4 > ../videos/FM-00X/FM-00X_qc.json
