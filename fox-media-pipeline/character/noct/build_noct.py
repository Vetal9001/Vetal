import bpy
import math
import os
from mathutils import Vector

# NOCT original procedural Blender blockout. No external meshes or image planes.
# Status is deliberately BLOCKOUT_RIG_V0: rigid-part skinning, not final deformation rig.

OUT = os.environ.get("NOCT_OUTPUT_DIR", "build/noct")
os.makedirs(OUT, exist_ok=True)

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.armatures, bpy.data.actions):
    pass

def mat(name, color, roughness=0.72, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*color, 1)
    bs.inputs["Roughness"].default_value = roughness
    bs.inputs["Metallic"].default_value = metallic
    return m

INK = mat("NOCT | ink-black", (0.025, 0.028, 0.034), 0.82)
GRAPHITE = mat("NOCT | graphite", (0.075, 0.082, 0.095), 0.78)
ASH = mat("NOCT | cold ash", (0.34, 0.37, 0.41), 0.9)
PAPER = mat("NOCT | aged-paper eyes", (0.72, 0.65, 0.49), 0.38)
CRIMSON = mat("NOCT | muted crimson", (0.32, 0.025, 0.035), 0.52)
DARK = mat("NOCT | inner ear", (0.10, 0.018, 0.026), 0.9)

parts = []

def uv(name, loc, scale, material, bone, seg=24, rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(material)
    for polygon in o.data.polygons:
        polygon.use_smooth = True
    parts.append((o, bone))
    return o

def capsule(name, a, b, radius, material, bone, depth_scale=1.0):
    mid = (Vector(a) + Vector(b)) * 0.5
    direction = Vector(b) - Vector(a)
    o = uv(name, mid, (radius, radius * depth_scale, direction.length * 0.5 + radius * 0.35), material, bone)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = direction.to_track_quat("Z", "Y")
    return o

def cone_between(name, base, tip, radius, material, bone, vertices=24):
    direction = Vector(tip) - Vector(base)
    mid = (Vector(base) + Vector(tip)) * 0.5
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius, radius2=0.025, depth=direction.length, location=mid)
    o = bpy.context.object
    o.name = name
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = direction.to_track_quat("Z", "Y")
    o.data.materials.append(material)
    for polygon in o.data.polygons:
        polygon.use_smooth = True
    parts.append((o, bone))
    return o

# Body proportions: tall, lean, upright, approximately 1.93 Blender units.
uv("NOCT | pelvis", (0, 0, 0.98), (0.22, 0.155, 0.22), GRAPHITE, "pelvis")
uv("NOCT | torso", (0, 0, 1.37), (0.275, 0.165, 0.46), INK, "spine")
uv("NOCT | sternum plane", (0, -0.132, 1.52), (0.19, 0.042, 0.22), GRAPHITE, "spine")
uv("NOCT | neck", (0, 0, 1.79), (0.12, 0.12, 0.20), ASH, "neck")
uv("NOCT | cranium", (0, -0.005, 2.02), (0.235, 0.205, 0.27), INK, "head")
uv("NOCT | cheek L", (-0.135, -0.115, 1.96), (0.105, 0.115, 0.125), GRAPHITE, "head")
uv("NOCT | cheek R", (0.135, -0.115, 1.96), (0.105, 0.115, 0.125), GRAPHITE, "head")
uv("NOCT | muzzle bridge", (0, -0.235, 1.985), (0.085, 0.19, 0.085), ASH, "head")
uv("NOCT | muzzle taper", (0, -0.385, 1.935), (0.078, 0.205, 0.062), GRAPHITE, "jaw")
uv("NOCT | nose", (0, -0.565, 1.945), (0.052, 0.042, 0.032), INK, "jaw")
uv("NOCT | jaw", (0, -0.17, 1.84), (0.13, 0.13, 0.075), INK, "jaw")

