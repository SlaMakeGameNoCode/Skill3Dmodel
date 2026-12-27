"""Small shape mutations on copies, preserving names. Used for selective invalidation."""
from pathlib import Path
import sys
import bpy
target=Path(sys.argv[-1])
target.mkdir(parents=True)
objects=bpy.context.scene.objects
def save(name):
    path=target/(name+'.blend')
    assert not path.exists()
    bpy.ops.wm.save_as_mainfile(filepath=str(path),copy=True)
ob=objects['Shell']
ob.location.x+=1/32
save("moved-head")
ob.location.x-=1/32
ob=objects['Cover']
ob.location.y+=1/32
save("cover-through-post")
ob.location.y-=1/32
ob=objects['Badge']
ob.location.z+=1/32
save("moved-badge")
ob.location.z-=1/32
ob=objects['Post']
ob.location.z-=1/32
save("longer-body")
ob.location.z+=1/32
ob=objects['Sight']
ob.data.vertices[0].co.x+=1/32
save("moved-one-eye-vertex")
ob.data.vertices[0].co.x-=1/32
ob.data.materials[0].node_tree.nodes.get("Emission").inputs["Color"].default_value=(.7,.07,.04,1)
save("only-color")
ob.data.uv_layers.active.uv[0].vector.x+=.01
save("changed-uv")
print("VARIANTS OK")
