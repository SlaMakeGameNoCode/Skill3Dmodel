"""Audit one requested downstream step on an immutable revision. Run inside background Blender."""
import argparse
import json
import re
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from blender_review import array, character_objects, mesh_coverage, Clay, framing
from contract import create, digest, files, hash_file, load, tools_key, valid_text
from evidence_paths import finish_path
from finish import CONFIG, final_states, records, scope, write_receipt
from marks import coded
from mesh_policy import topology, construction, summary, compare_export, surface_samples, surface_agreement, image_files
from overlay import Stage, around, without_ink, ink_shell
from finish_images import cameras,render_views,paired
from sheet_view import pixels
from steps import Steps, seal
from uv_overlap import check_domain
from workflow import reasons

IMPORTERS={".glb":("import_scene","gltf"),".gltf":("import_scene","gltf"),".fbx":("import_scene","fbx"),
           ".obj":("wm","obj_import"),".usd":("wm","usd_import"),".usda":("wm","usd_import"),
           ".usdc":("wm","usd_import"),".ply":("wm","ply_import"),".stl":("wm","stl_import")}


def select(collection=None):
    args=argparse.Namespace(include=None,exclude=None,collection=collection,frame=None)
    objs=character_objects(bpy.context.scene,args)[0]
    return objs


def reopen(path):
    ext=path.suffix.lower()
    if ext==".blend":
        bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    elif ext in IMPORTERS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        family,op=IMPORTERS[ext]
        if "FINISHED" not in getattr(getattr(bpy.ops,family),op)(filepath=str(path)):
            raise ValueError(f"Cannot reimport {path}")
    else:
        raise ValueError(f"No clean-scene importer configured for {ext}. Do not claim step 23")


def stamp_mesh(objs):
    return digest(sorted((o.name,len(o.data.vertices),[tuple(p.vertices) for p in o.data.polygons]) for o in objs))


def corner_stamp(objs,kind):
    # Use unique vertex/corner attribute pairs. A diagonal adds corners, but no new UV or normal.
    rows=[]
    for obj in objs:
        mesh=obj.data
        if kind=="uv" and not mesh.uv_layers.active:
            rows.append((obj.name,"absent"))
            continue
        values=(array(mesh.uv_layers.active.data,"uv",2,np.float32) if kind=="uv" else
                array(mesh.corner_normals,"vector",3,np.float32))
        indices=array(mesh.loops,"vertex_index",1,np.int32)
        unique=np.unique(np.column_stack((indices, np.rint(values*100000).astype(np.int64))),axis=0)
        rows.append((obj.name,digest(unique.tolist())))
    return digest(sorted(rows))


def snapshot(objects,out,seals,name,wire=False):
    def save(pic,path):
        seals[path.name]=seal(f"{out} {path.name}",coded(pic,path))
    if wire:
        deps=bpy.context.evaluated_depsgraph_get()
        data=[(bpy.data.meshes.new_from_object(o.evaluated_get(deps),depsgraph=deps),o.evaluated_get(deps).matrix_world.copy()) for o in objects]
        clay=Clay(data,True,samples=3)
        frame=framing(np.asarray(summary(objects)["bounds"]),None)
        for side,normal in (("front",(0,-1,0)),("side",(1,0,0))):
            path=out/f"{name}-{side}.png"
            clay.shoot(normal,frame["center"],frame["ortho_scale"],frame["ortho_scale"],(672,672),path)
            pic=pixels(path)
            save(pic[...,:3]*pic[...,3:]+1-pic[...,3:],path)
    else:
        stage=Stage(objects)
        stage.scene.cycles.samples=4
        around(stage,out/f"{name}.png",save)


def deformation_sample(objs,deps):
    # Pair distances are invariant to turning or translating the entire character.
    points=[]
    for obj in objs:
        ev=obj.evaluated_get(deps)
        verts=array(ev.data.vertices,"co",3,np.float32)
        m=np.asarray(ev.matrix_world)
        ids=np.linspace(0,len(verts)-1,min(256,len(verts)),dtype=int)
        points.append(verts[ids]@m[:3,:3].T+m[:3,3])
    p=np.concatenate(points)
    anchors=p[np.linspace(0,len(p)-1,min(len(p),12),dtype=int)]
    return np.linalg.norm(p[:,None,:]-anchors[None,:,:],axis=2)


