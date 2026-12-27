#!/usr/bin/env python3
"""Assemble a verified 60 fps portrait image sequence and narration into MP4.

This stage performs deterministic encoding only. It does not invent frames,
replace the character, publish the result, or call a generative service.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path


class AssemblyError(RuntimeError):
    pass


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_child(root: Path, value: str, label: str) -> Path:
    candidate = Path(value)
    if candidate.is_absolute():
        raise AssemblyError(label + " must be a relative path")
    resolved = (root / candidate).resolve()
    if resolved != root and root not in resolved.parents:
        raise AssemblyError(label + " escapes the job directory")
    return resolved


def validate_manifest(m: dict) -> None:
    required = ("shot_id", "fps", "width", "height", "frame_count",
                "start_number", "frames_dir", "frame_pattern", "audio_file", "output_file")
    missing = [key for key in required if key not in m]
    if missing:
        raise AssemblyError("missing fields: " + ", ".join(missing))
    if m["fps"] != 60 or isinstance(m["fps"], bool):
        raise AssemblyError("final delivery requires native 60 fps")
    if (not isinstance(m["width"], int) or isinstance(m["width"], bool) or m["width"] < 1080
            or not isinstance(m["height"], int) or isinstance(m["height"], bool) or m["height"] < 1920
            or m["width"] * 16 != m["height"] * 9):
        raise AssemblyError("final delivery requires at least 1080x1920 portrait 9:16")
    if not isinstance(m["frame_count"], int) or isinstance(m["frame_count"], bool) or m["frame_count"] < 1:
        raise AssemblyError("frame_count must be a positive integer")
    if not isinstance(m["start_number"], int) or isinstance(m["start_number"], bool) or m["start_number"] < 0:
        raise AssemblyError("start_number must be a non-negative integer")
    if not isinstance(m["shot_id"], str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", m["shot_id"]) or ".." in m["shot_id"]:
        raise AssemblyError("unsafe shot_id")
    pattern = m["frame_pattern"]
    if not isinstance(pattern, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+%0[0-9]{1,2}d\.png", pattern):
        raise AssemblyError("frame_pattern must be a numbered PNG filename pattern")
    for field in ("frames_dir", "audio_file", "output_file"):
        if not isinstance(m[field], str) or not m[field].strip():
            raise AssemblyError(field + " must be a non-empty relative path")
    if Path(m["output_file"]).suffix.lower() != ".mp4":
        raise AssemblyError("output_file must end in .mp4")


def build_command(ffmpeg: str, m: dict, frames_dir: Path, audio_file: Path, output_file: Path) -> list[str]:
    validate_manifest(m)
    return [
        ffmpeg, "-hide_banner", "-y",
        "-framerate", "60", "-start_number", str(m["start_number"]),
        "-i", str(frames_dir / m["frame_pattern"]),
        "-i", str(audio_file),
        "-frames:v", str(m["frame_count"]),
        "-vf", f"scale={m['width']}:{m['height']}:flags=lanczos,format=yuv420p",
        "-c:v", "libx264", "-preset", m.get("preset", "medium"),
        "-profile:v", "high", "-b:v", "16M", "-maxrate", "19M", "-bufsize", "32M",
        "-g", "120", "-fps_mode", "cfr",
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-shortest", "-movflags", "+faststart", str(output_file),
    ]


def run(manifest_path: Path) -> dict:
    manifest_path = manifest_path.resolve()
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    validate_manifest(m)
    root = manifest_path.parent.resolve()
    frames_dir = safe_child(root, m["frames_dir"], "frames_dir")
    audio_file = safe_child(root, m["audio_file"], "audio_file")
    output_file = safe_child(root, m["output_file"], "output_file")
    if not frames_dir.is_dir():
        raise AssemblyError("frames_dir does not exist")
    if not audio_file.is_file():
        raise AssemblyError("audio_file does not exist")
    if output_file.exists():
        raise AssemblyError("refusing to overwrite an existing MP4")
    first = frames_dir / (m["frame_pattern"] % m["start_number"])
    last = frames_dir / (m["frame_pattern"] % (m["start_number"] + m["frame_count"] - 1))
    if not first.is_file() or not last.is_file():
        raise AssemblyError("image sequence is incomplete: first or last frame missing")
    output_file.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise AssemblyError("ffmpeg and ffprobe are required")
    command = build_command(ffmpeg, m, frames_dir, audio_file, output_file)
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0 or not output_file.is_file():
        raise AssemblyError("FFmpeg assembly failed: " + result.stderr[-2000:])
    probe = subprocess.run(
        [ffprobe, "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(output_file)],
        capture_output=True, text=True,
    )
    if probe.returncode != 0:
        raise AssemblyError("ffprobe could not inspect the assembled MP4")
    metadata = json.loads(probe.stdout)
    video = next((s for s in metadata.get("streams", []) if s.get("codec_type") == "video"), None)
    audio = next((s for s in metadata.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not video or not audio:
        raise AssemblyError("final MP4 must contain both video and audio")
    checks = {
        "h264": video.get("codec_name") == "h264",
        "resolution": video.get("width") == m["width"] and video.get("height") == m["height"],
        "60fps": video.get("avg_frame_rate") == "60/1",
        "frame_count": int(video.get("nb_read_frames", -1)) == m["frame_count"],
        "aac_48khz": audio.get("codec_name") == "aac" and audio.get("sample_rate") == "48000",
        "mp4_container": "mp4" in metadata.get("format", {}).get("format_name", ""),
    }
    report = {
        "shot_id": m["shot_id"], "status": "PASS" if all(checks.values()) else "FAIL",
        "checks": checks, "output_file": str(output_file),
        "output_sha256": sha256(output_file), "output_bytes": output_file.stat().st_size,
        "ffmpeg_command": command, "ffmpeg_stderr_tail": result.stderr[-2000:],
    }
    report_path = output_file.with_suffix(".assembly.json")
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if not all(checks.values()):
        raise AssemblyError("assembled MP4 failed technical verification; see " + str(report_path))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.manifest), indent=2))


if __name__ == "__main__":
    main()