# Distinctive long ears; left ear has a V-notch cut represented by two separated tapered lobes.
cone_between("NOCT | left ear outer", (-0.14, 0.0, 2.16), (-0.24, 0.015, 2.55), 0.105, INK, "ear.L")
cone_between("NOCT | left ear inner", (-0.14, -0.068, 2.20), (-0.23, -0.038, 2.48), 0.045, DARK, "ear.L")
cone_between("NOCT | right ear", (0.14, 0.0, 2.16), (0.22, 0.015, 2.57), 0.105, INK, "ear.R")
cone_between("NOCT | right ear inner", (0.14, -0.068, 2.20), (0.21, -0.038, 2.49), 0.045, DARK, "ear.R")
# The notch is a deliberate open V at the left ear tip, not a texture decal.
uv("NOCT | left ear notch shadow", (-0.245, -0.028, 2.505), (0.035, 0.025, 0.025), DARK, "ear.L")

# Eyes sit forward (-Y), with aged-paper sclera and narrow crimson pupils.
for side, x in (("L", -0.092), ("R", 0.092)):
    uv(f"NOCT | eye {side}", (x, -0.188, 2.055), (0.052, 0.035, 0.043), PAPER, "head", 20, 12)
    uv(f"NOCT | crimson pupil {side}", (x, -0.220, 2.055), (0.013, 0.012, 0.034), CRIMSON, "head", 16, 10)

# Shoulders, arms, articulated palms and five fingers per hand.
for side, s in (("L", -1), ("R", 1)):
    uv(f"NOCT | shoulder {side}", (s*0.32, 0, 1.67), (0.135, 0.14, 0.15), GRAPHITE, f"upper_arm.{side}")
    capsule(f"NOCT | upper arm {side}", (s*0.39, 0, 1.62), (s*0.48, -0.005, 1.28), 0.095, INK, f"upper_arm.{side}")
    uv(f"NOCT | elbow {side}", (s*0.48, -0.005, 1.27), (0.085, 0.085, 0.09), ASH, f"forearm.{side}")
    capsule(f"NOCT | forearm {side}", (s*0.48, -0.005, 1.25), (s*0.51, -0.055, 0.98), 0.073, GRAPHITE, f"forearm.{side}")
    uv(f"NOCT | palm {side}", (s*0.515, -0.075, 0.91), (0.095, 0.055, 0.105), ASH, f"hand.{side}")
    # Four long fingers fan naturally from the palm; thumb is separately opposable.
    for fi in range(4):
        spread = (fi - 1.5) * 0.036
        start = (s*0.515 + spread, -0.09, 0.87)
        end = (s*0.515 + spread*1.45, -0.105, 0.735 + abs(fi-1.5)*0.012)
        mid = (Vector(start) + Vector(end)) * 0.5
        bone = f"finger{fi+1}.{side}"
        capsule(f"NOCT | finger {fi+1} {side}", start, mid, 0.020, ASH, bone)
        capsule(f"NOCT | fingertip {fi+1} {side}", mid, end, 0.017, ASH, bone)
    thumb_start = (s*0.455, -0.095, 0.905)
    thumb_mid = (s*0.405, -0.12, 0.855)
    thumb_end = (s*0.385, -0.13, 0.805)
    capsule(f"NOCT | thumb {side}", thumb_start, thumb_mid, 0.024, ASH, f"thumb.{side}")
    capsule(f"NOCT | thumb tip {side}", thumb_mid, thumb_end, 0.020, ASH, f"thumb.{side}")
    # Legs and feet; feet point forward.
    uv(f"NOCT | hip {side}", (s*0.16, 0, 0.94), (0.125, 0.13, 0.16), GRAPHITE, f"thigh.{side}")
    capsule(f"NOCT | thigh {side}", (s*0.16, 0, 0.91), (s*0.17, 0.015, 0.52), 0.115, INK, f"thigh.{side}")
    uv(f"NOCT | knee {side}", (s*0.17, -0.005, 0.50), (0.09, 0.10, 0.095), ASH, f"shin.{side}")
    capsule(f"NOCT | shin {side}", (s*0.17, 0.01, 0.48), (s*0.17, 0.015, 0.13), 0.075, GRAPHITE, f"shin.{side}")
    uv(f"NOCT | foot {side}", (s*0.17, -0.105, 0.085), (0.105, 0.22, 0.075), INK, f"foot.{side}")

