"""Check which surface meets the source camera at visible landmarks and under sheer clothing."""
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from projection import matrix,perspective
from contract import visibility_pins,valid_text


def camera_ray(view,point,reach):
    if perspective(view):
        size=np.array(view.sheet["image_size"])
        u,v=np.array(point)/size*[2,-2]+[-1,1]
        inverse=np.linalg.inv(matrix(view))
        def world(z):
            p=inverse@np.array([u,v,z,1.])
            return Vector(p[:3]/p[3])
        a=world(-1)
        return a,(world(.99)-a).normalized()
    across,up=view.place(*point)
    return view.right*across+Vector((0,0,up))+view.toward*reach,-view.toward


def first_surface(view,point,reach,trees):
    origin,direction=camera_ray(view,point,reach)
    hits=[]
    for name,tree in trees.items():
        _,_,_,distance=tree.ray_cast(origin,direction)
        if distance is not None:
            hits.append((float(distance),name))
    return sorted(hits)


def visible(plan,geo,views,labels):
    checks,errors={},[]
    requests=[]
    for name,entry in plan["items"].items():
        if entry["mode"]!="mesh":
            continue
        for v,pins in visibility_pins(name,entry).items():
            for point in pins:
                requests.append((name,entry,v,point))
    if not requests:
        return checks,errors
    trees={name:BVHTree.FromObject(o,geo.deps) for name,o in geo.objects.items()}
    # Object trees are in local space. Keep a transformed ray per object, including nonuniform scale.
    class WorldTree:
        def __init__(self,name):
            self.tree=trees[name]
            self.m=geo.data[name][0].matrix_world.copy()
            self.inv=self.m.inverted()
        def ray_cast(self,origin,dir):
            loc,normal,idx,_=self.tree.ray_cast(self.inv@origin,(self.inv.to_3x3()@dir).normalized())
            return loc,normal,idx,(self.m@loc-origin).length if loc is not None else None
    world={n:WorldTree(n) for n in trees}
    reach=10+max(float(np.abs(d[1]).max()) for d in geo.data.values())*3
    sources={v.name:v for v in views}
    from steps import carried
    for name,entry,v,point in requests:
        view=sources[v]
        x,y=point
        x0,y0,x1,y1=view.box
        if not x0<=x<x1 or not y0<=y<y1 or not view.mask[int(y-y0),int(x-x0)]:
            raise ValueError(f"{name}/{v}: visibility pin is outside the original subject")
        correction=getattr(view,"correction",None)
        if correction is not None:
            point=(correction.apply([np.asarray(point)-correction.origin])[0]+correction.origin).tolist()
        hits=first_surface(view,point,reach,world)
        expected=[k.strip() for k in labels[name].split(",")]
        key=f"{name}/{v}/{x},{y}"
        checks[key]={"hits":[o for _,o in hits[:6]],"expected":expected}
        panels=[n for n,i in plan["items"].items() if (i.get("sheer") or {}).get("under")==name
                and isinstance(i["views"].get(v),list)]
        covered_by={obj for n in panels for obj in geo.objects if
                    any(carried(k.strip(),[obj]) for k in labels[n].split(","))}
        visible_hits=[hit for hit in hits if hit[1] not in covered_by]
        if not visible_hits or not any(carried(k,[visible_hits[0][1]]) for k in expected):
            errors.append(f"{key}: expected {expected} in front, saw {hits[0][1] if hits else 'background'}")
            continue
        if entry.get("sheer"):
            body=entry["sheer"].get("under")
            if body not in labels or not valid_text(entry["sheer"].get("visibility"),4):
                raise ValueError(f"{name}: name the underlying item and describe how visible it is in the source")
            gap=next((d-hits[0][0] for d,obj in hits[1:] if any(carried(k.strip(),[obj]) for k in labels[body].split(","))),None)
            checks[key]["ray_gap"]=gap
            if gap is None or gap<=0:
                errors.append(f"{key}: no separate {body} surface behind this layer")
    return checks,errors


def fabric_contrast(plan,geo,views,labels,folder):
    """Measure visible backing contrast on copies of the assembled model. Never edit the source."""
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from blender_review import flat_material
    from overlay import Stage
    from steps import carried

    reports,errors={},[]
    by_name={v.name:v for v in views}
    for item,entry in plan["items"].items():
        if not entry.get("sheer"):
            continue
        under=entry["sheer"]["under"]
        def carriers(key):
            return {o for o in geo.objects if any(carried(k.strip(),[o]) for k in labels[key].split(","))}
        cloth,backing=carriers(item),carriers(under)
        if not backing or not cloth or cloth.intersection(backing):
            raise ValueError(f"{item}: the cloth and its backing need distinct objects")
        stage=Stage(list(geo.objects.values()))
        stage.scene.cycles.samples=32
        stage.scene.cycles.use_adaptive_sampling=False
        stage.scene.render.dither_intensity=0
        neutral=[flat_material("Backing probe",(c,c,c)) for c in (0.,1.)]
        for view_name,pins in visibility_pins(item,entry).items():
            view=by_name[view_name]
            lo=np.floor(np.min(pins,axis=0)).astype(int)-5
            hi=np.ceil(np.max(pins,axis=0)).astype(int)+6
            # The fitted perspective camera is rendered at full resolution before cropping.
            if perspective(view):
                lo=np.maximum(lo,0)
                hi=np.minimum(hi,view.sheet["image_size"])
            box=tuple(map(int,(*lo,*hi)))
            def render(material,covered,tmp):
                for name in cloth:
                    stage.copies[name].hide_render=not covered
                for name in backing:
                    mesh=stage.copies[name].data
                    if mesh.materials:
                        for i in range(len(mesh.materials)):
                            mesh.materials[i]=material
                    else:
                        mesh.materials.append(material)
                rgba=stage.shoot(view,box,1,Path(tmp)/"probe.png")
                return rgba[...,:3]*rgba[...,3:4]
            with TemporaryDirectory(dir=folder) as tmp:
                def delta(covered):
                    return np.abs(render(neutral[1],covered,tmp)-render(neutral[0],covered,tmp))
                exposed,covered=delta(False),delta(True)
            for point in pins:
                key=f"{item}/{view_name}/{point[0]},{point[1]}"
                x,y=np.floor(point).astype(int)-lo
                area=np.s_[max(0,y-1):y+2,max(0,x-1):x+2]
                plain=float(np.mean(exposed[area]))
                seen=float(np.mean(covered[area]))
                ratio=seen/plain if plain>1/255 else None
                reports[key]=dict(under=under,exposed_delta=plain,covered_delta=seen,visible_contrast=ratio,
                                  source_observation=entry["sheer"]["visibility"])
                if ratio is None:
                    errors.append(f"{key}: the named backing cannot be seen even with this layer removed")
                elif seen<=1/255:
                    errors.append(f"{key}: opaque at the marked pixel. No measurable contrast from {under} through the fabric")
    return reports,errors
