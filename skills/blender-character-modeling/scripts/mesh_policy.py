"""Policy checks for the editable cage, deforming master and the triangulated copy."""
from pathlib import Path
import hashlib
import math
import re
import shutil
import tempfile
from contextlib import nullcontext
import numpy as np
import bpy
from blender_review import array
from contract import digest, hash_file, valid_text
from geometry_check import plain_name


def connected(mesh):
    if not mesh.vertices:
        return False
    neighbors=[[] for _ in mesh.vertices]
    for a,b in array(mesh.edges,"vertices",2,np.int32):
        neighbors[a].append(b)
        neighbors[b].append(a)
    visit=[0]
    seen=set(visit)
    while visit:
        for j in neighbors[visit.pop()]:
            if j not in seen:
                seen.add(j)
                visit.append(j)
    return len(seen)==len(mesh.vertices)


def topology(objects,kind,rules):
    bad=[]
    if kind not in ("HIGH","LOW","GAME") or not objects:
        raise ValueError("Choose HIGH, LOW or GAME for a nonempty mesh")
    triangles=0
    for o in objects:
        sides=array(o.data.polygons,"loop_total",1,np.int32).ravel()
        if not len(sides):
            bad.append(o.name+": empty cage")
            continue
        triangles+=int(sum(sides-2))
        if kind=="GAME":
            if (sides!=3).any():
                bad.append(f"{o.name}: the delivery copy still has unsplit faces")
            continue
        if (sides>4).any():
            bad.append(f"{o.name}: n-gon in an editable cage")
        tri=np.flatnonzero(sides==3).tolist()
        if tri:
            permitted=rules.get("triangles",{}).get(o.name,{})
            if kind=="HIGH" or rules.get("quad_only") or not valid_text(permitted.get("why"),4) or sorted(permitted.get("faces",[]))!=tri:
                bad.append(f"{o.name}: {len(tri)} triangles outside the exact LOW exception list")
        if kind=="HIGH":
            valence=np.bincount(array(o.data.edges,"vertices",2,np.int32).ravel())
            if len(valence) and valence.max()>=8:
                bad.append(f"{o.name}: polar convergence of {valence.max()} edges. Replace the fan with a patch")
    budget=rules.get("budget")
    if kind!="HIGH" and budget and triangles>budget:
        bad.append(f"{triangles} triangles exceed the cap of {budget}")
    return bad


def preservation(obj,key):
    if key=="keep_uv":
        if not obj.data.uv_layers:
            raise ValueError(f"{obj.name}: no source UVs to preserve")
        return digest([(layer.name,hashlib.sha256(array(layer.data,"uv",2,np.float32).tobytes()).hexdigest()) for layer in obj.data.uv_layers])
    if key=="keep_mesh":
        return digest([list(p.vertices) for p in obj.data.polygons])
    if key=="keep_morphs":
        shapes=obj.data.shape_keys
        if not shapes:
            raise ValueError(f"{obj.name}: missing morph targets")
        return digest([(k.name,hashlib.sha256(array(k.data,"co",3,np.float32).tobytes()).hexdigest()) for k in shapes.key_blocks])
    rig=obj.find_armature()
    if not rig or not rig.data.bones:
        raise ValueError(f"{obj.name}: no bound armature")
    return digest([[(b.name,b.parent.name if b.parent else "",np.asarray(b.matrix_local).round(6).tolist()) for b in rig.data.bones],
                   [[(obj.vertex_groups[g.group].name,round(g.weight,6)) for g in v.groups] for v in obj.data.vertices]])


