# FOX MEDIA / DARK TRACE render pipeline (backup copy)
- setup.sh — install free tools (Kokoro voice, Apache 2.0) in a fresh container; also: pip install onnx pocketsphinx; download Natural Earth land to /tmp/geo/land50.geojson
- fox_ink_render.py — INK NOIR renderer (60 fps, 1080x1920, H.264 ~16 Mbps, AAC 48 kHz)
- ink.py — drawing engine; fm001_scenes.py — FM-001 storyboard scenes
- fox_voice.py — voice + pronunciation lexicon + forced alignment
- fox_qc.py — technical QC of exported file
Run: python3 fox_ink_render.py ../scripts/FM-001.json fm001_scenes OUT --model /tmp/kokoro/kokoro-v1.0.onnx --voices /tmp/kokoro/voices-v1.0.bin
