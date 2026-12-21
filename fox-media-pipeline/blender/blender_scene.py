"""Blender-side scene builder for the first DARK TRACE proof-of-capability.

The fox/character is deliberately not modelled: no approved NOCT 3D asset
exists in this repository yet. This validates environment, camera, prop
animation, lighting and deterministic image-sequence rendering.
"""
import argparse, json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector

def arguments():
    argv=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    p=argparse.ArgumentParser()
    p.add_argument("--config",required=True); p.add_argument("--output-dir",required=True)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--preview",action="store_true")
    g.add_argument("--final",action="store_true")
    g.add_argument("--package-only",action="store_true")
    return p.parse_args(argv)

def material(name,color,metallic=0.0,roughness=0.75,emission=0.0):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1.0); m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*color,1.0)
    bs.inputs["Metallic"].default_value=metallic; bs.inputs["Roughness"].default_value=roughness
    if emission:
        bs.inputs["Emission Color"].default_value=(*color,1.0)
        bs.inputs["Emission Strength"].default_value=emission
    return m

def cube(name,location,scale,mat,bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=location); o=bpy.context.object
    o.name=name; o.dimensions=scale
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(mat)
    if bevel:
        b=o.modifiers.new("Soft worn edges","BEVEL"); b.width=bevel; b.segments=2
        o.modifiers.new("Weighted corner normals","WEIGHTED_NORMAL")
    return o

def area_light(name,location,energy,color,size,target):
    data=bpy.data.lights.new(name,"AREA"); data.energy=energy; data.color=color
    data.shape="DISK"; data.size=size
    o=bpy.data.objects.new(name,data); bpy.context.collection.objects.link(o); o.location=location
    o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
    return o

