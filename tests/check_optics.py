from pathlib import Path
import json,sys,bpy
import numpy as np
skill,root=map(Path,sys.argv[sys.argv.index("--")+1:])
sys.path.insert(0,str(skill/"scripts"))
from projection import project,camera_keys
from sheet_view import read_views,pixels
from silhouette_check import compare
from overlay import Stage,Turned
from geometry_check import mesh_data
from visibility import camera_ray
from mathutils import Vector
view=read_views(root/"views.json",2)[0]
reference=json.loads((root/"projected.json").read_text())
obj=bpy.data.objects["Cube"]
points=mesh_data(obj,bpy.context.evaluated_depsgraph_get())[1]
read=project(view,points)
err=float(abs(read-np.array(reference["Cube"])).max())
print("POINT MAX",err)
assert err<.0002,err
for p,xy in zip(points,read):
    o,dir=camera_ray(view,xy,5)
    assert (Vector(p)-o).cross(dir).length<.0002
sig=camera_keys([view])
r=compare([obj],view,root/"compare")
print("OVERLAP",r["overlap"])
assert r["overlap"]>.99
# An edge wholly inside an opaque surface is never evidence for a visible mark.
# Build the test solid from the fixture so perspective, scale and offset stay identical.
import bmesh
from mathutils import Matrix
from geometry_check import Geometry
from profiles import evaluate_paths
from overlay import without_ink
matrix=obj.matrix_world.copy()
saved=obj.data
obj.data=saved.copy()
center=sum((Vector(p) for p in points),Vector())/len(points)
inner=bmesh.new()
inner.from_mesh(obj.data)
count=len(inner.verts)
bmesh.ops.create_cube(inner,size=max((Vector(p)-center).length for p in points)*.35,
                      matrix=matrix.inverted()@Matrix.Translation(center))
inner.to_mesh(obj.data)
inner.free()
obj.data.update()
bpy.context.view_layer.update()
inside=project(view,np.array([(matrix@v.co)[:] for v in obj.data.vertices[count:]]))
# Use the true projected convex hull. A guessed rectangle could fail for an unrelated reason.
from mathutils.geometry import convex_hull_2d
path=[inside[i].tolist() for i in convex_hull_2d([Vector(p) for p in inside])]
assert len(path)>=4
plan=dict(profile="nonhuman",parts={"cube":"body"},clarity={view.name:"ink"},
          items={"Pin":dict(part="cube",group="body",feature="pin",mode="mesh",views={view.name:["pin"]})})
binding={"units":{"cube":[obj.name]}}
traces={view.name:{"curves":{"pin":dict(pixels=path+path[:1],item="Pin",closed=True)}}}
with without_ink([obj]):
    model=Geometry([obj],plan,binding)
    rows,problems=evaluate_paths(plan,model,[view],traces,{"Pin":obj.name},binding,"layers")
assert problems and len(rows)==1 and next(iter(rows.values()))["paths"]["pin"]["coverage"]==0,(rows,problems)
obj.data=saved
bpy.context.view_layer.update()
stage=Stage([obj])
stage.scene.cycles.samples=2
crop=stage.shoot(view,view.box,1,root/"crop.png")
assert crop.shape[:2]==view.mask.shape
rotated=stage.shoot(Turned(40,.01),(-200,-200,200,200),1,root/"turned.png")
assert stage.scene.camera.data.shift_x==stage.scene.camera.data.shift_y==0
bpy.context.scene.camera.data.lens+=5
bpy.context.view_layer.update()
assert sig!=camera_keys([view])
print("PERSPECTIVE OK",r["overlap"],err)
