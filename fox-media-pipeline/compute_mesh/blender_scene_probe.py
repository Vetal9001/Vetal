"""Run inside Blender: blender -b scene.blend --python blender_scene_probe.py -- manifest.json

This probe only reads the scene and writes a local manifest. It does not upload files.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import bpy


def asset_record(owner: str, item, path_attr: str = "filepath") -> dict:
    raw_path = getattr(item, path_attr, "") or ""
    if not raw_path or raw_path.startswith("<"):
        return {"owner": owner, "name": getattr(item, "name", ""), "path": raw_path, "exists": True, "packed": True}
    absolute = Path(bpy.path.abspath(raw_path))
    packed = getattr(item, "packed_file", None) is not None
    return {
        "owner": owner,
        "name": getattr(item, "name", ""),
        "path": raw_path,
        "exists": absolute.exists(),
        "packed": packed,
    }


def main() -> None:
    try:
        marker = sys.argv.index("--")
        output = Path(sys.argv[marker + 1])
    except (ValueError, IndexError):
        raise SystemExit("Expected: -- manifest.json")

    assets = []
    for owner, collection in (
        ("image", bpy.data.images),
        ("font", bpy.data.fonts),
        ("movieclip", bpy.data.movieclips),
        ("sound", bpy.data.sounds),
        ("volume", bpy.data.volumes),
        ("cache", bpy.data.cache_files),
    ):
        for item in collection:
            assets.append(asset_record(owner, item))

    for item in bpy.data.libraries:
        assets.append(asset_record("library", item))

    missing = [asset for asset in assets if not asset["exists"]]
    unpacked = [asset for asset in assets if asset["exists"] and asset["path"] and not asset["packed"]]

    scene = bpy.context.scene
    project = Path(bpy.data.filepath).resolve()
    manifest = {
        "project_path": str(project),
        "project_size_bytes": project.stat().st_size if project.is_file() else 0,
        "blender_version": bpy.app.version_string,
        "render_engine": scene.render.engine,
        "frame_start": scene.frame_start,
        "frame_end": scene.frame_end,
        "fps": scene.render.fps,
        "resolution_x": scene.render.resolution_x,
        "resolution_y": scene.render.resolution_y,
        "output_format": scene.render.image_settings.file_format,
        "missing_assets": missing,
        "unpacked_assets": unpacked,
        "uses_custom_render_script": False,
        "asset_inventory": assets,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


main()
