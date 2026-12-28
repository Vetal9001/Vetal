#!/usr/bin/env python3
"""Build NOCT's canonical 170 mm ebonite finger-motority tool.

Run:
  blender --background --python build_noct_tactile_tool.py -- --output-dir ./out

Outputs: NOCT_TACTILE_TOOL.blend, NOCT_TACTILE_TOOL.glb, and a PNG preview.
The asset is standalone; hand attachment is exposed through named grip empties.
"""
import argparse
import os
import sys
import bpy
from mathutils import Vector

TOTAL_LENGTH = 0.170
END_WEIGHT_LENGTH = 0.018
PLATE_COUNT = 7
PLATE_DIAMETER = 0.011
PLATE_THICKNESS = 0.0038
CORD_RADIUS = 0.00065
COLLECTION_NAME = "NOCT_TACTILE_TOOL"

def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="./out")
    return parser.parse_args(argv)

def material(name, color, roughness=0.28, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat

def assign(obj, mat):
    obj.data.materials.append(mat)
    return obj

def smooth(obj):
    if obj.type == "MESH":
        for poly in obj.data.polygons:
            poly.use_smooth = True

def bevel(obj, width, segments=4):
    mod = obj.modifiers.new("Soft machined radii", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    obj.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")

def make_rounded_plate(name, x, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, location=(x, 0, 0))
    obj = bpy.context.object
    obj.name = name
    obj.scale = (PLATE_THICKNESS / 2, PLATE_DIAMETER / 2, PLATE_DIAMETER / 2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    smooth(obj)
    assign(obj, mat)
    return obj

def make_end_weight(name, x, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, 0))
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = (END_WEIGHT_LENGTH, 0.014, 0.014)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bevel(obj, 0.0045, 8)
    assign(obj, mat)
    return obj

def make_engraved_letter(x, outward_sign, mat):
    # Shallow contrasting glyph: visual prototype pending a true boolean-cut engraving.
    bpy.ops.object.text_add(location=(x + outward_sign * 0.00025, -0.0001, -0.0032))
    obj = bpy.context.object
    obj.name = "Engraving_L_inlay"
    obj.data.body = "L"
    obj.data.align_x = "CENTER"
    obj.data.align_y = "CENTER"
    obj.data.size = 0.008
    obj.data.extrude = 0.00012
    obj.data.bevel_depth = 0.00004
    obj.data.bevel_resolution = 2
    obj.rotation_euler = (1.5707963, 0.0, outward_sign * 1.5707963)
    assign(obj, mat)
    return obj

def make_cord(x0, x1, mat):
    curve = bpy.data.curves.new("Continuous nylon monofilament", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = CORD_RADIUS
    curve.bevel_resolution = 4
    spline = curve.splines.new("POLY")
    spline.points.add(1)
    spline.points[0].co = (x0, 0, 0, 1)
    spline.points[1].co = (x1, 0, 0, 1)
    obj = bpy.data.objects.new("Monofilament_core", curve)
    bpy.context.collection.objects.link(obj)
    assign(obj, mat)
    return obj

def create_scene(output_dir):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    col = bpy.data.collections.new(COLLECTION_NAME)
    bpy.context.scene.collection.children.link(col)

    ebonite = material("Ebonite | deep graphite black", (0.018, 0.020, 0.023), 0.24, 0.06)
    plate_mat = material("Ebonite | satin tactile plates", (0.030, 0.033, 0.037), 0.31, 0.02)
    cord_mat = material("Monofilament | charcoal", (0.075, 0.078, 0.082), 0.42)
    inlay_mat = material("Engraving | ash grey", (0.30, 0.32, 0.34), 0.48)

    half = TOTAL_LENGTH / 2
    inner_left = -half + END_WEIGHT_LENGTH
    inner_right = half - END_WEIGHT_LENGTH
    make_end_weight("Weighted_end_L", -half + END_WEIGHT_LENGTH / 2, ebonite)
    make_end_weight("Weighted_end_R", half - END_WEIGHT_LENGTH / 2, ebonite)
    make_cord(inner_left, inner_right, cord_mat)

    usable = (inner_right - inner_left) * 0.80
    start = -usable / 2
    step = usable / (PLATE_COUNT - 1)
    for i in range(PLATE_COUNT):
        make_rounded_plate("Ebonite_plate_%02d" % (i + 1), start + i * step, plate_mat)

    make_engraved_letter(-half + END_WEIGHT_LENGTH / 2, -1, inlay_mat)

    for name, x in (("GRIP_LEFT", -half + END_WEIGHT_LENGTH / 2),
                    ("GRIP_RIGHT", half - END_WEIGHT_LENGTH / 2),
                    ("CORD_CENTER", 0.0)):
        empty = bpy.data.objects.new(name, None)
        empty.empty_display_type = "SPHERE"
        empty.empty_display_size = 0.003
        empty.location = (x, 0, 0)
        col.objects.link(empty)

    # Move generated prop geometry into its dedicated collection.
    for obj in list(bpy.context.scene.objects):
        if obj.name not in col.objects:
            for old in list(obj.users_collection):
                old.objects.unlink(obj)
            col.objects.link(obj)

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 700
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.world.color = (0.012, 0.013, 0.016)

    bpy.ops.object.camera_add(location=(0, -0.31, 0.105))
    camera = bpy.context.object
    camera.name = "Preview_Camera"
    camera.rotation_euler = (Vector((0, 0, 0)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 0.235
    scene.camera = camera

    for name, location, energy, size in (
        ("Key", (-0.08, -0.16, 0.18), 260, 0.16),
        ("Fill", (0.12, -0.04, 0.04), 110, 0.12),
        ("Rim", (0.02, 0.10, 0.13), 320, 0.10),
    ):
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.name = "Preview_" + name
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        light.rotation_euler = (Vector((0, 0, 0)) - light.location).to_track_quat("-Z", "Y").to_euler()

    os.makedirs(output_dir, exist_ok=True)
    blend_path = os.path.join(output_dir, "NOCT_TACTILE_TOOL.blend")
    glb_path = os.path.join(output_dir, "NOCT_TACTILE_TOOL.glb")
    png_path = os.path.join(output_dir, "NOCT_TACTILE_TOOL_PREVIEW.png")
    scene.render.filepath = png_path
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)

    bpy.ops.object.select_all(action="DESELECT")
    for obj in col.objects:
        if obj.type in {"MESH", "CURVE", "FONT"}:
            obj.select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects.get("Weighted_end_L")
    bpy.ops.export_scene.gltf(filepath=glb_path, export_format="GLB", use_selection=True)
    bpy.ops.render.render(write_still=True)
    print("NOCT_TACTILE_TOOL_BUILD_OK")
    print("TOTAL_LENGTH_M=%.3f" % TOTAL_LENGTH)
    print("PLATE_COUNT=%d" % PLATE_COUNT)
    print("OUTPUT_BLEND=%s" % blend_path)
    print("OUTPUT_GLB=%s" % glb_path)
    print("OUTPUT_PREVIEW=%s" % png_path)

if __name__ == "__main__":
    create_scene(parse_args().output_dir)
