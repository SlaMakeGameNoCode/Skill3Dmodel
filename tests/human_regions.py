"""Targeted human regression on both bundled scenes, with deliberate in-memory faults.
The rendering pair tests the detector. It never serves as an independent art reference.
"""
import json
from pathlib import Path
import sys

import bpy
import numpy as np

skill,case,out=sys.argv[sys.argv.index("--")+1:]
skill,out=Path(skill),Path(out)
sys.path.insert(0,str(skill/"scripts"))
import head_check as head
from geometry_check import Geometry
from marks import differing,on_empty
from overlay import without_ink,Stage
from sheet_view import read_views
from profiles import evaluate_paths
from contour_check import selected

objects=[o for o in bpy.context.scene.objects if o.type=="MESH" and not o.hide_render]
out.mkdir(parents=True)
roles={
    "head":["Head","Eye white","Glint","Iris","Lash","Lip line","Pupil","Brow"],
    "mass":["Hair cap","Hair roots","Bun"],
    "fringe":["Bang inner","Bang middle","Bang outer","Bang"],
    "locks":["Side lock","Plait"],
    "arms":["Arm"],
    "hands":["Hand"],
    "legs":["Leg"],
    "feet":["Foot","Feet"],
    "layer":["Collar","Collar edge","Dress","Panel back","Panel back left edge","Panel back right edge","Panel front","Panel front left edge","Panel front right edge","Sheer panel","Shorts","Trouser hem","Trousers","Belt"],
    "shoes":["Shoe","Sole","Heel","Cuff"],
    "prop":["Bow inner loop","Bow knot","Bow outer loop","Earring","Earring hook","Hair bead","Hair tie","Knot","Ribbon back","Ribbon front","Rope","Tassel","Thigh strap","Wrist band","Bracelet 1","Bracelet 2","Bracelet 3","Bracelet 4","Bracelet 5","Bracelet 6","Bracelet 7","Button"],
    "trunk":["Trunk"],
}
kind={base:r for r,names in roles.items() for base in names}
bundles={"Collar edge":"Collar","Sheer panel":"Trousers","Trouser hem":"Trousers","Sole":"Shoe","Heel":"Shoe"}
parts,units={},{}
for obj in sorted(objects,key=lambda o:o.name):
    label=obj.name.split(".")[0]
    role=kind[label]
    unit="Dress" if label.startswith("Panel") else bundles.get(label,label)
    unit=unit.replace(" ","") if role in ("layer","shoes","prop") else role
    units.setdefault(unit,[]).append(obj.name)
    parts[unit]=role
order=["head","mass","fringe","back","locks","trunk","arms","hands","legs","feet","layer","shoes","prop"]
plan={"parts":dict(sorted(parts.items(),key=lambda p:order.index(p[1]))),"profile":"human"}
bindings={"units":units}
report={"model":case,"meshes":len(objects)}

def head_shape():
    obj=next(o for o in objects if "head" in o)
    marks=json.loads(obj["head"])
    shape=head.Shape(*head.snapshot([obj]))
    m=head.measured(shape,marks)
    scale=marks["levels"]["eye"]-marks["levels"]["chin"]
    sample,levels=head.human()
    problems=head.problems_of(m,scale,(),head.measured(sample,{"levels":levels})["skull"])
    assert not problems,problems
    faults=["stylized ratio","second independent ratio","Face offset +0.0100 in the front view"]
    assert len(head.open_problems(faults,[(1,"The crown follows the supplied stylized profile")]))==2
    try:
        head.open_problems(faults,[(3,"The crown follows the supplied stylized profile")])
    except ValueError:
        pass
    else:
        raise AssertionError("A drawing offset must never be waived")
    report["head"]={"issues":problems,"chin_to_eye":scale}

