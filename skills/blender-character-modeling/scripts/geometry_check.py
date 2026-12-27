"""Evaluate the actual Blender mesh in source pixels. No hand-entered model dimensions."""
import hashlib
import math
import numpy as np
import bpy
from mathutils.bvhtree import BVHTree
from blender_review import array
from contract import checked_joins, digest, parts_of
from metrology import compare_value, value
from projection import project


def mesh_data(obj,deps):
    ev=obj.evaluated_get(deps)
    mesh=ev.data
    xyz=array(mesh.vertices,"co",3,np.float32)
    transform=np.asarray(ev.matrix_world)
    xyz=xyz@transform[:3,:3].T+transform[:3,3]
    face=array(mesh.loops,"vertex_index",1,np.int32).ravel()
    edges=array(mesh.edges,"vertices",2,np.int32)
    if not len(face) or not np.isfinite(xyz).all():
        raise ValueError(f"{obj.name}: empty mesh or invalid coordinates")
    if np.unique(face).size!=len(xyz):
        raise ValueError(f"{obj.name}: remove loose vertices before measuring")
    return ev,xyz,edges,face


def fingerprint_mesh(obj,deps):
    ev,xyz,edges,face=mesh_data(obj,deps)
    h=hashlib.sha256()
    for a in (xyz,edges,face,array(ev.data.polygons,"loop_total",1,np.int32),
              array(obj.data.vertices,"co",3,np.float32),array(obj.data.loops,"vertex_index",1,np.int32),
              array(obj.data.polygons,"loop_total",1,np.int32)):
        h.update(a.tobytes())
    return h.hexdigest()


def plain_name(selector):
    if not isinstance(selector,str) or not selector or any(x in selector for x in "*?[]"):
        raise ValueError(f"Use exact object names or Object@VertexGroup, got {selector!r}")
    return selector.partition("@")[0]


