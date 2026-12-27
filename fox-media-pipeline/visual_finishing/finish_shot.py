#!/usr/bin/env python3
"""Deterministic post-Blender finishing baseline and AI adapter contract.

The baseline is deliberately non-generative: it preserves frame count and can
apply a restrained, reproducible grade. Generative enhancement is a separately
registered adapter and is not falsely represented as connected here.
"""
from __future__ import annotations
import argparse, hashlib, json, shutil, subprocess
from pathlib import Path
from typing import Protocol

class FinishingError(RuntimeError): pass

class AIVisualAdapter(Protocol):
    name: str
    version: str
    def enhance_shot(self, source_manifest: dict, conditioning: dict, output_dir: Path) -> dict: ...

def sha256(path: Path) -> str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def validate_manifest(m: dict) -> None:
    required=("shot_id","fps","frame_count","width","height","input_dir","input_pattern","output_dir")
    missing=[k for k in required if k not in m]
    if missing: raise FinishingError("missing manifest fields: "+", ".join(missing))
    if m["fps"] != 60: raise FinishingError("FOX MEDIA finishing requires native 60 fps")
    if m["width"] < 1080 or m["height"] < 1920 or m["width"]*16 != m["height"]*9:
        raise FinishingError("source must be at least 1080x1920 portrait 9:16")
    if not isinstance(m["frame_count"],int) or m["frame_count"]<1:
        raise FinishingError("frame_count must be a positive integer")
    if not m["shot_id"] or "/" in m["shot_id"] or ".." in m["shot_id"]:
        raise FinishingError("unsafe shot_id")

def build_ffmpeg_command(ffmpeg: str, manifest: dict, input_dir: Path, output_dir: Path) -> list[str]:
    # Only a fixed filter chain is permitted. No user-provided raw filter expressions.
    pattern=manifest.get("input_pattern","frame_%06d.png")
    if Path(pattern).name != pattern or "%" not in pattern:
        raise FinishingError("input_pattern must be a filename pattern, not a path")
    src=str(input_dir/pattern); dst=str(output_dir/"frame_%06d.png")
    grade=manifest.get("grade",{})
    contrast=float(grade.get("contrast",1.04)); saturation=float(grade.get("saturation",0.94))
    brightness=float(grade.get("brightness",0.0))
    if not (0.85<=contrast<=1.2 and 0.75<=saturation<=1.15 and -0.08<=brightness<=0.08):
        raise FinishingError("grade values outside safe bounds")
    vf=f"eq=contrast={contrast:.4f}:saturation={saturation:.4f}:brightness={brightness:.4f},vignette=PI/5"
    return [ffmpeg,"-hide_banner","-y","-framerate",str(manifest["fps"]),"-start_number",
            str(int(manifest.get("start_number",1))),"-i",src,"-vf",vf,"-frames:v",
            str(manifest["frame_count"]),"-fps_mode","passthrough",dst]

def run_baseline(manifest_path: Path) -> dict:
    m=json.loads(manifest_path.read_text(encoding="utf-8")); validate_manifest(m)
    inp=(manifest_path.parent/m["input_dir"]).resolve()
    out=(manifest_path.parent/m["output_dir"]).resolve(); out.mkdir(parents=True,exist_ok=True)
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: raise FinishingError("ffmpeg executable not found")
    cmd=build_ffmpeg_command(ffmpeg,m,inp,out)
    result=subprocess.run(cmd,capture_output=True,text=True)
    report={"shot_id":m["shot_id"],"adapter":"ffmpeg-deterministic-baseline","status":"PASS" if result.returncode==0 else "FAIL",
            "source_manifest_sha256":sha256(manifest_path),"command":cmd,"return_code":result.returncode,
            "stderr_tail":result.stderr[-3000:],"expected_frames":m["frame_count"],
            "ai_generation":"NOT_CONNECTED","temporal_consistency":"NOT_RUN"}
    (out/"finishing_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    if result.returncode: raise FinishingError("FFmpeg finishing failed; see finishing_report.json")
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("manifest",type=Path)
    a=p.parse_args(); print(json.dumps(run_baseline(a.manifest),indent=2))
if __name__=="__main__": main()
