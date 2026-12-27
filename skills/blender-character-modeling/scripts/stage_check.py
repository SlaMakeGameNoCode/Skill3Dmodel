"""Check rough proportions, one major unit, layered construction, or final color on a saved Blender scene."""
import argparse
import sys
from pathlib import Path

import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from blender_review import character_objects, mesh_coverage
from contract import ROLES, create, digest, hash_file, load, names_of, parts_of, valid_text, part_dependencies
from geometry_check import Geometry, fingerprint_mesh, plain_name
from marks import coded
from overlay import Stage, around, panels, without_ink
from projection import camera_keys
from profiles import evaluate_paths,appearance_edges
from visibility import visible, fabric_contrast
from sheet_view import open_study
from steps import Steps, seal
from workflow import Flow, reasons


def check_rough(plan,geo,bindings):
    required={part for part,role in plan["parts"].items() if role not in ("fringe","locks","back","prop")}
    if set(geo.units)!=required:
        raise ValueError(f"Blockout needs exactly the major placeholder units, missing {sorted(required-geo.units.keys())}, extra {sorted(geo.units.keys()-required)}")
    if plan["profile"]!="human":
        return
    blocks=bindings.get("blocks",{})
    needed={"head":"skull jaw neck", "trunk":"shoulders ribcage waist pelvis", "arms":"upper_arm forearm",
            "hands":"hand", "legs":"thigh calf", "feet":"foot"}
    selected=set()
    for part,role in plan["parts"].items():
        if role not in needed:
            continue
        for key in needed[role].split():
            if list(plan["parts"].values()).count(role)>1 or f"{part}.{key}" in blocks:
                key=f"{part}.{key}"
            if key not in blocks:
                raise ValueError(f"Missing rough volume {key}. Use an object or named vertex group")
            sels=blocks[key] if isinstance(blocks[key],list) else [blocks[key]]
            if not sels:
                raise ValueError(f"{key}: empty block")
            for sel in sels:
                if not geo.belongs(part,sel) or len(geo.ids(sel))<3:
                    raise ValueError(f"{key}: distinct rough region required on {part}")
                token=(plain_name(sel),geo.ids(sel).tobytes())
                if token in selected:
                    raise ValueError(f"{key}: duplicate rough volume. Choose distinct vertices for each block")
                selected.add(token)


def check_ownership(s,flow,geo,unit):
    labels={sapi.name_of(t):m for own in s.seen().values() for t,m in own["items"] if not sapi.repeats(t)}
    names={o.name for o in geo.selection(unit)}
    for item in names_of(flow.plan,unit):
        made=labels.get(item,"")
        mode=flow.plan["items"][item]["mode"]
        if mode=="paint":
            if made!="texture":
                raise ValueError(f"{item}: identify painted marks with -> texture")
        elif mode=="omit":
            if not made.startswith("left out: user:"):
                raise ValueError(f"{item}: needs the actual user decision")
        elif not made or any(not sapi.carried(name.strip(),names) for name in made.split(",")):
            raise ValueError(f"{item}: the checked geometry must match its named carrier(s) in items.md")


def views_to_review(flow,geo,stage,views,cameras):
    """Retain inspected camera panels on an axis/lens change only when their geometry is identical."""
    last=flow.latest.get(stage)
    if not last or stage=="colors" or last.get("errors") or set(cameras)!=set(last.get("cameras",{})):
        return views,None
    prior=last["geometry"]
    relevant=part_dependencies(flow.plan,stage) if stage in flow.plan["parts"] else set(geo.keys)|set(prior)
    if any(geo.keys.get(k)!=prior.get(k) for k in relevant):
        return views,None
    key=flow.measurement_key() if stage=="blockout" else flow.model_key()
    if last["key"]!=key:
        return views,None
    changed=[v for v in views if cameras[v.name]!=last["cameras"][v.name]]
    if not changed or len(changed)==len(views):
        return views,None
    try:
        flow.visual(last,True if stage in ("layers","blockout") else flow.plan["parts"].get(stage) in ("head","mass"))
    except (ValueError,OSError,KeyError):
        return views,None
    return changed,last