# Explicit zones on the two bundled scenes. Any new contact or shifted zone fails.
SEAMS={
    ("Collar edge","Head"):(1.33,1.36,"opening","Narrow top piping meets the neck at its front edge"),
    ("Collar","Head"):(1.32,1.37,"opening","Standing collar closes around the base of the neck"),
    ("Panel back","Leg"):(.90,.96,"lining","Top of the leg enters the rear panel lining"),
    ("Dress","Arm"):(1.21,1.28,"opening","Upper arm passes through the sleeveless shoulder opening"),
    ("Dress","Collar"):(1.29,1.33,"attachment","Collar attaches immediately above the bodice neckline"),
    ("Trousers","Leg"):(.59,.72,"opening","Upper leg enters the top of each flared trouser"),
    ("Trouser hem","Leg"):(.64,.72,"opening","Trim meets the upper leg at the trouser mouth"),
    ("Shorts","Leg"):(.90,.95,"opening","The leg is tucked inside the lower shorts opening"),
    ("Shorts","Panel"):(.89,1.06,"lining","The shorts lie beneath the hanging panels at the hip"),
    ("Shorts","Dress"):(1.00,1.05,"lining","The upper waistband meets the lower dress at the waist"),
    ("Cuff","Foot"):(.13,.22,"opening","The rounded cuff fits around the visible ankle above the shoe"),
    ("Shoe","Foot"):(.05,.14,"opening","The heel enters the low shoe at the instep"),
}
if case=="doll":
    SEAMS={("Dress","Arm"):(.56,.67,"opening","The shoulder meets the small sleeveless dress beneath the neckline"),
           ("Shoe","Leg"):(.03,.06,"opening","The ankle meets the top of the round shoe")}

def contacts():
    g=Geometry(objects,plan,bindings)
    rows,errors=g.layer_gaps()
    joins=[]
    for row in rows.values():
        if "contact" not in row:
            continue
        a,b=(row[k].split(".")[0] for k in ("outer","inner"))
        if a.startswith("Panel back"):
            a="Panel back"
        if b.startswith("Panel"):
            b="Panel"
        low,high,mode,why=SEAMS[a,b]
        assert low<=row["box"][0][2]<=row["box"][1][2]<=high,(a,b,row["box"])
        joins.append(dict(outer=row["outer"],inner=row["inner"],contact=row["contact"],kind=mode,why=why))
    assert len(errors)==len(joins)>0,(len(errors),len(joins))
    plan["joins"]=joins
    reviewed,bad=g.layer_gaps()
    assert not bad,bad
    assert sum("reviewed_join" in v for v in reviewed.values())==len(joins)
    report["checked_contacts"]=sorted(k for k,v in reviewed.items() if "reviewed_join" in v)
    arm=bpy.data.objects["Arm.L"]
    before=arm.matrix_world.copy()
    arm.location.z+=.0025
    bpy.context.view_layer.update()
    moved=Geometry(objects,plan,bindings).layer_gaps()[1]
    assert moved and any("Arm.L" in issue for issue in moved),moved
    arm.matrix_world=before
    bpy.context.view_layer.update()
    report["changed_join_rejected"]=moved

def arms():
    views=read_views(skill/"references"/"doll"/"views.json",1.0)
    # Separate contours, even where both arms share a single semantic unit.
    indices={"front":[10,9,20,21],"back":[8,9,16,15]}
    ids=["Arm.L","Arm.R","Hand.L","Hand.R"]
    item_plan=dict(plan,items={},clarity={v:"ink" for v in indices})
    active=[v for v in views if v.name in indices]
    curves={v.name:{"curves":{}} for v in active}
    for i,name in enumerate(ids):
        item_plan["items"][name]=dict(part="arms" if i<2 else "hands",group="body",feature="arm" if i<2 else "hand",mode="mesh",views={v:[name] for v in indices})
        for v in active:
            line=selected(v,indices[v.name][i])
            line.update(item=name,pixels=[list(v.to_pixel(*pt)) for pt in line["points"]])
            curves[v.name]["curves"][name]=line
    def test():
        g=Geometry(objects,item_plan,bindings)
        return evaluate_paths(item_plan,g,active,curves,{n:n for n in ids},bindings,"blockout")
    original,errors=test()
    assert not errors and len(original)==8,errors
    report["arm_hand_profiles"]=original
    # A perfectly positioned fragment at the wrist cannot certify an entire limb.
    line=curves["front"]["curves"]["Arm.L"]
    saved=line["pixels"]
    line["pixels"]=saved[:2]
    try:
        _,errors=test()
        assert any("Arm.L/front" in err and "both visible flanks" in err for err in errors),errors
        report["too_few_sections"]=errors
    finally:
        line["pixels"]=saved
    for name in ids:
        obj=bpy.data.objects[name]
        saved=obj.matrix_world.copy()
        obj.scale.x*=1.15
        bpy.context.view_layer.update()
        rows,errors=test()
        missed={row["items"][0] for row in rows.values() if not row["passed"]}
        assert missed=={name},(name,missed,errors)
        report["deformed_"+name]=errors
        obj.matrix_world=saved
        bpy.context.view_layer.update()

