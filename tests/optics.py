"""Render one independent perspective fixture for the gate checks."""
import bpy, sys, math, json
from pathlib import Path
from bpy_extras.object_utils import world_to_camera_view
out=Path(sys.argv[-1])
out.mkdir(parents=True)
s=bpy.context.scene
cam=s.camera
cam.name="Measured"
cam.data.shift_x=.035
cam.data.shift_y=.0125
cam.data.lens=75
s.render.resolution_percentage=100
s.render.resolution_x=256
s.render.resolution_y=320
s.render.film_transparent=True
s.render.image_settings.file_format='PNG'
s.render.image_settings.color_mode='RGBA'
s.view_settings.view_transform="Standard"
s.cycles.device="CPU"
s.cycles.samples=8
s.cycles.use_denoising=False
s.render.filepath=str(out/'reference.png')
bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'target.blend'),copy=True)
def projected(c):
    pt=world_to_camera_view(s,cam,c)
    return (pt.x*256,(1-pt.y)*320)
corners={obj.name:[projected(obj.matrix_world@v.co) for v in obj.data.vertices] for obj in s.objects if obj.type=='MESH'}
(out/'projected.json').write_text(json.dumps(corners,indent=1))
top=min(y for pts in corners.values() for x,y in pts)
ground=max(y for pts in corners.values() for x,y in pts)
(out/'views.json').write_text(json.dumps([{"name":"calibrated","image":"reference.png","view":"front","perspective":True,"camera":"Measured","crop":[12,16,244,304],"sheet":{"axis_x":119,"top_y":top,"ground_y":ground,"landmarks":{}},"shadow":False}],indent=1))
cam.data.lens=80
bpy.ops.wm.save_as_mainfile(filepath=str(out/'changed-camera.blend'),copy=True)
print("CAMERA TEST", top,ground)
