#!/usr/bin/env python3
"""Build a deterministic, layered FOX MEDIA sound-design stem from a JSON manifest.

Roles: voice (exactly one), music, ambience, and sfx. All assets must be local,
licensed/owner-provided files. This module does not download or generate audio.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path


class SoundDesignError(RuntimeError):
    pass


ROLES = {"voice", "music", "ambience", "sfx"}


def validate_manifest(m: dict) -> None:
    if not isinstance(m, dict):
        raise SoundDesignError("manifest must be an object")
    if not isinstance(m.get("shot_id"), str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", m["shot_id"]):
        raise SoundDesignError("shot_id is missing or unsafe")
    tracks = m.get("tracks")
    if not isinstance(tracks, list) or not tracks:
        raise SoundDesignError("tracks must be a non-empty array")
    voices = 0
    for i, track in enumerate(tracks):
        if not isinstance(track, dict):
            raise SoundDesignError(f"track {i} must be an object")
        role = track.get("role")
        if role not in ROLES:
            raise SoundDesignError(f"track {i} has unsupported role")
        if role == "voice":
            voices += 1
        path = track.get("path")
        if not isinstance(path, str) or not path.strip() or Path(path).is_absolute():
            raise SoundDesignError(f"track {i} path must be a non-empty relative path")
        start = track.get("start_ms", 0)
        gain = track.get("gain_db", 0)
        if not isinstance(start, int) or isinstance(start, bool) or start < 0:
            raise SoundDesignError(f"track {i} start_ms must be a non-negative integer")
        if not isinstance(gain, (int, float)) or isinstance(gain, bool) or not -48 <= gain <= 12:
            raise SoundDesignError(f"track {i} gain_db must be between -48 and +12")
    if voices != 1:
        raise SoundDesignError("exactly one voice track is required")
    if not isinstance(m.get("target_lufs", -14), (int, float)) or not -18 <= m.get("target_lufs", -14) <= -12:
        raise SoundDesignError("target_lufs must be between -18 and -12")
    if not isinstance(m.get("true_peak_db", -1.5), (int, float)) or not -2.0 <= m.get("true_peak_db", -1.5) <= -1.0:
        raise SoundDesignError("true_peak_db must be between -2.0 and -1.0")


def build_command(ffmpeg: str, manifest: dict, root: Path, output: Path) -> list[str]:
    validate_manifest(manifest)
    tracks = manifest["tracks"]
    cmd = [ffmpeg, "-hide_banner", "-y"]
    for track in tracks:
        path = (root / track["path"]).resolve()
        if path != root and root not in path.parents:
            raise SoundDesignError("audio path escapes the job directory")
        if not path.is_file():
            raise SoundDesignError(f"audio asset not found: {track['path']}")
        cmd += ["-i", str(path)]

    voice_index = next(i for i, t in enumerate(tracks) if t["role"] == "voice")
    filters = []
    labels = {}
    beds = []
    for i, track in enumerate(tracks):
        label = f"a{i}"
        delay = track.get("start_ms", 0)
        gain = track.get("gain_db", 0)
        chain = f"[{i}:a]aresample=48000,adelay={delay}|{delay},volume={gain}dB"
        if track["role"] == "voice":
            chain += ",highpass=f=75,equalizer=f=250:t=q:w=1:g=-2,equalizer=f=3200:t=q:w=1:g=2"
            chain += ",acompressor=threshold=0.089:ratio=3:attack=12:release=120:makeup=1"
            chain += "[voice]"
        else:
            chain += f"[bed{i}]"
            beds.append(f"[bed{i}]")
        filters.append(chain)

    if beds:
        filters.append("".join(beds) + f"amix=inputs={len(beds)}:duration=longest:dropout_transition=2[bedmix]")
        filters.append("[bedmix][voice]sidechaincompress=threshold=0.025:ratio=8:attack=25:release=350[ducked]")
        filters.append("[voice][ducked]amix=inputs=2:duration=longest:dropout_transition=2[mix]")
    else:
        filters.append("[voice]anull[mix]")
    filters.append(f"[mix]alimiter=limit=0.89,loudnorm=I={manifest.get('target_lufs', -14)}:TP={manifest.get('true_peak_db', -1.5)}:LRA=9[out]")
    cmd += ["-filter_complex", ";".join(filters), "-map", "[out]", "-c:a", "pcm_s24le", "-ar", "48000", str(output)]
    return cmd


def run(manifest_path: Path) -> dict:
    manifest_path = manifest_path.resolve()
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    validate_manifest(m)
    root = manifest_path.parent.resolve()
    output = root / m.get("output_file", "audio/sound_design_master.wav")
    if output.is_absolute() and root not in output.resolve().parents:
        raise SoundDesignError("output_file must stay inside the job directory")
    if output.exists():
        raise SoundDesignError("refusing to overwrite an existing sound-design master")
    output.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SoundDesignError("ffmpeg executable not found")
    command = build_command(ffmpeg, m, root, output)
    result = subprocess.run(command, capture_output=True, text=True)
    report = {
        "shot_id": m["shot_id"],
        "status": "PASS" if result.returncode == 0 and output.is_file() else "FAIL",
        "output_file": str(output),
        "sample_rate": 48000,
        "roles": [t["role"] for t in m["tracks"]],
        "voice_ducking": any(t["role"] != "voice" for t in m["tracks"]),
        "command": command,
        "stderr_tail": result.stderr[-2500:],
    }
    output.with_suffix(".sound_design.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if report["status"] != "PASS":
        raise SoundDesignError("sound-design render failed; inspect the report")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.manifest), indent=2))


if __name__ == "__main__":
    main()