def visual_views(flow,geo,stage,views,curves,folder,seals,turns=True):
    plan=flow.plan
    def capture(pic,path):
        seals[path.name]=seal(f"{folder.name} {path.name}",coded(pic,path))
    def inspect(label,objs,units,turn=True):
        if not objs:
            raise ValueError(f"{label}: no geometry to show")
        studio=Stage(objs)
        studio.scene.cycles.samples=4
        for v in views:
            local={k:c for k,c in curves[v.name]["curves"].items()
                   if c["group"]=="silhouette" and label in ("dressed","blockout","colors") or
                      c["item"] in plan["items"] and plan["items"][c["item"]]["part"] in units}
            panels(v,studio,v.box,folder/f"{label}-{v.name}.png",local,save=capture)
        if turn and turns:
            around(studio,folder/f"{label}-turned.png",save=capture)
    if stage=="layers":
        base=[p for p,r in plan["parts"].items() if ROLES[r][0] in (7,9)]
        objs={o.name:o for u in base for o in geo.selection(u)}
        inspect("base",list(objs.values()),base)
        inspect("dressed",list(geo.objects.values()),geo.units)
        for unit in parts_of(plan,10):
            inspect("isolated-"+unit,geo.selection(unit),[unit])
    elif stage in ("blockout","colors"):
        inspect(stage,list(geo.objects.values()),geo.units)
    else:
        inspect(stage,geo.selection(stage),[stage])


def stalled(records,stage,report):
    runs=[r for r in records if r.get("stage")==stage]
    if len(runs)<2:
        return []
    stuck=[]
    for k,r in report.items():
        def err(row):
            return max(row.get("offset_px",0),row["error"])
        if not r["passed"] and all(k in p["results"] for p in runs[-2:]):
            a,b=(p["results"][k] for p in runs[-2:])
            if not a["passed"] and not b["passed"] and err(r)>=err(b)>=err(a):
                stuck.append(k)
    return stuck


def compare_scene(s,objects,views,stage,bindings):
    if bpy.context.scene.get("ungraded_example"):
        raise ValueError("A bundled teaching example cannot be used as a character revision")
    flow=Flow(s)
    with without_ink(objects):
        geo=Geometry(objects,flow.plan,bindings)
        cameras=camera_keys(views)
        if stage=="blockout":
            check_rough(flow.plan,geo,bindings)
        elif stage in ("layers","colors","outline","delivery"):
            if set(flow.plan["parts"])!=set(geo.units):
                raise ValueError("Every major unit must be present in the assembled build")
            for unit in flow.plan["parts"]:
                flow.cycle(unit,geo.keys,cameras)
                check_ownership(s,flow,geo,unit)
        else:
            flow.active(stage)
            prior=flow.ready_for_unit(stage,geo.keys,cameras)
            allowed={*prior,stage,*(u for u in flow.plan["parts"] if u in flow.latest)}
            if stage not in geo.units or set(geo.units)-allowed:
                raise ValueError(f"Build one major area at a time. Unchecked future units {sorted(set(geo.units)-allowed)}")
            check_ownership(s,flow,geo,stage)
            if flow.plan["parts"][stage]=="head":
                flow.structure()
                if flow.plan["profile"]=="human":
                    record=flow.latest["anatomy"]
                    obj=geo.objects.get(record["object"])
                    if obj is None or fingerprint_mesh(obj,geo.deps)!=record["shape"]:
                        raise ValueError("Head shape changed since head_check.py. Repeat the structure check")
        block=flow.latest.get("blockout")
        if stage!="blockout" and block and cameras!=block["cameras"]:
            changed=[v for v in cameras if cameras.get(v)!=block["cameras"].get(v)]
            raise ValueError(f"Camera change in {changed}. Recheck the blockout projections before detail")
        table=load(flow.latest["board"]["board"])
        report,errors=geo.evaluate(table,views,s.study["figures"],"colors" if stage in ("outline","delivery") else stage)
        gaps={}
        labels={sapi.name_of(t):m for own in s.seen().values() for t,m in own["items"] if not sapi.repeats(t)}
        curves=load(Path(flow.latest["curves"]["run"])/"curves.json")["views"]
        color=stage in ("colors","delivery")
        if stage!="blockout":
            from surface_checks import face_measurements
            errors.extend(face_measurements(flow.plan,geo,labels,bindings,table))
        painted=appearance_edges(geo,views,s.folder) if color and (flow.plan["profile"]=="human" or any(i["mode"]=="paint" for i in flow.plan["items"].values())) else None
        if color:
            from turn_check import check_turns
            gaps["turned_color"],bad=check_turns(objects,s.folder)
            errors.extend(bad)
        dense,bad=evaluate_paths(flow.plan,geo,views,curves,labels,bindings,stage,painted)
        report.update(dense)
        errors.extend(bad)
        if stage in ("layers","colors","delivery"):
            from contour_check import check_pins
            for v in views:
                check_pins(v,curves[v.name]["curves"],flow.plan)
            joints,bad=geo.layer_gaps()
            gaps.update(joints)
            errors.extend(bad)
            checks,bad=visible(flow.plan,geo,views,labels)
            gaps["visibility"]=checks
            errors.extend(bad)
            if not errors and stage in ("colors","delivery") and any(item.get("sheer") for item in flow.plan["items"].values()):
                contrast,bad=fabric_contrast(flow.plan,geo,views,labels,s.folder)
                gaps["fabric_contrast"]=contrast
                errors.extend(bad)
        return geo,cameras,report,gaps,errors