class Geometry:
    def __init__(self,objects,plan,bindings):
        self.objects={o.name:o for o in objects}
        self.deps=bpy.context.evaluated_depsgraph_get()
        self.plan=plan
        self.units=bindings["units"]
        self.measures=bindings.get("measure",{})
        self.data={}
        self.keys={}
        self.group={}
        self.projected={}
        wanted=set(self.units)-set(plan["parts"])
        if wanted:
            raise ValueError(f"Unexpected units {sorted(wanted)}")
        used=set()
        for part,sels in self.units.items():
            if not isinstance(sels,list) or not sels or len(set(sels))!=len(sels):
                raise ValueError(f"{part}: give a nonempty unique list of selectors")
            stamps={}
            for sel in sels:
                name=plain_name(sel)
                used.add(name)
                ids=self.ids(sel)
                _,xyz,edges,_=self.data[name]
                if "@" in sel:
                    # Independent signatures for regions sharing a continuous skin.
                    touches=edges[np.isin(edges,ids).any(axis=1)]
                    stamps[sel]=hashlib.sha256(ids.tobytes()+xyz[ids].tobytes()+touches.tobytes()).hexdigest()
                else:
                    stamps[sel]=fingerprint_mesh(self.objects[name],self.deps)
            specific={k:v for k,v in self.measures.items() if k.split("@",1)[0].rpartition(".")[0]==part}
            carriers={}
            for item,region in bindings.get("items",{}).items():
                owner=plan.get("items",{}).get(item)
                if not owner:
                    raise ValueError(f"Unknown item region {item}")
                if owner["part"]==part:
                    selectors=region if isinstance(region,list) else [region]
                    carriers[item]=[(s,self.ids(s).tolist()) for s in selectors]
            self.keys[part]=digest([stamps,specific,carriers])
        if set(self.objects)!=used:
            raise ValueError(f"Unassigned visible objects {sorted(set(self.objects)-used)}. Keep only the active and already checked units")
        regions={}
        for part,sels in self.units.items():
            for sel in sels:
                name=plain_name(sel)
                regions.setdefault(name,{}).setdefault(part,[]).append(self.ids(sel))
        self.regions={}
        for name,units in regions.items():
            mapped=np.zeros(len(self.data[name][1]),bool)
            used_areas=set()
            for part,groups in units.items():
                ids=np.unique(np.concatenate(groups))
                if ids.tobytes() in used_areas or (len(units)>1 and len(ids)==len(mapped)):
                    raise ValueError(f"{name}: sharing a skin requires distinct regions per unit. Do not reuse the entire mesh")
                used_areas.add(ids.tobytes())
                mapped[ids]=True
                self.regions[part,name]=ids
            if not mapped.all():
                raise ValueError(f"{name}: {int((~mapped).sum())} unassigned vertices. Cover the entire visible surface with the current units")
        self.whole=list(self.objects)

    def ids(self,sel):
        if sel in self.group:
            return self.group[sel]
        name=plain_name(sel)
        if name not in self.objects:
            raise ValueError(f"{sel}: object missing from the visible evaluated model")
        obj=self.objects[name]
        if name not in self.data:
            self.data[name]=mesh_data(obj,self.deps)
        ev,xyz,_,_=self.data[name]
        if "@" in sel:
            group=obj.vertex_groups.get(sel.partition("@")[2])
            if group is None:
                raise ValueError(f"Missing vertex group {sel}")
            ids=np.array([v.index for v in ev.data.vertices if any(g.group==group.index and g.weight>.5 for g in v.groups)],dtype=int)
        else:
            ids=np.arange(len(xyz))
        if not len(ids):
            raise ValueError(f"{sel}: no evaluated vertices")
        self.group[sel]=ids
        return ids

    def selection(self,part):
        return [self.objects[n] for n in sorted({plain_name(s) for s in self.units[part]})]

    def pixels(self,view,sel):
        name=plain_name(sel)
        ids=self.ids(sel)
        key=(view.name,name)
        if key not in self.projected:
            self.projected[key]=project(view,self.data[name][1])
        return self.projected[key][ids]

    def bounds(self,view,selectors):
        xy=np.concatenate([self.pixels(view,s) for s in selectors])
        return np.r_[xy.min(axis=0),xy.max(axis=0)]

    def section(self,view,selectors,y):
        cuts=[]
        for sel in selectors:
            name=plain_name(sel)
            ids=self.ids(sel)
            edges=self.data[name][2]
            if "@" in sel:
                edges=edges[np.isin(edges,ids).all(axis=1)]
            points=self.pixels(view,name)
            a,b=points[edges].transpose(1,0,2)
            use=((a[:,1]-y)*(b[:,1]-y)<=0)&(np.abs(b[:,1]-a[:,1])>1.e-9)
            a,b=a[use],b[use]
            if len(a):
                cuts.extend(a[:,0]+(b[:,0]-a[:,0])*(y-a[:,1])/(b[:,1]-a[:,1]))
        if not cuts:
            raise ValueError(f"{view.name}: no mesh crosses row {y:.2f} in {selectors}")
        return min(cuts),max(cuts)

    def point(self,view,anchor):
        if not isinstance(anchor,dict) or "on" not in anchor:
            raise ValueError("An endpoint is {on: Object@Group, pick: center|left|right|top|bottom|index}")
        sel=anchor["on"]
        p=self.pixels(view,sel)
        which=anchor.get("pick","center")
        if which=="center":
            return (p.min(axis=0)+p.max(axis=0))/2
        if type(which) is int and 0<=which<len(p):
            return p[which]
        if which not in ("left","right","top","bottom"):
            raise ValueError(f"{sel}: bad endpoint selector {which}")
        col=int(which in ("top","bottom"))
        edge=(np.min if which in ("top","left") else np.max)(p[:,col])
        return np.mean(p[np.abs(p[:,col]-edge)<1.e-5],axis=0)

    def belongs(self,part,sel):
        name=plain_name(sel)
        if part=="whole":
            return name in self.whole
        region=self.regions.get((part,name))
        return region is not None and (len(region)==len(self.data[name][1]) or np.isin(self.ids(sel),region).all())

    def cross_width(self,view,selectors,a,b):
        """Follow the measured normal across the whole surface, ignoring interior vertex picks."""
        base=np.asarray(a,float)
        axis=np.asarray(b,float)-base
        length=float(np.linalg.norm(axis))
        if length<1:
            raise ValueError("width has no usable cross section")
        axis/=length
        normal=np.array([-axis[1],axis[0]])
        # Merge only connected intervals of the cross section. One continuous mesh may
        # contain two widely separated limbs, or a tight bent elbow crossed twice.
        cuts=[]
        for sel in selectors:
            name=plain_name(sel)
            xy=self.pixels(view,name)-base
            mesh=self.data[name][0].data
            tri=array(mesh.loop_triangles,"vertices",3,np.int32)
            if "@" in sel:
                tri=tri[np.isin(tri,self.ids(sel)).sum(axis=1)>=2]
            height=xy@normal
            signed=height[tri]
            tri=tri[(signed.min(axis=1)<=1.e-8)&(signed.max(axis=1)>=-1.e-8)]
            if not len(tri):
                continue
            d=height[tri]
            along=(xy@axis)[tri]
            other=np.roll(d,-1,axis=1)
            portions=np.divide(d,d-other,out=np.zeros_like(d),where=np.abs(d-other)>1.e-10)
            cut=along+portions*(np.roll(along,-1,axis=1)-along)
            cut=np.where(np.abs(d)<1.e-8,along,cut)
            valid=(d*other<0)|(np.abs(d)<1.e-8)
            lower=np.where(valid,cut,np.inf).min(axis=1)
            upper=np.where(valid,cut,-np.inf).max(axis=1)
            cuts.extend((float(lo),float(hi)) for lo,hi in zip(lower,upper) if lo<=hi)
        merged=[]
        for lo,hi in sorted(cuts):
            if merged and lo<=merged[-1][1]+1.e-4:
                merged[-1][1]=max(hi,merged[-1][1])
            else:
                merged.append([lo,hi])
        for lo,hi in merged:
            if lo<=length/2<=hi:
                return hi-lo,max(abs(lo),abs(hi-length))
        raise ValueError("no assigned mesh surrounds this measured section")

    def measure(self,key,row,view):
        op,part=row["op"],row["part"]
        default=self.whole if part=="whole" else self.units[part]
        chosen=self.measures.get(key,default)
        a,b=row["a"],row["b"]
        name=key.split("@",1)[0].rpartition(".")[2]
        role=self.plan["parts"].get(part)
        if part=="whole" and name=="span":
            hands=[sel for unit,sels in self.units.items() if self.plan["parts"][unit]=="hands" for sel in sels]
            if hands:
                chosen=hands
        if name in {"upper_width","forearm_width","hand_width","dorsal_depth","thigh_width","thigh_depth","calf_width","knee_width"}:
            return self.cross_width(view,default,a,b)
        if role in ("body","head") and self.plan.get("profile")!="human":
            if name in {"width","height","depth","jaw","chin"}:
                chosen=default
            if name=="chin_tip":
                return row["ground"]-self.bounds(view,default)[3],0.
        if role=="head" and self.plan.get("profile")=="human" and name in ("width","height","depth","skull_width","skull_depth"):
            # A trimmed group cannot stand in for the full cranium. For a covered skull
            # the board names the exposed boundaries, checked densely on each carrier.
            if any(e.get("feature")=="skull" and e.get("mode")=="mesh" for e in self.plan.get("items",{}).values()):
                chosen=default
        if isinstance(chosen,dict):
            pairs=chosen["a"],chosen["b"]
            contained=[self.belongs(part,c["on"]) for c in pairs]
            if not any(contained) or (op!="gap" and not all(contained)):
                raise ValueError(f"{key}: select anchors on their own part")
            u,v=[self.point(view,c) for c in pairs]
            return value(op,u,v,row["ground"]),max(np.linalg.norm(u-a),np.linalg.norm(v-b))
        if isinstance(chosen,str):
            chosen=[chosen]
        if not chosen or any(not self.belongs(part,s) for s in chosen):
            raise ValueError(f"{key}: choose a real region of the assigned mesh")
        x,y,X,Y=self.bounds(view,chosen)
        def worst(u,v,i):
            return max(abs(u-min(a[i],b[i])),abs(v-max(a[i],b[i])))
        if op=="row":
            x,X=self.section(view,chosen,(a[1]+b[1])/2)
            return X-x,worst(x,X,0)
        if op=="x":
            return X-x,worst(x,X,0)
        if op=="y":
            return Y-y,worst(y,Y,1)
        if op=="level":
            return row["ground"]-(y+Y)/2,0
        raise ValueError(f"{key}: bind both endpoints to actual mesh vertices or groups")

    def evaluate(self,table,views,figures,stage):
        errors,report=[],{}
        full=stage in ("blockout","layers","colors")
        rough=stage=="blockout"
        by_view={v.name:v for v in views}
        for key,r in table.items():
            if (not full and r["part"]!=stage) or (rough and not r["rough"]) or "target" not in r:
                continue
            try:
                camera=by_view[r["view"]]
                correction=getattr(camera,"correction",None)
                if correction is not None:
                    r=correction.measure(r)
                actual,offset=self.measure(key,r,camera)
            except (ValueError,KeyError,IndexError,TypeError) as e:
                errors.append(f"{key}: {e}")
                continue
            result=compare_value(r,float(actual))
            result.update(offset_px=round(float(offset),5),view=r["view"],source=r["source"],items=r.get("items",[]))
            if "primary" in r:
                result.update(primary=r["primary"],original_target=r["original_target"])
            # Equal widths in the wrong place are also failures.
            if offset>result["limit"]+1.e-5:
                result["passed"]=False
            report[key]=result
        if full:
            head=parts_of(self.plan,7)[0]
            for v in views:
                box=figures[v.name]["px"]
                actual=self.bounds(v,self.whole)
                h=box[3]-box[1]
                floor={"clear":1.,"ink":2.,"soft":3.}[self.plan["clarity"][v.name]]
                data=dict(target=h,scale=h,pct=.5,floor=floor)
                fit=compare_value(data,float(actual[3]-actual[1]))
                fit["offset_px"]=float(max(abs(actual[i]-box[i]) for i in (1,3)))
                fit["passed"] &= fit["offset_px"]<=fit["limit"]+1.e-6
                report[f"whole.height@{v.name}"]=fit
                for key,r in table.items():
                    bare=r["part"]==head and r["name"]=="height"
                    covered=r["part"]=="whole" and r["name"]=="covered_height"
                    if not (bare or covered) or r.get("view")!=v.name or key not in report:
                        continue
                    a=report[key]["actual"]
                    if a<=0:
                        errors.append("Head height must be positive")
                        continue
                    # Convert the head count ratio back to head pixels to apply this camera's pixel floor.
                    normalized=a*h/max(.001,actual[3]-actual[1])
                    ratio=compare_value(dict(target=r["target"],scale=r["target"],pct=1,floor=floor),float(normalized))
                    ratio.update(heads_ref=h/r["target"],heads_model=float((actual[3]-actual[1])/a))
                    label="head_ratio" if bare else "covered_ratio"
                    ratio["basis"]=key
                    report[f"whole.{label}@{v.name}"]=ratio
        for key,row in report.items():
            if not row["passed"]:
                errors.append(f"{key}: expected {row['expected']:.2f}, measured {row['actual']:.2f}, offset {row.get('offset_px',0):.2f}, limit {row['limit']:.2f} px")
        return report,errors

    def layer_gaps(self):
        body={o.name for n,r in self.plan["parts"].items() if r in ("head","trunk","body","arms","legs","feet","hands") for o in self.selection(n)}
        rows,errors={},[]
        joins=checked_joins(self.plan)
        for unit in parts_of(self.plan,10):
            if self.plan["parts"][unit] not in ("layer","shoes"):
                continue
            layer={o.name for o in self.selection(unit)}
            for name in layer:
                if name in body:
                    raise ValueError(f"{unit}: separate base and garment geometry for layer inspection")
                for own in body:
                    a,xyz,*_=self.data[own]
                    b,cloth,*_=self.data[name]
                    if ((xyz.min(axis=0)>cloth.max(axis=0))|(xyz.max(axis=0)<cloth.min(axis=0))).any():
                        continue
                    tree=BVHTree.FromPolygons(xyz.tolist(),[tuple(p.vertices) for p in a.data.polygons])
                    cover=BVHTree.FromPolygons(cloth.tolist(),[tuple(p.vertices) for p in b.data.polygons])
                    pairs=tree.overlap(cover)
                    samples=np.vstack([cloth,np.array([cloth[list(p.vertices)].mean(axis=0) for p in b.data.polygons])])
                    minimum=min(tree.find_nearest(p)[3] for p in samples[::max(1,len(samples)//4096)])
                    rows[f"{name} / {own}"]={"distance_sampled":float(minimum),"contact_pairs":len(pairs)}
                    if pairs:
                        crossings=[]
                        # A coplanar touch has no signed spread. A crossing has vertices on both sides of a face plane.
                        for i,j in pairs:
                            ia=a.data.polygons[i].vertices
                            ib=b.data.polygons[j].vertices
                            p=xyz[list(ia)]
                            normal=np.cross(p[1]-p[0],p[2]-p[0])
                            normal/=max(1.e-12,np.linalg.norm(normal))
                            offsets=(cloth[list(ib)]-p[0])@normal
                            if offsets.min() < -1.e-6 and offsets.max() > 1.e-6:
                                crossings.append((i,j))
                        if crossings:
                            # A reviewed seam covers these exact two meshes and these exact faces.
                            # Moving a sleeve, shoe, or contact invalidates the local decision.
                            key=f"{name} / {own}"
                            area=sorted(set(int(i) for i,_ in crossings))
                            outer=sorted(set(int(j) for _,j in crossings))
                            touched=np.unique([v for j in outer for v in b.data.polygons[j].vertices])
                            vertices=np.unique([v for i in area for v in a.data.polygons[i].vertices])
                            token=digest([name,own,sorted(crossings),xyz[vertices].round(7).tolist(),cloth[touched].round(7).tolist()])
                            location=np.stack((cloth[touched].min(axis=0),cloth[touched].max(axis=0)))
                            rows[key].update(contact=token,outer=name,inner=own,box=location.round(6).tolist(),
                                             crossing_count=len(crossings),faces=[outer,area])
                            decision=joins.pop((name,own),None)
                            if not decision or token!=decision["contact"]:
                                errors.append(f"{name} penetrates {own} at faces {outer[0]}/{area[0]}. Correct it or verify this exact opening in the contact report")
                            else:
                                rows[key].update(reviewed_join=decision)
            body|=layer
        if joins:
            errors.append(f"Remove obsolete or misnamed joins {list(joins)}")
        return rows,errors
