"""Separate synthetic inputs for topology, rig, UV and reimport tests."""
import bpy, bmesh, sys
from pathlib import Path
out=Path(sys.argv[-1])
out.mkdir(parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
bpy.ops.mesh.primitive_cube_add()
obj=bpy.context.object
obj.name="Case"
mat=bpy.data.materials.new("Surface")
obj.data.materials.append(mat)
def save(name):
    p=out/(name+".blend")
    assert not p.exists()
    bpy.ops.wm.save_as_mainfile(copy=True,filepath=str(p))
save("quad")
bpy.ops.export_scene.gltf(filepath=str(out/'quad.glb'),export_format='GLB')
bpy.ops.wm.obj_export(filepath=str(out/'quad.obj'))
bpy.ops.wm.stl_export(filepath=str(out/'quad.stl'))
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.quads_convert_to_tris()
bpy.ops.object.mode_set(mode='OBJECT')
save("tri")
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.tris_convert_to_quads()
bpy.ops.object.mode_set(mode='OBJECT')
for loop in obj.data.uv_layers.active.uv:loop.vector=(0,0)
save("collapsed-uv")
bpy.ops.object.armature_add()
arm=bpy.context.object
arm.name="Skeleton"
m=obj.modifiers.new('Skinned','ARMATURE')
m.object=arm
g=obj.vertex_groups.new(name=arm.data.bones[0].name)
g.add([0,1,2,3],1,'REPLACE')
save("rig")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=16)
save("fan")
print("MESH TESTS SAVED")
