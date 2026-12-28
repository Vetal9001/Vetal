#!/usr/bin/env python3
"""Deterministic post-Blender finishing baseline and AI adapter contract.

The baseline is deliberately non-generative: it preserves frame count and can
apply a restrained, reproducible grade. Generative enhancement is a separately
registered adapter and is not falsely represented as connected here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Protocol


class FinishingError(RuntimeError):
    pass


class AIVisualAdapter(Protocol):
    name: str
    version: str

    def enhance_shot(self, source_manifest: dict, conditioning: dict, output_dir: Path) -> dict: ...


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_child(root: Path, value: str, label: str) -> Path:
    candidate = Path(value)
    if candidate.is_absolute():
        raise FinishingError(label + " must be a relative path")
    resolved = (root / candidate).resolve()
    if resolved != root and root not in resolved.parents:
        raise FinishingError(label + " escapes the manifest directory")
    return resolved


def validate_manifest(m: dict) -> None:
    required = ("shot_id", "fps", "frame_count", "width", "height",
                "input_dir", "input_pattern", "output_dir")
    missing = [k for k in required if k not in m]
    if missing:
        raise FinishingError("missing manifest fields: " + ", ".join(missing))
    if not isinstance(m["fps"], int) or isinstance(m["fps"], bool) or m["fps"] != 60:
        raise FinishingError("FOX MEDIA finishing requires native 60 fps")
    for field, minimum in (("width", 1080), ("height", 1920)):
        if not isinstance(m[field], int) or isinstance(m[field], bool) or m[field] < minimum:
            raise FinishingError(field + " must be an integer >= " + str(minimum))
    if m["width"] * 16 != m["height"] * 9:
        raise FinishingError("source must be at least 1080x1920 portrait 9:16")
    if not isinstance(m["frame_count"], int) or isinstance(m["frame_count"], bool) or m["frame_count"] < 1:
        raise FinishingError("frame_count must be a positive integer")
    shot_id = m["shot_id"]
    if not isinstance(shot_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", shot_id) or ".." in shot_id:
        raise FinishingError("unsafe shot_id")
    pattern = m["input_pattern"]
    if not isinstance(pattern, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+%0[0-9]{1,2}d\.[A-Za-z0-9]{2,5}", pattern):
        raise FinishingError("input_pattern must be a simple numbered image filename pattern")
    start = m.get("start_number", 1)
    if not isinstance(start, int) or isinstance(start, bool) or start < 0:
        raise FinishingError("start_number must be a non-negative integer")
    grade = m.get("grade", {})
    if not isinstance(grade, dict):
        raise FinishingError("grade must be an object")
    try:
        contrast = float(grade.get("contrast", 1.04))
        saturation = float(grade.get("saturation", 0.94))
        brightness = float(grade.get("brightness", 0.0))
    except (TypeError, ValueError) as exc:
        raise FinishingError("grade values must be numeric") from exc
    if not (0.85 <= contrast <= 1.2 and 0.75 <= saturation <= 1.15 and -0.08 <= brightness <= 0.08):
        raise FinishingError("grade values outside safe bounds")


def build_ffmpeg_command(ffmpeg: str, manifest: dict, input_dir: Path, output_dir: Path) -> list[str]:
    validate_manifest(manifest)
    pattern = manifest["input_pattern"]
    src = str(input_dir / pattern)
    dst = str(output_dir / "frame_%06d.png")
    grade = manifest.get("grade", {})
    contrast = float(grade.get("contrast", 1.04))
    saturation = float(grade.get("saturation", 0.94))
    brightness = float(grade.get("brightness", 0.0))
    vf = f"eq=contrast={contrast:.4f}:saturation={saturation:.4f}:brightness={brightness:.4f},vignette=PI/5"
    return [ffmpeg, "-hide_banner", "-y", "-framerate", str(manifest["fps"]),
            "-start_number", str(int(manifest.get("start_number", 1))), "-i", src,
            "-vf", vf, "-frames:v", str(manifest["frame_count"]),
            "-fps_mode", "passthrough", dst]


def run_baseline(manifest_path: Path) -> dict:
    manifest_path = manifest_path.resolve()
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    validate_manifest(m)
    root = manifest_path.parent.resolve()
    inp = _safe_child(root, m["input_dir"], "input_dir")
    out = _safe_child(root, m["output_dir"], "output_dir")
    if inp == out or inp in out.parents:
        raise FinishingError("output_dir must not overwrite the source frame directory")
    if not inp.is_dir():
        raise FinishingError("input_dir does not exist")
    start = m.get("start_number", 1)
    first = inp / (m["input_pattern"] % start)
    last = inp / (m["input_pattern"] % (start + m["frame_count"] - 1))
    if not first.is_file() or not last.is_file():
        raise FinishingError("source image sequence is incomplete (first or last frame missing)")
    out.mkdir(parents=True, exist_ok=True)
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise FinishingError("ffmpeg executable not found")
    cmd = build_ffmpeg_command(ffmpeg, m, inp, out)
    result = subprocess.run(cmd, capture_output=True, text=True)
    outputs = sorted(out.glob("frame_*.png"))
    report = {
        "shot_id": m["shot_id"],
        "adapter": "ffmpeg-deterministic-baseline",
        "status": "PASS" if result.returncode == 0 and len(outputs) == m["frame_count"] else "FAIL",
        "source_manifest_sha256": sha256(manifest_path),
        "command": cmd,
        "return_code": result.returncode,
        "stderr_tail": result.stderr[-3000:],
        "expected_frames": m["frame_count"],
        "output_frames": len(outputs),
        "ai_generation": "NOT_CONNECTED",
        "temporal_consistency": "NOT_RUN",
    }
    (out / "finishing_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if report["status"] != "PASS":
        raise FinishingError("FFmpeg finishing failed or produced an incomplete sequence; see finishing_report.json")
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    a = p.parse_args()
    print(json.dumps(run_baseline(a.manifest), indent=2))


if __name__ == "__main__":
    main()
