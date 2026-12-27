"""Make a motion fixture with two controls, whole-object travel and a genuine flex."""
import bpy
from pathlib import Path
import sys

out=Path(sys.argv[-1])
out.mkdir()
scene=bpy.context.scene
body=scene.objects["Case"]
def save(label):
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(label+".blend")),copy=True)

for f in (1,2,3):
    body.location.x=(f-1)*.25
    body.keyframe_insert(data_path="location",frame=f)
save("rigid")
body.animation_data_clear()
body.location.x=0
body.shape_key_add(name="Basis")
flex=body.shape_key_add(name="Flex")
for p in flex.data:
    if p.co.z>0:
        p.co.x+=.24
for f in (1,2,3):
    flex.value=(f-1)*.5
    flex.keyframe_insert(data_path="value",frame=f)
save("bending")
mat=body.data.materials[0]
mat.use_nodes=True
pic=bpy.data.images.new("Surface map",width=16,height=16)
pic.generated_color=(.2,.6,.4,1.)
pic.pack()
node=mat.node_tree.nodes.new("ShaderNodeTexImage")
node.image=pic
shader=next(n for n in mat.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
mat.node_tree.links.new(node.outputs["Color"],shader.inputs["Base Color"])
save("mapped")