def construction(objects,rules,folder):
    names={o.name:o for o in objects}
    errors=[]
    for name in rules.get("joined",[]):
        if name not in names or not connected(names[name].data):
            errors.append(f"{name}: requested continuous skin is absent or disconnected")
    eyes=rules.get("integral_eyes")
    if eyes:
        face=names.get(eyes["mesh"])
        groups=eyes["groups"]
        if not face or not groups or not connected(face.data):
            errors.append("Eye openings must be part of one connected facial surface")
        else:
            for key in groups:
                g=face.vertex_groups.get(key)
                if not g or sum(any(w.group==g.index and w.weight>.5 for w in v.groups) for v in face.data.vertices)<3:
                    errors.append(f"{face.name}: no connected eye region {key}")
    for key in ("keep_mesh","keep_uv","keep_rig","keep_morphs"):
        rule=rules.get(key)
        if not rule:
            continue
        path=(folder/rule["source"]).resolve()
        requested=rule["objects"]
        if not requested or path.suffix.lower()!=".blend" or hash_file(path)!=rule["sha256"]:
            raise ValueError(f"{key}: give the preserved source .blend, its original SHA256 and exact mesh names")
        # Blender cannot append from the open file. Compare against an immutable in-project copy in that case.
        same=Path(bpy.data.filepath).resolve()==path
        with (tempfile.TemporaryDirectory(dir=folder,prefix=".preserve-") if same else nullcontext()) as copy_dir:
            source=Path(shutil.copyfile(path,Path(copy_dir)/path.name)) if same else path
            with bpy.data.libraries.load(str(source),link=False) as (available,dest):
                if set(requested)-set(available.objects):
                    raise ValueError(f"{key}: source is missing a requested object")
                dest.objects=list(requested)
        for name,old in zip(requested,dest.objects):
            if name not in names or preservation(old,key)!=preservation(names[name],key):
                errors.append(f"{key}: {name} differs from its preserved source")
    ref=rules.get("reference")
    if ref:
        if not valid_text(ref.get("observed"),6) or hash_file(folder/ref["file"])!=ref["sha256"]:
            errors.append("Reconcile the wireframe with the specified construction reference")
    return errors


def material_images(objects):
    """Reachable material textures, including nested groups."""
    mats={s.material for o in objects for s in o.material_slots if s.material}
    used=set()
    for mat in mats:
        if not mat.node_tree:
            continue
        stack=[node for node in mat.node_tree.nodes if node.type=="OUTPUT_MATERIAL" and node.is_active_output]
        checked=set()
        while stack:
            node=stack.pop()
            if node in checked or node.mute:
                continue
            checked.add(node)
            if node.type=="TEX_IMAGE" and node.image:
                used.add(node.image)
            if node.type=="GROUP" and node.node_tree:
                stack.extend(n for n in node.node_tree.nodes if n.type=="GROUP_OUTPUT" and n.is_active_output)
            stack.extend(link.from_node for pin in node.inputs for link in pin.links if link.is_valid)
    return used


def image_files(objects):
    for image in material_images(objects):
        if not image.packed_file and image.source in {"FILE","TILED","SEQUENCE","MOVIE"}:
            path=bpy.path.abspath(image.filepath,library=image.library)
            if image.source=="TILED":
                for tile in image.tiles:
                    yield Path(path.replace("<UDIM>",str(tile.number)))
            else:
                yield Path(path)


def summary(objects):
    deps=bpy.context.evaluated_depsgraph_get()
    worlds=[]
    for o in objects:
        ev=o.evaluated_get(deps)
        xyz=array(ev.data.vertices,"co",3,np.float32)
        m=np.asarray(ev.matrix_world)
        worlds.append(xyz@m[:3,:3].T+m[:3,3])
    w=np.concatenate(worlds)
    if not np.isfinite(w).all() or not len(w):
        raise ValueError("Nonfinite or missing geometry")
    mats={s.material for o in objects for s in o.material_slots if s.material}
    used=material_images(objects)
    rigs={o.find_armature() for o in objects if o.find_armature()}
    return dict(meshes=len(objects),faces=sum(len(o.data.polygons) for o in objects),
                triangles=sum(sum(len(p.vertices)-2 for p in o.evaluated_get(deps).data.polygons) for o in objects),
                bounds=[w.min(axis=0).round(6).tolist(),w.max(axis=0).round(6).tolist()],
                size=np.ptp(w,axis=0).round(6).tolist(),materials=len(mats),textures=len(used),
                missing=[i.name for i in used if not i.size[0] or not i.size[1]],
                bones=sum(len(r.data.bones) for r in rigs),
                morphs=sum(len(o.data.shape_keys.key_blocks)-1 for o in objects if o.data.shape_keys),
                uv_meshes=sum(bool(o.data.uv_layers) for o in objects))


