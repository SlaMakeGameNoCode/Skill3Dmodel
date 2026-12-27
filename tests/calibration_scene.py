"""Deterministic local Blender calibration target. All distances are in image pixels (128 px / unit)."""
from pathlib import Path
import sys
import json
import bpy
import math
import numpy as np
from types import SimpleNamespace
from mathutils import Vector
scripts, target = map(Path, sys.argv[sys.argv.index("--")+1:])
sys.path.insert(0,str(scripts))
from blender_review import flat_material
from silhouette_check import render_side

target.mkdir(parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine="CYCLES"
scene.cycles.device="CPU"
def block(name,box,front,back,color):
    x,y,X,Y=box
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x+X-256)/256,(front+back)/256,(576-y-Y)/256))
    obj=bpy.context.object
    obj.name=name
    obj.dimensions=((X-x)/128,(back-front)/128,(Y-y)/128)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(flat_material(name,color))
    return obj
def save(name):
    path=target/(name+".blend")
    if path.exists():raise FileExistsError(path)
    bpy.ops.wm.save_as_mainfile(filepath=str(path),copy=True)
bpy.ops.object.camera_add(location=(0,-6,1),rotation=(math.pi/2,0,0))
cam=bpy.context.object
cam.name="Measured"
cam.data.lens=86.4
cam.data.sensor_fit="HORIZONTAL"
scene.camera=cam
head=block("Shell",(74,56,182,120),-32,32,(.73,.57,.36))
eye=block("Sight",(94,72,162,88),-36,-32,(.1,.22,.32))
save("head")
hair=block("Crest",(78,32,178,56),-24,24,(.8,.24,.09))
save("hair")
body=block("Post",(88,120,168,288),-24,24,(.09,.33,.18))
save("body")
cloth=block("Cover",(78,134,178,186),-32,-24,(.1,.2,.65))
save("layer")
badge=block("Badge",(118,144,138,164),-36,-32,(.72,.55,.02))
save("full")
view=SimpleNamespace(box=(0,0,256,320),unit=1/128,place=lambda x,y:((x-128)/128,(288-y)/128),right=Vector((1,0,0)),toward=Vector((0,-1,0)),entry={},name="front")
objs=[head,eye,hair,body,cloth,badge]
render_side(objs,view,target/"front.png",shaded=True)
(target/"views.json").write_text(json.dumps([dict(name="front",view="front",image="front.png",sheet=dict(axis_x=128,top_y=32,ground_y=288,landmarks={}),shadow=False)]))
eye.scale.x=1.25
save("same-names-wide-eye")
eye.scale.x=1
hair.scale.x=1.04
save("same-names-wide-hair")
hair.scale.x=1
badge.hide_render=True
eye.hide_render=True
save("rough")
head.scale.x=1.04
save("rough-wide-head")
print("CALIBRATION SCENE CREATED")
