#!/usr/bin/env python3
"""FOX BLENDER MODULE: deterministic headless shot builder/renderer.

Blender is external free software. This wrapper does not download it or
provision paid compute. Package-only mode creates a portable .blend without
rendering; preview/final modes write image sequences.
"""
from __future__ import annotations
import argparse, json, shutil, subprocess
from pathlib import Path
from typing import Any

DEFAULTS = {"shot_id":"DT-BLENDER-001","duration_seconds":4.0,"fps":60,
            "resolution":[1080,1920],"engine":"EEVEE","samples":32,
            "output_dir":"output/DT-BLENDER-001","seed":17}

def load_config(path: Path) -> dict[str, Any]:
    cfg = {**DEFAULTS, **json.loads(path.read_text(encoding="utf-8"))}
    validate_config(cfg)
    return cfg

def validate_config(cfg: dict[str, Any]) -> None:
    if not isinstance(cfg.get("shot_id"), str) or not cfg["shot_id"].strip():
        raise ValueError("shot_id must be a non-empty string")
    d = cfg.get("duration_seconds")
    if not isinstance(d,(int,float)) or isinstance(d,bool) or not 0.1 <= d <= 60:
        raise ValueError("duration_seconds must be between 0.1 and 60")
    fps = cfg.get("fps")
    if not isinstance(fps,int) or isinstance(fps,bool) or fps not in (24,25,30,50,60):
        raise ValueError("fps must be one of 24, 25, 30, 50, 60")
    res = cfg.get("resolution")
    if not isinstance(res,list) or len(res)!=2 or any(not isinstance(v,int) or isinstance(v,bool) or v<256 for v in res):
        raise ValueError("resolution must be [width, height] with integer dimensions >= 256")
    if res[1] <= res[0]:
        raise ValueError("portrait output is required: height must exceed width")
    if cfg.get("engine") not in ("EEVEE","CYCLES"):
        raise ValueError("engine must be EEVEE or CYCLES")
    if not isinstance(cfg.get("samples"),int) or cfg["samples"]<1:
        raise ValueError("samples must be a positive integer")

def resolve_blender(explicit: str|None) -> str:
    candidate = explicit or shutil.which("blender")
    if not candidate:
        raise FileNotFoundError("Blender executable not found. Install the official free Blender build on a machine/runtime you control, then pass --blender /path/to/blender. This script does not install software or provision compute.")
    return str(Path(candidate).expanduser()) if "/" in candidate else candidate

def build_command(blender: str, scene_script: Path, config_path: Path, output_dir: Path,
                  preview: bool, package_only: bool=False) -> list[str]:
    mode="--package-only" if package_only else ("--preview" if preview else "--final")
    return [blender,"--background","--factory-startup","--python",str(scene_script),
            "--","--config",str(config_path),"--output-dir",str(output_dir),mode]

def main() -> int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("config",type=Path); p.add_argument("--blender")
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--preview",action="store_true")
    mode.add_argument("--package-only",action="store_true")
    p.add_argument("--output-dir",type=Path)
    a=p.parse_args()
    config_path=a.config.resolve(); cfg=load_config(config_path)
    blender=resolve_blender(a.blender)
    out=(a.output_dir or Path(cfg["output_dir"])).resolve(); out.mkdir(parents=True,exist_ok=True)
    scene_script=Path(__file__).with_name("blender_scene.py").resolve()
    cmd=build_command(blender,scene_script,config_path,out,a.preview,a.package_only)
    manifest={"shot_id":cfg["shot_id"],"config":cfg,"preview":a.preview,
              "package_only":a.package_only,"output_dir":str(out),"command":cmd,
              "status":"RUNNING","note":"Package-only creates a portable .blend but does not render. Preview/final modes render image sequences; final MP4 assembly and FOX QC remain separate required stages."}
    mp=out/"render_manifest.json"; mp.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    result=subprocess.run(cmd,check=False)
    manifest["status"]="PASS" if result.returncode==0 else "FAIL"
    manifest["return_code"]=result.returncode
    mp.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    return result.returncode

if __name__=="__main__":
    raise SystemExit(main())