def independent_report(n,rec,objs,cfg,root,out,seals):
    errors=[]
    extra=list(image_files(objs))
    report=summary(objs)
    report["topology"]=stamp_mesh(objs)
    report["uv_corners"]=corner_stamp(objs,"uv")
    report["normals"]=corner_stamp(objs,"normal")
    report["sha256"]=hash_file(bpy.data.filepath)
    if report["missing"]:
        errors.append("Some material images are missing")
    if n==14:
        budget=rec.get("parts",{})
        from texture_transfer import mappings
        baked=mappings(cfg)
        names={o.name for o in objs}
        if not baked.keys()<=names or any(name==target for name,target in baked.items()):
            errors.append("Specify each baked HIGH object and a distinct LOW texture receiver")
        if set(budget)!=names or not all(type(size) is int and (size>0 or size==0 and name in baked)
                                        for name,size in budget.items()):
            errors.append("Distribute the triangle budget across every source part. Only mapped baked marks may use zero triangles")
        elif cfg["rules"].get("budget") and sum(budget.values())>cfg["rules"]["budget"]:
            errors.append("Plan is over budget")
        report["budget"]=budget
    if n in (15,16,20,22,23):
        kind=("GAME" if 20 in cfg["requested"] and n>=20 else
              "LOW" if n in (15,16) or 15 in cfg["requested"] else cfg["topology"])
        errors+=topology(objs,kind,cfg["rules"])
        errors+=construction(objs,cfg["rules"],root)
    if n in (16,22):
        import edge_flow
        import soundness
        deps=bpy.context.evaluated_depsgraph_get()
        report["flow"]={o.name:edge_flow.inspect(o.data,np.asarray(o.matrix_world),array) for o in objs}
        report["outline_helpers"]=[o.name for o in objs if any(m.show_viewport and ink_shell(o,m) for m in o.modifiers)]
        with without_ink(objs) as physical:
            report["solid"]=soundness.inspect([soundness.geometry(o.evaluated_get(physical),array) for o in objs])
        if any(r["crossing_pairs"] or r["inside_out_shells"] for r in report["solid"]):
            errors.append("Inverted or crossing faces")
        if any(r["skewed_quads"] for r in report["flow"].values()):
            errors.append("Skewed quads. Inspect the cage")
    if n==17:
        frames=rec.get("frames",[])
        if len(set(frames))<3 or not all(type(f) is int for f in frames):
            errors.append("Give neutral, middle and extreme frames")
        else:
            signatures=[]
            report["poses"]={}
            scene=bpy.context.scene
            before=scene.frame_current
            for frame in frames:
                scene.frame_set(frame)
                if set(select(rec.get("collection")))!=set(objs):
                    raise ValueError(f"Frame {frame}: the visible character changed during the pose check")
                deps=bpy.context.evaluated_depsgraph_get()
                sample=deformation_sample(objs,deps)
                if any(sample.shape!=x.shape for x in signatures):
                    errors.append("Vertex count changed during deformation")
                elif not any(np.allclose(x,sample,rtol=1.e-5,atol=1.e-5) for x in signatures):
                    signatures.append(sample)
                report["poses"][str(frame)]=summary(objs)
                snapshot(objs,out,seals,f"pose-{frame}")
            scene.frame_set(before)
            if len(signatures)<3:
                errors.append("Three distinct evaluated deformations are required. Moving the whole figure is insufficient")
    if n==18:
        for o in objs:
            normals=array(o.data.corner_normals,"vector",3,np.float32)
            if not len(normals) or not np.isfinite(normals).all() or (np.linalg.norm(normals,axis=1)<.9).any():
                errors.append(f"{o.name}: invalid corner normals")
    if n==19 or n in (20,21,22,23) and 19 in cfg["requested"]:
        domains=rec.get("domains",[".*"])
        if not domains or not all(isinstance(x,str) for x in domains):
            raise ValueError("Supply UV material domain regexes")
        report["uv"]=[]
        for domain in domains:
            check=check_domain(objs,re.compile(domain),None,array)
            report["uv"].append(check)
            if not check["tested_triangles"] or check["skipped_collapsed"] or check["skipped_nonfinite"]:
                errors.append(f"{domain}: unreadable or collapsed UVs")
            if check["positive_area_pairs"] and not valid_text(rec.get("shared_uv"),5):
                errors.append(f"{domain}: unexplained UV overlaps")
        if any(not o.data.uv_layers or any(not any(re.search(d,slot.material.name if slot.material else "") for d in domains) for slot in o.material_slots) for o in objs):
            errors.append("Missing UVs or unchecked material domain")
    if n==21:
        if not report["textures"]:
            errors.append("No material texture images")
        if rec.get("bake"):
            mask=finish_path(root,cfg,rec["bake"])
            extra.append(mask)
            report["bake"]=check_domain(objs,re.compile(".*"),None,array,mask=pixels(mask)[::-1,:,0]>.5)
            hit=report["bake"].get("bake_coverage",{})
            if not hit.get("expected_texels") or hit.get("missed_texels"):
                errors.append("Check bake hits before padding")
    if n!=17:
        snapshot(objs,out,seals,f"step-{n}",n in (14,15,16,20))
    return report,errors,extra


