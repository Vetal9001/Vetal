"""Validate a Blender probe manifest before a SheepIt upload is considered."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

MAX_PROJECT_BYTES = 2 * 1024 * 1024 * 1024
SUPPORTED_ENGINES = {"BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES", "BLENDER_WORKBENCH"}


def validate_manifest(manifest: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    project = Path(str(manifest.get("project_path", "")))
    if not project.is_file() or project.suffix.lower() != ".blend":
        errors.append("project_path must point to an existing .blend file")
    elif project.stat().st_size <= 0 or project.stat().st_size > MAX_PROJECT_BYTES:
        errors.append("project file must be non-empty and no larger than 2 GiB")

    engine = manifest.get("render_engine")
    if engine not in SUPPORTED_ENGINES:
        errors.append("render engine is not in the SheepIt preflight allowlist")

    if int(manifest.get("frame_end", 0)) < int(manifest.get("frame_start", 0)):
        errors.append("frame_end must be greater than or equal to frame_start")
    if int(manifest.get("fps", 0)) != 60:
        errors.append("project does not meet the FOX MEDIA 60 FPS target")

    resolution_x = int(manifest.get("resolution_x", 0))
    resolution_y = int(manifest.get("resolution_y", 0))
    if (resolution_x, resolution_y) != (1080, 1920):
        errors.append("project does not meet the FOX MEDIA 1080x1920 portrait target")

    missing = manifest.get("missing_assets", [])
    unpacked = manifest.get("unpacked_assets", [])
    if missing:
        errors.append("project has missing external assets")
    if unpacked:
        errors.append("project contains external assets that are not packed")

    if manifest.get("uses_custom_render_script", False):
        errors.append("SheepIt does not execute arbitrary owner render scripts")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    errors = validate_manifest(manifest)
    result = {"eligible_for_manual_review": not errors, "errors": errors,
              "note": "Preflight is not provider authorization and does not upload anything."}
    print(json.dumps(result, indent=2))
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
