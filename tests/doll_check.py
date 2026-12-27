"""Compare a real educational doll to the original sheet and perturb one feature at a time in memory."""
from pathlib import Path
import json,sys,bpy
import numpy as np
skill,out=map(Path,sys.argv[sys.argv.index("--")+1:])
sys.path.insert(0,str(skill/"scripts"))
from sheet_view import read_views
from overlay import without_ink
from geometry_check import Geometry
from mesh_policy import topology
from metrology import compare_value
from silhouette_check import compare
views=read_views(skill/"references"/"doll"/"views.json",1.0)
front=views[0]
objects=[o for o in bpy.context.scene.objects if o.type=="MESH"]
out.mkdir(parents=True)
names=[o.name for o in objects]
plan={"parts":{"whole":"body"}}
report={}
with without_ink(objects):
    geo=Geometry(objects,plan,{"units":{"whole":names}})
    for k in ("Head","Hair cap","Iris.L","Arm.L","Hand.L","Belt","Button","Dress","Ear","Earring.L"):
        if k in geo.objects:
            print("BOUNDS",k,geo.bounds(front,[k]).round(2))
    print("TOPOLOGY",topology(objects,"HIGH",{}))
    for name,y in (("Head",170),("Head",185),("Dress",310),("Dress",292),("Belt",311)):
        print("SECTION",name,y,geo.section(front,[name],y))
    for view in views:
        rep=compare(objects,view,out/view.name)
        print("OVERLAP",view.name,rep["overlap"],rep["edge_px"])
        report[view.name]=rep["overlap"]
    # Anchor pairs read from the actual front.png, in source pixels.
    samples={"head":("Head","row",[175,170],[245,170],70,2,96),
             "shoulder":("Arm.L","y",[248,226],[314,348],122,2,122),
             "waist":("Dress","row",[173,292],[247,292],74,2,74),
             "hand":("Hand.L","x",[304,344],[335,370],31,3,31),
             "button":("Button","x",[203,268],[217,268],14,3,14)}
    def evaluate():
        keys={k:[v[0]] for k,v in samples.items()}
        geo=Geometry([bpy.data.objects[v[0]] for v in samples.values()],{"parts":{k:"head" for k in keys}},{"units":keys})
        tested={}
        for label,(_,op,a,b,target,pct,scale) in samples.items():
            scope={label:dict(op=op,a=a,b=b,target=target,pct=pct,scale=scale,floor=2,source="measured",part=label,view="front")}
            result,err=geo.evaluate(scope,views,{},label)
            tested[label]=result[label]
        return tested
    data={"original":evaluate()}
    assert all(s["passed"] for s in data["original"].values()),data
    for label,(name,*_) in samples.items():
        o=bpy.data.objects[name]
        was=o.matrix_world.copy()
        if label=="shoulder":
            o.location.z+=.013
        elif label=="button":
            o.location.x+=.010
        else:
            o.scale.x*=1.03 if label=="head" else 1.08
        bpy.context.view_layer.update()
        data[label]=evaluate()
        failed=[k for k,s in data[label].items() if not s["passed"]]
        print("MUTATED",label,failed,data[label][label])
        assert failed==[label],(label,failed)
        o.matrix_world=was
        bpy.context.view_layer.update()
    (out/"totals.json").write_text(json.dumps({"overlap":report,"faults":data},default=float))
assert all(x>.94 for x in report.values()), report