def execute():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--study",type=Path)
    g.add_argument("--project",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--step",type=int,choices=range(14,24),required=True)
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    n,out=args.step,args.out.resolve()
    if not bpy.app.background or not bpy.data.filepath or out.exists() or out.is_symlink():
        p.error("Open a .blend in a clean background process and choose a new output directory")
    step=Steps(args.study) if args.study else None
    if step and (waiting:=reasons(step,"13")):
        raise ValueError(waiting[0])
    root=step.items.parent if step else args.project.resolve()
    cfg=load(root/CONFIG)
    initial=scope(root,cfg,step)
    if n<22 and n not in cfg["requested"]:
        raise ValueError("This stage is outside the brief")
    states,done=final_states(root,step,through=n-1,with_chain=True)
    for k,r in states.items():
        if r["applicable"] and r["status"]!="PASSED":
            raise ValueError(f"Complete step {k} first. {r['reason']}")
    rec=cfg.get("evidence",{}).get(str(n),{})
    import texture_transfer
    transfers=texture_transfer.mappings(cfg)
    model=Path(bpy.data.filepath).resolve()
    src=finish_path(root,cfg,cfg["source"])
    if n==14 and model!=src:
        raise ValueError("Plan LOW from the exact confirmed source")
    if n in (15,20) and model==src:
        raise ValueError("Preserve the source and use a new revision for the master or split copy")
    last=records(root)
    if n==23 and hash_file(model)!=last[22]["audit"]["sha256"]:
        raise ValueError("Open the exact revision shown at step 22")
    if n==20 and any(hash_file(model)==last[k]["audit"]["sha256"] for k in (15,16) if k in last):
        raise ValueError("The delivery copy must be distinct from the master")
    objs=select(rec.get("collection"))
    if n==14 and cfg.get("source_collection") is not None:
        select(cfg["source_collection"])
    out.mkdir(parents=True)
    seals={}
    audit,errors,extra=independent_report(n,rec,objs,cfg,root,out,seals)
    audit["coverage"]=mesh_coverage(objs,rec.get("collection"))
    if n>15:
        previous=next((k for k in sorted(done,reverse=True) if k>14 and k in last),None)
        if previous and n!=20 and audit["topology"]!=last[previous]["audit"]["topology"]:
            errors.append(f"Topology drift since step {previous}. Recheck topology and dependent UV, normals, textures and deformation")
        if n==20 and previous and audit["triangles"]!=last[previous]["audit"]["triangles"]:
            errors.append("Triangle count changed while splitting the cage")
    if n>=18 and 17 in done:
        for k in ("bones","morphs"):
            if audit[k]<last[17]["audit"][k]:
                errors.append(f"Lost {k} since the motion check")
    if n>18 and 18 in done and audit["normals"]!=last[18]["audit"]["normals"]:
        errors.append("Corner normals changed after step 18. Recheck shading")
    if n>19 and 19 in done and audit["uv_corners"]!=last[19]["audit"]["uv_corners"]:
        errors.append("UV corners changed after step 19. Recheck the unwrap")
    if n>21 and 21 in done and audit["textures"]!=last[21]["audit"]["textures"]:
        errors.append("Texture set changed after step 21")
    if n in (15,16,22):
        views=cameras(audit["bounds"],turns=n==22)
        with without_ink(objs):
            candidate=surface_samples(objs)
            low=texture_transfer.receivers(transfers,objs,views)
            if n==22:
                from turn_check import check_turns
                audit["turned_color"],bad=check_turns(objs,out)
                errors.extend(bad)
        current=render_views(objs,views,out)
        reopen(src)
        source_objs=select(cfg.get("source_collection"))
        extra.extend(image_files(source_objs))
        source_summary=summary(source_objs)
        audit["reference"]=source_summary
        audit["source_coverage"]=mesh_coverage(source_objs,cfg.get("source_collection"))
        reference=render_views(source_objs,views,out)
        with without_ink(source_objs):
            surface=surface_samples(source_objs)
            audit["surface_fit"]=surface_agreement(surface,candidate)
            parallax={}
            audit["texture_receivers"]=texture_transfer.verify(transfers,low,source_objs,surface,views,
                                                               reference,current,audit["surface_fit"],parallax)
        missed=[k for k,r in audit["texture_receivers"].items() if not r["passed"]]
        if missed:
            errors.append(f"Missing or unmatched baked features on declared texture receivers: {missed}")
        if any(audit["surface_fit"]["failed"].values()):
            failed=sorted({name for names in audit["surface_fit"]["failed"].values() for name in names})
            errors.append(f"Surface mismatch against source on {failed[:12]}. Check local shape and missing parts. "
                          "For round sections try 10–12 sides or fit both the corners and edge midpoints. "
                          "Inspect both directions in surface_fit (95th percentile 3%, maximum 6% of local width)")
        audit["paired_views"]=paired(reference,current,out,seals,parallax=parallax,require_color=n==22 and (15 in cfg["requested"] or 21 not in cfg["requested"]))
        if not audit["paired_views"]["passed"]:
            failed=[k for k,r in audit["paired_views"]["views"].items() if not r["passed"]]
            errors.append(f"Source and candidate differ in {failed}. See paired renders and localized marks")
        snapshot(source_objs,out,seals,"reference",n in (15,16))
        if not np.allclose(audit["size"],source_summary["size"],rtol=.03,atol=1.e-5):
            errors.append("Bounding size drift exceeds 3% against the source")
    if n==23:
        audit["reopened"]=[]
        exact_surface=surface_samples(objs)
        if transfers and cfg.get("exports"):
            views=cameras(audit["bounds"],turns=True)
            approved=render_views(objs,views,out)
        for i,item in enumerate([model,*[finish_path(root,cfg,x) for x in cfg.get("exports",[])]]):
            reopen(item)
            imported=select(rec.get("collection") if i==0 else None)
            extra.extend(image_files(imported))
            current=summary(imported)
            only_mesh=item.suffix.lower()==".stl"
            agreement=surface_agreement(exact_surface,surface_samples(imported))
            audit["reopened"].append({"path":str(item),"sha256":hash_file(item),"surface_fit":agreement,"coverage":mesh_coverage(imported,rec.get("collection") if i==0 else None),
                                      "scope":"geometry only" if only_mesh else "geometry and attributes",**current})
            if not agreement["passed"]:
                errors.append(f"{item.name}: reopened surface does not match the reviewed revision")
            errors.extend(f"{item.name}: {why}" for why in compare_export(audit,current,geometry_only=only_mesh))
            if transfers and i:
                if only_mesh:
                    errors.append(f"{item.name}: geometry-only export cannot carry the declared painted features")
                else:
                    check=paired(approved,render_views(imported,views,out),out,seals,require_color=True,prefix=f"export-{i}-")
                    audit["reopened"][-1]["paired_views"]=check
                    if not check["passed"]:
                        errors.append(f"{item.name}: colors or contours changed after reopening the baked model")
            snapshot(imported,out,seals,f"reopened-{i}")
            extra.append(item)
    path=out/"audit.json"
    create(path,{"step":n,"model":str(model),"audit":audit,"errors":errors})
    record=dict(step=n,out=str(out),seals=seals,files=files([model,src,path,*extra,*(out/name for name in seals)]),
                audit=audit,scope=initial,prior=digest(done),tools=tools_key(),input=rec,errors=errors)
    write_receipt(root,record)
    print(f"Active character Finish: {root.as_posix()}\nStep {n}. Review {out}. Add codes and observed to reviews / {n} in {root/CONFIG}")
    if errors:
        raise ValueError("NOT READY. "+" | ".join(errors[:6]))


if __name__=="__main__":
    execute()