def validate_live(s,objects,views,stage):
    flow=Flow(s)
    last=flow.latest["colors" if stage=="delivery" else "layers"]
    if stage=="delivery" and last["sha256"]!=hash_file(bpy.data.filepath):
        raise ValueError("Step 12 was reviewed on a different colored file")
    bindings=load(last["binding"])
    geo,cameras,results,gaps,errors=compare_scene(s,objects,views,stage,bindings)
    if errors:
        raise ValueError("Regional comparison failed. "+" | ".join(errors[:8]))
    if geo.keys!=last["geometry"] or cameras!=last["cameras"]:
        raise ValueError("Recheck the changed regions and affected camera projections")
    return dict(key=flow.model_key(),assembly=flow.assembly_key(),geometry=geo.keys,cameras=cameras,
                results=results,turned_color=gaps.get("turned_color"))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study",type=Path,required=True)
    p.add_argument("--stage",required=True,help="blockout, one part id, layers, or colors")
    p.add_argument("--bindings",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--collection",help="Optional collection containing every renderable character mesh")
    p.add_argument("--flat",help="Why the design uses plain materials")
    p.add_argument("--diagnosis",help="Evidence after checking the camera, source and technique for a stalled measurement")
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if not bpy.app.background or not bpy.data.filepath:
        p.error("Open a saved .blend in an isolated background process")
    args.include=args.exclude=args.frame=None
    s=Steps(args.study)
    stage=args.stage
    s.new_run(args.out)
    end={"blockout":"4.2","layers":"9","colors":"11"}.get(stage,"7.0")
    if waiting:=reasons(s,end):
        raise ValueError(waiting[0])
    flow=Flow(s)
    if stage=="layers" and s.before_sheets("10",10) and parts_of(flow.plan,10):
        raise ValueError(s.before_sheets("Step 10",10)[0])
    if stage in flow.plan["parts"]:
        flow.active(stage)
    elif stage not in ("blockout","layers","colors"):
        raise ValueError(f"Unknown stage {stage}")
    objects,_=character_objects(bpy.context.scene,args,drafting=stage not in ('layers','colors'))
    views,_=open_study(s.folder)
    bindings=load(args.bindings)
    geo,cameras,results,gaps,errors=compare_scene(s,objects,views,stage,bindings)
    last=flow.latest.get(stage,{})
    if last.get("stalled") and not valid_text(args.diagnosis,8):
        errors.append(f"Stalled at {last['stalled']}. Revisit reference, camera and construction, supply --diagnosis")
    stuck=stalled(flow.records,stage,results)
    if stuck:
        errors.append(f"No improvement over three attempts at {stuck}. Diagnose the source, camera and construction before retrying")
    if stage=="colors":
        from part_check import painted
        if any(not any(slot.material for slot in o.material_slots) for o in objects):
            errors.append("Assign materials to each visible object")
        if not painted(objects) and not valid_text(args.flat,4):
            errors.append("No projected or painted image. Document the reference's flat color treatment in --flat")
    args.out.mkdir(parents=True)
    seals={}
    curves=load(Path(flow.latest["curves"]["run"])/"curves.json")["views"]
    review,retained=views_to_review(flow,geo,stage,views,cameras)
    visual_views(flow,geo,stage,review,curves,args.out,seals,turns=not retained)
    path=Path(bpy.data.filepath).resolve()
    save=args.out/"bindings.json"
    create(save,bindings)
    row=dict(stage=stage,objects=sorted(geo.objects),binding=str(save.resolve()),model=str(path),sha256=hash_file(path),
             key=flow.measurement_key() if stage=="blockout" else flow.model_key(),geometry=geo.keys,cameras=cameras,
             anatomy=flow.latest.get("anatomy",{}).get("shape"),results=results,contacts=gaps,errors=errors,
             assembly=flow.assembly_key() if stage in ("layers","colors") else None,
             coverage=mesh_coverage(objects,args.collection),
             calibration=flow.calibration(),reviewed_views=[v.name for v in review],
             retained_from=retained["run"] if retained else None,
             carriers=flow.carriers(stage) if stage in flow.plan["parts"] else None,
             stalled=stuck or (last.get("stalled",[]) if last.get("stalled") and not valid_text(args.diagnosis,8) else []),
             diagnosis=args.diagnosis,flat=args.flat)
    create(args.out/"report.json",row)
    from mesh_policy import image_files
    s.record_run(args.out,seals,[path,save,args.out/"report.json",*image_files(objects)],**row)
    print(f"{stage}: {len(results)} regional measurements, {len(errors)} failures. Inspect {args.out}")
    print(s.closing(),flush=True)
    if errors:
        raise ValueError("NOT READY. "+" | ".join(errors[:6]))


import steps as sapi
if __name__=="__main__":
    main()