def surface_samples(objects):
    """Detached coordinates survive reopening the approved source in a clean Blender scene."""
    deps=bpy.context.evaluated_depsgraph_get()
    verts,triangles,samples=[],[],[]
    offset=0
    for o in objects:
        ev=o.evaluated_get(deps)
        mesh=ev.data
        m=np.asarray(ev.matrix_world)
        xyz=array(mesh.vertices,"co",3,np.float32)@m[:3,:3].T+m[:3,3]
        ids=array(mesh.loop_triangles,"vertices",3,np.int32)
        if not len(ids):
            raise ValueError(f"{o.name}: no surface to compare")
        verts.append(xyz)
        triangles.append(ids+offset)
        offset+=len(xyz)
        def subset(rows):
            return rows[np.linspace(0,len(rows)-1,min(len(rows),4096),dtype=int)]
        faces=xyz[subset(ids)]
        cloud=subset(xyz)
        axes=np.linalg.eigh(np.cov(cloud.T))[1]
        transverse=float(np.sort(np.ptp(xyz@axes,axis=0))[1])
        points=np.concatenate((cloud,faces.mean(axis=1),(faces[:,0]+faces[:,1])*.5))
        samples.append((o.name,points,transverse))
    return np.concatenate(verts),np.concatenate(triangles),samples


def surface_agreement(source,model):
    from mathutils.bvhtree import BVHTree
    def directed(reference,other):
        xyz,ids,_=reference
        tree=BVHTree.FromPolygons(xyz.tolist(),ids.tolist(),all_triangles=True)
        found={}
        for name,points,width in other[2]:
            distances=np.array([tree.find_nearest(p)[3] for p in points])
            p95=float(np.quantile(distances,.95))
            peak=float(distances.max())
            # The second principal span approximates a limb's width or the shorter
            # side of a plate. Bound numerical noise without charging a lip the height of a body.
            size=min(span,max(width,span/256))
            found[name]=dict(samples=len(points),span=size,p95=p95,worst=peak,
                             passed=p95<=size*.03 and peak<=size*.06)
        return dict(p95=max(x["p95"] for x in found.values()),worst=max(x["worst"] for x in found.values()),parts=found)
    span=max(1.e-6,float(np.ptp(source[0],axis=0).max()))
    both=dict(source_to_model=directed(model,source),model_to_source=directed(source,model))
    failed={k:[n for n,part in row["parts"].items() if not part["passed"]] for k,row in both.items()}
    return dict(**both,reference_span=span,failed=failed,passed=not any(failed.values()))


def compare_export(want,got,geometry_only=False):
    issues=[]
    for k in (("triangles",) if geometry_only else ("triangles","materials","bones","morphs","textures")):
        if want[k]!=got[k]:
            issues.append(f"{k} {want[k]} to {got[k]}")
    if not geometry_only and want["uv_meshes"] and (not got["uv_meshes"] or
                               want["uv_meshes"]==want["meshes"] and got["uv_meshes"]!=got["meshes"]):
        issues.append("lost UVs")
    if got["missing"]:
        issues.append(f"missing textures {got['missing']}")
    if not np.allclose(got["size"],want["size"],rtol=.005,atol=1.e-5):
        issues.append(f"size {want['size']} to {got['size']}")
    return issues
