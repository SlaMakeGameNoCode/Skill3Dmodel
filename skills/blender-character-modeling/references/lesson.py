"""Reproduce the two fixed teaching meshes. This module never opens a study or grants a workflow check."""
import bpy
import json
from pathlib import Path
from drawn_curves import Drawing,read_rough,draw_over
from sheet_view import read_views
from shape_kit import Figure,fit_limit,ink,mirrored,to_object


class DollLines:
    """Read the original, fixed doll construction curves. These are not complete source contours."""
    line=Drawing.line
    curve=Drawing.curve
    at=Drawing.at
    rows=Drawing.rows

    def __init__(self):
        folder=Path(__file__).resolve().parent/"doll"
        views=read_views(folder/"views.json",1.0)
        rough=read_rough(folder/"curves.json",{v.name:v for v in views})
        self.views={v.name:{"curves":draw_over(v,rough.get(v.name,{}))} for v in views}


class Lesson:
    """Use only in the two static reference scripts. Exports an explicitly ungraded teaching mesh."""
    material=Figure.material
    lay_out_uvs=Figure.lay_out_uvs

    def __init__(self,looks,drawing):
        if not bpy.app.background or bpy.data.filepath:
            raise ValueError("Open a new background session for the fixed teaching model")
        if not isinstance(drawing,DollLines) and drawing.path.resolve()!=Path(__file__).resolve().parent/"cheongsam"/"curves.json":
            raise ValueError("Only the original bundled construction samples are accepted")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene["ungraded_example"]=True
        self.collection=bpy.data.collections.new("HIGH")
        bpy.context.scene.collection.children.link(self.collection)
        self.looks,self.pen=looks,(ink("#1c1a22"),0.0012)
        self.groups={}

    def add(self,name,cage,look,mirror=False,outline=True,subdivide=1):
        shown=fit_limit(cage) if subdivide else cage
        pairs=((name+".L",shown),(name+".R",mirrored(shown))) if mirror else ((name,shown),)
        made=[to_object(label,one,self.collection,self.material(look),subdivide,self.pen if outline else None) for label,one in pairs]
        if cage.marks:
            made[0]["head"]=json.dumps(cage.marks)
        self.groups.setdefault(look,[]).append((cage,made))
        return cage

    def save(self,out):
        path=Path(out).resolve()
        if path.suffix.lower()!=".blend" or path.exists() or path.is_symlink():
            raise ValueError("Use a fresh .blend path for the teaching mesh")
        self.lay_out_uvs()
        bpy.ops.wm.save_as_mainfile(filepath=str(path))
        print("UNGRADED teaching example. No study, review, or delivery credit.")