# Long tapered segmented tail, articulated at the base.
tail_points = [(0.0, 0.13, 1.12), (0.0, 0.34, 1.03), (0.0, 0.55, 0.91), (0.0, 0.73, 0.78), (0.0, 0.90, 0.69)]
for i in range(4):
    capsule(f"NOCT | tail segment {i+1}", tail_points[i], tail_points[i+1], 0.105 - i*0.014, GRAPHITE if i < 3 else ASH, f"tail.{i+1}", 0.95)
uv("NOCT | tail tip", tail_points[-1], (0.07, 0.085, 0.09), ASH, "tail.4")

# Signature finger-motority beads: small loop at the right hand, with L-marked weighted end.
capsule("NOCT | motority cord", (0.60, -0.12, 0.88), (0.72, -0.12, 0.82), 0.008, CRIMSON, "hand.R")
uv("NOCT | ebonite bead A", (0.60, -0.12, 0.88), (0.035, 0.025, 0.035), INK, "hand.R")
uv("NOCT | weighted L bead", (0.72, -0.12, 0.82), (0.045, 0.03, 0.045), INK, "hand.R")

# Armature: real editable bone hierarchy; each blockout mesh part is bound to its named bone.
arm_data = bpy.data.armatures.new("NOCT | articulated skeleton")
arm = bpy.data.objects.new("NOCT_RIG_v0", arm_data)
bpy.context.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
arm.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
bones = {}
def bone(name, head, tail, parent=None, connected=False):
    b = arm_data.edit_bones.new(name)
    b.head, b.tail = head, tail
    if parent:
        b.parent = bones[parent]
        b.use_connect = connected
    bones[name] = b

bone("root", (0,0,0.05), (0,0,0.35))
bone("pelvis", (0,0,0.85), (0,0,1.08), "root")
bone("spine", (0,0,1.08), (0,0,1.70), "pelvis")
bone("neck", (0,0,1.70), (0,0,1.88), "spine")
bone("head", (0,0,1.88), (0,0,2.18), "neck")
bone("jaw", (0,-0.10,1.91), (0,-0.30,1.83), "head")
for side, s in (("L",-1),("R",1)):
    bone(f"ear.{side}", (s*.14,0,2.13), (s*.22,0,2.52), "head")
    bone(f"upper_arm.{side}", (s*.28,0,1.68), (s*.48,0,1.28), "spine")
    bone(f"forearm.{side}", (s*.48,0,1.28), (s*.51,-.05,.98), f"upper_arm.{side}")
    bone(f"hand.{side}", (s*.51,-.05,.98), (s*.515,-.08,.86), f"forearm.{side}")
    for fi in range(4):
        x=s*.515+(fi-1.5)*.036
        bone(f"finger{fi+1}.{side}", (x,-.08,.88), (x,-.10,.77), f"hand.{side}")
    bone(f"thumb.{side}", (s*.455,-.08,.91), (s*.385,-.13,.805), f"hand.{side}")
    bone(f"thigh.{side}", (s*.16,0,.98), (s*.17,0,.51), "pelvis")
    bone(f"shin.{side}", (s*.17,0,.51), (s*.17,0,.13), f"thigh.{side}")
    bone(f"foot.{side}", (s*.17,0,.13), (s*.17,-.20,.08), f"shin.{side}")
for i in range(4):
    bone(f"tail.{i+1}", tail_points[i], tail_points[i+1], "pelvis" if i==0 else f"tail.{i}")
bpy.ops.object.mode_set(mode="OBJECT")

for obj, bone_name in parts:
    obj.parent = arm
    mod = obj.modifiers.new("NOCT armature binding", "ARMATURE")
    mod.object = arm
    vg = obj.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    obj["noct_part"] = True
    obj["bound_bone"] = bone_name

