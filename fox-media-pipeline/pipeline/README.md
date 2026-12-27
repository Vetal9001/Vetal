# FOX MEDIA / DARK TRACE render pipeline

This directory contains two renderers. **Do not treat them as interchangeable.**
- `fox_ink_render.py` is the INK NOIR storyboard renderer and is the intended FM-001 path.
- `fox_render.py` is a separate procedural typography renderer; it does not use the FM-001 scene module.

## Runtime prerequisites

The render environment must provide Python 3.11+, ffmpeg, ffprobe, Kokoro ONNX model and voice pack, the Python packages used by the renderer (including numpy, Pillow, onnx, kokoro-onnx, soundfile and pocketsphinx), the two font files `Oswald.ttf` and `SpecialElite-Regular.ttf` under `/mnt/project-files/fox-media/brand/fonts/`, and Natural Earth `land50.geojson` at `/tmp/geo/land50.geojson`.

The current `setup.sh` downloads Kokoro model files and installs only a subset of Python packages. It does **not** provision ffmpeg/ffprobe, the font assets, or Natural Earth data. Do not mark the environment ready until those prerequisites are independently present and licensed.

## FM-001 render

Run from this directory so the scene module and its relative data paths resolve:

```bash
python3 fox_ink_render.py ../scripts/FM-001.json fm001_scenes ../videos/FM-001 \
  --model /tmp/kokoro/kokoro-v1.0.onnx \
  --voices /tmp/kokoro/voices-v1.0.bin
```

The renderer accepts three positional arguments: script JSON, importable scene module, and output directory. Optional `--stills` and `--workers` arguments are available; see `python3 fox_ink_render.py --help`.

## Technical QC

```bash
python3 fox_qc.py ../videos/FM-001/FM-001.mp4 > ../videos/FM-001/FM-001_qc.json
```

A technical PASS does not replace full visual/audio review, factual review, or owner approval.