def build_scene(cfg,out,preview,package_only=False):
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
    ink=material("Ink | charcoal",(0.012,0.014,0.018),roughness=0.92)
    wall=material("Paper | cold graphite",(0.055,0.060,0.066),roughness=1.0)
    wood=material("Desk | dark stained wood",(0.075,0.043,0.030),roughness=0.82)
    paper=material("Evidence | aged paper",(0.48,0.43,0.34),roughness=1.0)
    red=material("Signal | restrained crimson",(0.38,0.012,0.025),roughness=0.55,emission=0.18)
    brass=material("Hardware | dull brass",(0.24,0.16,0.075),metallic=0.55,roughness=0.42)

    cube("Room | back wall",(0,2.4,2.1),(7.5,0.25,4.4),wall)
    cube("Room | left wall",(-3.7,0,2.1),(0.25,5.0,4.4),ink)
    cube("Room | floor",(0,0,-0.15),(7.5,5.0,0.3),ink)
    cube("Room | ceiling shadow",(0,0,4.35),(7.5,5.0,0.2),ink)
    for x in (-2.9,-2.05,2.55,3.25):
        cube("Archive | upright",(x,2.12,1.8),(0.07,0.32,3.3),brass,0.015)
    for z in (0.55,1.55,2.55,3.45):
        cube("Archive | shelf",(0.1,2.08,z),(6.2,0.55,0.08),wood,0.025)
    for row,z in enumerate((0.93,1.93,2.93)):
        for i,x in enumerate((-2.5,-1.55,-0.6,0.35,1.3,2.25)):
            box=cube("Archive box",(x,1.78,z),(0.65,0.42,0.72),paper if (i+row)%3 else wood,0.025)
            box.rotation_euler[1]=(i%2-0.5)*0.035

    cube("Desk | top",(0,-0.25,0.92),(5.8,2.0,0.16),wood,0.06)
    for x in (-2.55,2.55):
        for y in (-0.85,0.35):
            cube("Desk | leg",(x,y,0.42),(0.14,0.14,0.92),ink,0.025)
    folder=cube("Evidence | case file",(0.15,-0.35,1.035),(1.55,1.05,0.055),paper,0.018)
    folder.rotation_euler[2]=math.radians(-7)
    for frame,x in ((1,-0.85),(cfg["fps"]*cfg["duration_seconds"]*0.42,-0.15),
                    (cfg["fps"]*cfg["duration_seconds"],0.15)):
        folder.location.x=x; folder.keyframe_insert(data_path="location",frame=int(frame))
    cube("Evidence | red seal",(0.4,-0.25,1.071),(0.23,0.23,0.025),red,0.01)

    curve=bpy.data.curves.new("Evidence | crimson thread","CURVE"); curve.dimensions="3D"
    curve.bevel_depth=0.012; curve.bevel_resolution=2
    spline=curve.splines.new("POLY"); spline.points.add(3)
    coords=((-2.0,2.245,2.95,1),(-0.8,2.245,2.35,1),(0.8,2.245,2.72,1),(2.1,2.245,2.05,1))
    for point,co in zip(spline.points,coords): point.co=co
    thread=bpy.data.objects.new("Evidence | red thread",curve); bpy.context.collection.objects.link(thread)
    thread.data.materials.append(red)
    pointer=cube("Desk prop | metal marker",(1.45,-0.62,1.08),(0.82,0.055,0.055),brass,0.02)
    pointer.rotation_euler[2]=math.radians(22)

    area_light("Key | cold archive light",(-2.8,-1.2,3.8),520,(0.58,0.68,0.82),4.0,(0,1,1.2))
    area_light("Rim | crimson",(2.9,1.3,2.8),170,(1.0,0.025,0.045),2.2,(0,0,1.2))
    area_light("Desk | warm practical",(0,-1.0,2.8),120,(1.0,0.68,0.40),1.6,(0,-0.2,0.9))

    bpy.ops.object.empty_add(type="PLAIN_AXES",location=(0,0.7,1.5)); target=bpy.context.object
    target.name="Camera target"
    bpy.ops.object.camera_add(location=(0.2,-7.8,2.55)); cam=bpy.context.object
    cam.name="Camera | portrait move"; cam.data.lens=48
    con=cam.constraints.new(type="TRACK_TO"); con.target=target
    con.track_axis="TRACK_NEGATIVE_Z"; con.up_axis="UP_Y"
    cam.location=(0.45,-8.0,2.65); cam.keyframe_insert(data_path="location",frame=1)
    cam.location=(0.05,-6.9,2.2); cam.keyframe_insert(data_path="location",frame=int(cfg["fps"]*cfg["duration_seconds"]))
    bpy.context.scene.camera=cam

    scene=bpy.context.scene
    engines={e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items}
    scene.render.engine="BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    if cfg["engine"]=="CYCLES":
        scene.render.engine="CYCLES"; scene.cycles.samples=int(cfg["samples"]); scene.cycles.use_denoising=True
    w,h=cfg["resolution"]; scene.render.resolution_x=w; scene.render.resolution_y=h
    scene.render.resolution_percentage=100 if package_only else (25 if preview else 100)
    scene.render.fps=int(cfg["fps"]); scene.frame_start=1
    scene.frame_end=max(1,int(round(cfg["fps"]*cfg["duration_seconds"])))
    scene.render.image_settings.file_format="PNG"; scene.render.image_settings.color_mode="RGB"
    scene.render.image_settings.color_depth="8"; scene.render.film_transparent=False
    scene.render.filepath=str(out/"frame_"); scene.render.image_settings.compression=15
    scene.view_settings.view_transform="Standard"; scene.view_settings.look="Medium High Contrast"
    scene.render.use_file_extension=True
    world=bpy.data.worlds.new("World | deep charcoal") if not bpy.data.worlds else bpy.data.worlds[0]
    scene.world=world; world.use_nodes=True
    world.node_tree.nodes["Background"].inputs["Color"].default_value=(0.006,0.007,0.010,1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value=0.18
    for obj in (cam,folder):
        if obj.animation_data and obj.animation_data.action:
            for fc in obj.animation_data.action.fcurves:
                for key in fc.keyframe_points: key.interpolation="BEZIER"
    scene.frame_set(1); scene["fox_media_shot_id"]=cfg["shot_id"]
    scene["fox_media_preview"]=bool(preview); scene["fox_media_package_only"]=bool(package_only)
    scene["fox_media_seed"]=int(cfg.get("seed",17))
    # Make the .blend portable: embed any external resources before saving.
    bpy.ops.file.pack_all()
    blend_path=out/(cfg["shot_id"]+".blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    if not package_only:
        bpy.ops.render.render(animation=True)
    print(json.dumps({"status":"PACKAGED" if package_only else "RENDERED",
                      "blend_file":str(blend_path),"frame_start":scene.frame_start,
                      "frame_end":scene.frame_end,"fps":scene.render.fps,
                      "resolution":[scene.render.resolution_x,scene.render.resolution_y]}))

def main():
    a=arguments(); cfg=json.loads(Path(a.config).read_text(encoding="utf-8"))
    out=Path(a.output_dir).resolve(); out.mkdir(parents=True,exist_ok=True)
    build_scene(cfg,out,a.preview,a.package_only)

if __name__=="__main__": main()