def local_difference():
    # Render a held-out matched pair, then remove just one eye in a copy.
    # The gray image comparison must detect a local change even at identical overall bounds.
    v=read_views(skill/"references"/"doll"/"views.json",1.0)[0]
    obj=next(o for o in objects if "head" in o)
    marks=json.loads(obj["head"])["levels"]
    center=marks["eye"]
    span=(center-marks["chin"])*3.2
    v.box=(0,0,340,340)
    v.sheet=dict(axis_x=170,ground_y=170+340*center/span,top_y=170-340*(1. if case=="doll" else 1.6)/span+340*center/span)
    v.unit=span/340
    v.ignored=np.zeros((340,340),bool)
    def render(objs):
        stage=Stage(objs)
        stage.scene.cycles.samples=4
        return stage.shoot(v,v.box,1,out/"sample.png")
    reference=render(objects)
    v.mask=reference[...,3]>.5
    v.picture=on_empty(reference)
    normal=on_empty(render(objects))
    wrong=on_empty(render([o for o in objects if o.name not in {"Eye white.L","Iris.L","Pupil.L","Glint.L","Lash.L"}]))
    assert v.mask.any() and np.max(np.abs(wrong-normal))>.1
    same,changed=[differing(v,image,marks["chin"]) for image in (normal,wrong)]
    assert not same and changed,(len(same),len(changed))
    report["unchanged_frames"]=len(same)
    report["missing_eye_boxes"]=[p["box"] for p in changed]

def single_details():
    # Fixed full-body framing. Changing a single part must not change the
    # viewport, its normalization, the crop, or other objects' visibility.
    v=read_views(skill/"references"/"doll"/"views.json",1.6140455608)[0]
    v.box=(0,0,906,1100)
    v.sheet=dict(axis_x=453.,ground_y=1050.,top_y=50.,landmarks={"Chin":[453.,212.9]})
    v.unit=1.6140455608/1000.
    v.ignored=np.zeros((1100,906),bool)
    chin=v.place(*v.sheet["landmarks"]["Chin"])[1]
    stage=Stage(objects)
    stage.scene.cycles.samples=4
    stage.scene.render.use_persistent_data=True
    def render():
        return stage.shoot(v,v.box,1,out/"single.png")
    reference=render()
    v.mask=reference[...,3]>.5
    v.picture=on_empty(reference)
    assert not differing(v,on_empty(render()),chin)
    details={}
    for name in ("Lip line","Pupil.L","Eye white.R","Glint.L","Glint.R","Trouser hem.L","Bow knot.R"):
        copy=stage.copies[name]
        copy.hide_render=True
        try:
            changed=on_empty(render())
        finally:
            copy.hide_render=False
        flags=differing(v,changed,chin)
        delta=np.abs(changed-v.picture).max(2)
        # An unrelated flag elsewhere on the page is not a detection.
        hits=[]
        for frame in flags:
            x,y,right,bottom=frame["box"]
            if (delta[y:bottom,x:right]>.08).any():
                hits.append(frame["box"])
        assert hits,(name,int((delta>.08).sum()),flags)
        details[name]=dict(changed_px=int((delta>.08).sum()),hits=hits)
    report["single_details"]=details

head_shape()
if case=="cheongsam":
    single_details()
with without_ink(objects):
    contacts()
    if case=="doll":
        arms()
    local_difference()
(out/"regions.json").write_text(json.dumps(report,indent=1,default=float),encoding="utf8")
print("HUMAN REGION CHECKS PASS",case,report["meshes"],len(report["checked_contacts"]),len(report["missing_eye_boxes"]))
