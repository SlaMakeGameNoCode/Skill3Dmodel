"""Shared pixel projection for measurements, overlays, comparisons and delivery."""
import bpy
import numpy as np
from contract import digest


def perspective(view):
    return bool(getattr(view,"entry",{}).get("perspective"))


def fitted_camera(view):
    name=view.entry.get("camera")
    obj=bpy.context.scene.objects.get(name or "")
    if not obj or obj.type!="CAMERA" or obj.data.type!="PERSP":
        raise ValueError(f"{view.name}: missing fitted perspective camera {name!r} in the saved scene")
    return obj.evaluated_get(bpy.context.evaluated_depsgraph_get())


def matrix(view):
    w,h=view.sheet["image_size"]
    cam=fitted_camera(view)
    deps=bpy.context.evaluated_depsgraph_get()
    return np.asarray(cam.calc_matrix_camera(deps,x=w,y=h))@np.asarray(cam.matrix_world.normalized().inverted())


def camera_keys(views):
    return {v.name:digest([v.sheet, v.box,v.side,v.unit,v.entry.get("camera"),matrix(v).round(9).tolist() if perspective(v) else None]) for v in views}


def project(view,points):
    pts=np.asarray(points)
    if not perspective(view):
        return np.stack([pts@np.asarray(view.right)/view.unit+view.sheet["axis_x"], view.sheet["ground_y"]-pts[:,2]/view.unit],axis=1)
    m=matrix(view)
    clip=pts@m[:,:3].T+m[:,3]
    if (clip[:,3]<=0).any():
        raise ValueError(f"{view.name}: geometry behind the fitted camera")
    xy=clip[:,:2]/clip[:,3:4]
    return (xy*[.5,-.5]+.5)*view.sheet["image_size"]


def camera_setup(scene,view,box,zoom):
    """In Blender the sensor fit depends on the full image size. Crop only after rendering."""
    cam=fitted_camera(view)
    scene.camera.data=cam.data.copy()
    scene.camera.matrix_world=cam.matrix_world.copy()
    scene.render.resolution_x,scene.render.resolution_y=(int(n*zoom) for n in view.sheet["image_size"])
    x,y,X,Y=(int(n*zoom) for n in box)
    return np.s_[y:Y,x:X]
