#!/usr/bin/env python3
"""Read-only FOX MEDIA launch preflight. Never downloads, publishes, or changes files."""
import argparse
import json
import shutil
from pathlib import Path


def check(root: Path, model: str | None = None, voices: str | None = None) -> dict:
    root = root.resolve()
    checks = []

    def add(name, ok, detail, severity="BLOCKER"):
        checks.append({"name": name, "status": "PASS" if ok else severity, "detail": detail})

    for rel in ("fox-media-pipeline/pipeline/fox_ink_render.py",
                "fox-media-pipeline/pipeline/fox_voice.py",
                "fox-media-pipeline/pipeline/fox_qc.py",
                "fox-media-pipeline/pipeline/ink.py",
                "fox-media-pipeline/pipeline/fm001_scenes.py"):
        add("source:" + rel, (root / rel).is_file(), rel)

    for rel in ("fox-media-pipeline/scripts/FM-001.json",
                "fox-media-pipeline/scripts/FM-002.json"):
        path = root / rel
        valid = False
        detail = "missing"
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                valid = (isinstance(data.get("scenes"), list) and bool(data["scenes"])
                         and all(isinstance(s, dict) and s.get("text") and s.get("key")
                                 for s in data["scenes"])
                         and bool(data.get("sources")) and isinstance(data.get("post"), dict))
                detail = f"{data.get('id', 'unknown')}: {len(data.get('scenes', []))} scenes; sources={len(data.get('sources', []))}"
            except (ValueError, OSError) as exc:
                detail = f"invalid JSON: {exc}"
        add("script:" + rel, valid, detail)

    for tool in ("ffmpeg", "ffprobe"):
        add("tool:" + tool, shutil.which(tool) is not None,
            "available on PATH" if shutil.which(tool) else "not found on PATH")

    model_path = Path(model) if model else Path("/tmp/kokoro/kokoro-v1.0.onnx")
    voices_path = Path(voices) if voices else Path("/tmp/kokoro/voices-v1.0.bin")
    add("model", model_path.is_file(), str(model_path))
    add("voice-pack", voices_path.is_file(), str(voices_path))

    geo = Path("/tmp/geo/land50.geojson")
    add("Natural Earth map data", geo.is_file(), str(geo))
    fonts = root / "fox-media/brand/fonts"
    required_fonts = ("Oswald.ttf", "SpecialElite-Regular.ttf")
    for font in required_fonts:
        add("font:" + font, (fonts / font).is_file(), str(fonts / font))

    registry = root / "fox-media-pipeline/registry.csv"
    add("registry", registry.is_file(), str(registry))
    video = root / "fox-media/videos/FM-001-v4-test03/FM-001.mp4"
    add("FM-001 final MP4 in repository", video.is_file(),
        str(video) if video.is_file() else "registry references this path, but no tracked MP4 is present")

    blockers = sum(x["status"] == "BLOCKER" for x in checks)
    return {"status": "BLOCKED" if blockers else "READY_FOR_RENDER_TEST",
            "blockers": blockers, "checks": checks,
            "scope": "read-only preflight; does not render, upload, publish, or spend"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--model")
    parser.add_argument("--voices")
    args = parser.parse_args()
    result = check(Path(args.repo_root), args.model, args.voices)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(1 if result["blockers"] else 0)


if __name__ == "__main__":
    main()
