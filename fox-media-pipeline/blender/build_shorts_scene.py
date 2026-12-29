#!/usr/bin/env python3
"""Build a deterministic vertical DARK TRACE shot from the real NOCT .blend asset.

Run:
  blender --background /path/to/NOCT_BLOCKOUT_RIG_v0.blend --python build_shot.py -- \
    --output build/shot01 --frames 144 --preview-percent 50

This adapter deliberately opens the supplied native NOCT scene. It never substitutes
a PNG, external character, or generated image plane. Output is an image sequence plus
a manifest; FFmpeg finishing remains a separate downstream stage.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def arguments():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--frames", type=int, default=144)
    parser.add_argument("--fps", type=int, default=60)
    parser.add_argument("--width", type=int, default=1080)
    parser.add_argument("--height", type=int, default=1920)
    parser.add_argument("--preview-percent", type=int, default=100)
    parser.add_argument("--camera-distance", type=float, default=6.8)
    return parser.parse_args(argv)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def require_noct():
    armatures = [o for o in bpy.data.objects if o.type == "ARMATURE" and o.name.startswith("NOCT_RIG")]
    if len(armatures) != 1:
        raise RuntimeError(f"Expected exactly one native NOCT armature, found {len(armatures)}")
    arm = armatures[0]
    if arm.get("asset_name") != "NOCT" or not str(arm.get("asset_status", "")).startswith("BLOCKOUT_RIG_V0"):
        raise RuntimeError("Input is not the expected original NOCT blockout asset")
    bound = [o for o in bpy.data.objects if o.get("noct_part") is True]
    if len(bound) < 30:
        raise RuntimeError(f"NOCT geometry integrity check failed: only {len(bound)} bound parts")
    return arm, bound


def material(name, color, roughness=0.8, metallic=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def add_area(name, location, target, energy, color, size):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.shape = "DISK"
    data.size = size
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    aim(obj, target)
    return obj


def main():
    args = arguments()
    if args.frames < 2 or args.fps != 60:
        raise ValueError("frames must be >= 2 and production fps must be exactly 60")
    if (args.width, args.height) != (1080, 1920):
        raise ValueError("DARK TRACE master frame must be 1080x1920")
    if not 1 <= args.preview_percent <= 100:
        raise ValueError("preview-percent must be between 1 and 100")

    arm, noct_parts = require_noct()
    output = Path(args.output).resolve()
    frames_dir = output / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    scene = bpy.context.scene
    # Blender 5.0 renamed the EEVEE identifier back to BLENDER_EEVEE.
    # Detect the installed enum instead of hard-coding a version-specific value.
    engine_ids = {item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items}
    for engine_id in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES"):
        if engine_id in engine_ids:
            scene.render.engine = engine_id
            break
    else:
        raise RuntimeError(f"No supported render engine found: {sorted(engine_ids)}")
    scene.render.resolution_x = args.width
    scene.render.resolution_y = args.height
    scene.render.resolution_percentage = args.preview_percent
    scene.render.fps = args.fps
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.render.filepath = str(frames_dir / "frame_")
    scene.frame_start = 1
    scene.frame_end = args.frames
    # Frames restored from an earlier run are kept; only the missing ones are rendered.
    scene.render.use_overwrite = False

    # Vertical portrait camera: real 3D camera, not a character image plane.
    camera = bpy.data.objects.get("FOX | Shorts camera")
    if camera is None:
        camera_data = bpy.data.cameras.new("FOX | Shorts camera")
        camera = bpy.data.objects.new("FOX | Shorts camera", camera_data)
        bpy.context.collection.objects.link(camera)
    camera.location = (2.55, -args.camera_distance, 2.15)
    aim(camera, (0.0, 0.0, 1.28))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 3.35
    scene.camera = camera

    # Controlled noir stage. Existing NOCT mesh and rig remain untouched.
    world = scene.world or bpy.data.worlds.new("FOX | Noir World")
    scene.world = world
    world.color = (0.012, 0.014, 0.020)
    add_area("FOX | Key softbox", (3.0, -3.5, 4.0), (0, 0, 1.3), 520, (0.68, 0.77, 1.0), 4.0)
    add_area("FOX | Crimson rim", (-3.0, 1.0, 3.0), (0, 0, 1.4), 680, (1.0, 0.10, 0.14), 2.5)
    add_area("FOX | Front fill", (-2.0, -3.0, 1.8), (0, 0, 1.3), 160, (0.55, 0.62, 0.75), 3.0)

    # Reuse native NOCT smoke-test action where present; do not claim full acting.
    if arm.animation_data and arm.animation_data.action:
        action = arm.animation_data.action
        scene.frame_set(1)
        # Keep the available motion inside the requested duration by repeating the
        # authored 48-frame blockout action through NLA when the shot is longer.
        track = arm.animation_data.nla_tracks.new()
        strip = track.strips.new("NOCT | authored blockout motion", 1, action)
        strip.repeat = max(1.0, args.frames / max(1, action.frame_range[1] - action.frame_range[0] + 1))
        arm.animation_data.action = None

    # A clean, dark studio floor; reuse existing floor if present.
    floor = bpy.data.objects.get("FOX | Shorts floor")
    if floor is None:
        bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0))
        floor = bpy.context.object
        floor.name = "FOX | Shorts floor"
        floor.data.materials.append(material("FOX | Charcoal floor", (0.008, 0.010, 0.015)))

    scene.render.filepath = str(frames_dir / "frame_")
    scene.frame_set(1)
    blend_path = output / "FOX_SHORTS_SCENE.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    bpy.ops.render.render(animation=True)
    produced = sorted(frames_dir.glob("frame_*.png"))
    if len(produced) != args.frames:
        raise RuntimeError(f"Render count mismatch: expected {args.frames}, got {len(produced)}")

    manifest = {
        "schema": "fox.media.shot-manifest.v1",
        "status": "RENDERED_BLOCKOUT_CHARACTER",
        "character": "NOCT",
        "character_asset_status": arm.get("asset_status"),
        "character_source": "native_blender_armature_and_mesh_parts",
        "png_substitute": False,
        "external_character": False,
        "resolution": [args.width, args.height],
        "fps": args.fps,
        "frames_expected": args.frames,
        "frames_rendered": len(produced),
        "duration_seconds": round(args.frames / args.fps, 3),
        "preview_percent": args.preview_percent,
        "scene_file": blend_path.name,
        "scene_sha256": sha256(blend_path),
        "frame_pattern": "frames/frame_####.png",
        "first_frame_sha256": sha256(produced[0]),
        "last_frame_sha256": sha256(produced[-1]),
        "limitations": [
            "Input NOCT is BLOCKOUT_RIG_V0, not production-ready.",
            "This adapter renders existing authored blockout motion only.",
            "Facial phonemes, production skin deformation, foot IK and final groom are not certified."
        ]
    }
    manifest_path = output / "shot_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