arm["asset_name"] = "NOCT"
arm["asset_status"] = "BLOCKOUT_RIG_V0_IMPROVED"
arm["canon"] = "T1 VELVET base / T2 PLUSH closeup; Ink Noir; no clothing"
arm["height_m"] = 1.93
arm["limitations"] = "Rigid-part blockout binding; final skin weights, facial shape keys, phonemes, IK and groom remain pending"

# Simple studio stage and lighting.
ground_mat = mat("Studio | charcoal", (0.012,0.014,0.019), 0.95)
bpy.ops.mesh.primitive_plane_add(size=200, location=(0,0,0))
ground=bpy.context.object
ground.name="STUDIO | ground"
ground.data.materials.append(ground_mat)
world=bpy.context.scene.world
world.color=(0.025,0.025,0.03)

def area(name, loc, power, size, color, target):
    bpy.ops.object.light_add(type="AREA", location=loc)
    l=bpy.context.object
    l.name=name
    l.data.energy=power
    l.data.shape="DISK"
    l.data.size=size
    l.data.color=color
    l.rotation_euler=(Vector(target)-l.location).to_track_quat("-Z","Y").to_euler()
area("Key | cold softbox", (3,-4,4), 480, 4, (0.72,0.80,1.0), (0,0,1.3))
area("Rim | muted crimson", (-3,1,3), 650, 3, (1.0,0.12,0.16), (0,0,1.4))
area("Fill | ash", (-2,-3,1.8), 180, 3, (0.55,0.62,0.75), (0,0,1.3))

bpy.ops.object.camera_add(location=(3.25,-6.8,2.55))
cam=bpy.context.object
cam.name="NOCT | portrait camera"
cam.rotation_euler=(Vector((0,0,1.32))-cam.location).to_track_quat("-Z","Y").to_euler()
cam.data.type="ORTHO"
cam.data.ortho_scale=3.25
scene=bpy.context.scene
scene.camera=cam
engine_ids = [item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items]
scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engine_ids else "BLENDER_EEVEE"
if hasattr(scene, "eevee"):
    scene.eevee.taa_render_samples = 64
scene.render.resolution_x=1080
scene.render.resolution_y=1920
scene.render.resolution_percentage=55
scene.render.image_settings.file_format="PNG"
scene.render.film_transparent=False
scene.view_settings.view_transform="AgX"
scene.render.filepath=os.path.join(OUT,"noct_blockout_preview.png")

# Test pose action: subtle head turn and tail articulation, not a finished acting library.
arm.animation_data_create()
action=bpy.data.actions.new("NOCT | rig smoke test")
arm.animation_data.action=action
for frame, angle in ((1,0.0),(24,math.radians(8)),(48,0.0)):
    pb=arm.pose.bones.get("head")
    pb.rotation_mode="XYZ"
    pb.rotation_euler[2]=angle
    pb.keyframe_insert(data_path="rotation_euler", index=2, frame=frame, group="Head")
    tb=arm.pose.bones.get("tail.2")
    tb.rotation_mode="XYZ"
    tb.rotation_euler[0]=math.radians(-5 if frame==24 else 0)
    tb.keyframe_insert(data_path="rotation_euler", index=0, frame=frame, group="Tail")
scene.frame_start=1
scene.frame_end=48
scene.frame_set(1)

# Save native editable scene and render a visual proof.
blend_path=os.path.join(OUT,"NOCT_BLOCKOUT_RIG_v0.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
bpy.ops.render.render(write_still=True)

# Machine-readable smoke report.
report={
    "asset":"NOCT",
    "status":"BLOCKOUT_RIG_V0",
    "blend":os.path.basename(blend_path),
    "mesh_parts":len(parts),
    "armature_bones":len(arm_data.bones),
    "actions":[a.name for a in bpy.data.actions],
    "render":"noct_blockout_preview.png",
    "limitations":["rigid-part binding; no final deformation weights","no facial shape keys or phoneme system","no IK/FK controls or foot contact solver","no production fur groom or final materials","not approved as final NOCT hero"]
}
import json
with open(os.path.join(OUT,"asset_report.json"),"w",encoding="utf-8") as f:
    json.dump(report,f,indent=2)
print(json.dumps(report,indent=2))
