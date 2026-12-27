#!/usr/bin/env bash
# FOX MEDIA / DARK TRACE reproducible free render environment.
# Downloads only public open-licence model/font assets; no accounts, secrets or paid APIs.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FONTS_DIR="${FOX_MEDIA_FONTS:-$SCRIPT_DIR/fonts}"
KOKORO_DIR="${KOKORO_DIR:-/tmp/kokoro}"
GEO_DIR="${GEO_DIR:-/tmp/geo}"

if command -v apt-get >/dev/null 2>&1; then
  if [ "$(id -u)" -eq 0 ]; then
    APT="apt-get"
  elif command -v sudo >/dev/null 2>&1; then
    APT="sudo apt-get"
  else
    echo "ERROR: apt-get needs root/sudo to install ffmpeg." >&2
    exit 1
  fi
  $APT update
  $APT install -y --no-install-recommends ffmpeg curl ca-certificates espeak-ng
fi

python3 -m pip install --upgrade pip
python3 -m pip install numpy pillow soundfile onnx onnxruntime kokoro-onnx pocketsphinx

mkdir -p "$KOKORO_DIR" "$FONTS_DIR" "$GEO_DIR"
export FOX_MEDIA_FONTS="$FONTS_DIR"
curl --fail --location --silent --show-error \
  -o "$KOKORO_DIR/kokoro-v1.0.onnx" \
  "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx"
curl --fail --location --silent --show-error \
  -o "$KOKORO_DIR/voices-v1.0.bin" \
  "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"

# Google Fonts: Special Elite (Apache 2.0) and Oswald (OFL-1.1).
curl --fail --location --silent --show-error \
  -o "$FONTS_DIR/SpecialElite-Regular.ttf" \
  "https://raw.githubusercontent.com/google/fonts/main/apache/specialelite/SpecialElite-Regular.ttf"
curl --fail --location --silent --show-error \
  -o "$FONTS_DIR/Oswald[wght].ttf" \
  "https://raw.githubusercontent.com/google/fonts/main/ofl/oswald/Oswald%5Bwght%5D.ttf"
cp "$FONTS_DIR/Oswald[wght].ttf" "$FONTS_DIR/Oswald.ttf"

# FM-001 scene 2 uses this public Natural Earth 1:50m land GeoJSON.
curl --fail --location --silent --show-error \
  -o "$GEO_DIR/land50.geojson" \
  "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_land.geojson"

test -s "$KOKORO_DIR/kokoro-v1.0.onnx"
test -s "$KOKORO_DIR/voices-v1.0.bin"
test -s "$FONTS_DIR/SpecialElite-Regular.ttf"
test -s "$FONTS_DIR/Oswald.ttf"

# Validate font files with Pillow before the renderer imports scene modules.
python3 - <<'PY'
import os
from PIL import ImageFont

font_dir = os.environ.get("FOX_MEDIA_FONTS") or os.path.join(os.path.dirname(__file__), "fonts")
for filename in ("SpecialElite-Regular.ttf", "Oswald.ttf"):
    path = os.path.join(font_dir, filename)
    if not os.path.isfile(path) or os.path.getsize(path) < 4096:
        raise SystemExit(f"Invalid or missing font asset: {path}")
    font = ImageFont.truetype(path, 32)
    if filename == "Oswald.ttf":
        font.set_variation_by_name("Bold")
    print(f"Validated font: {filename} ({os.path.getsize(path)} bytes)")
PY
command -v ffmpeg >/dev/null
command -v ffprobe >/dev/null
command -v espeak-ng >/dev/null

export FOX_MEDIA_FONTS="$FONTS_DIR"
echo "FOX MEDIA render environment provisioned."
echo "FOX_MEDIA_FONTS=$FOX_MEDIA_FONTS"
echo "KOKORO_DIR=$KOKORO_DIR"
echo "GEO_DIR=$GEO_DIR"
