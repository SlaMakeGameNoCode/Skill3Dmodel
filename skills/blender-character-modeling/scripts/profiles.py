"""Dense comparison of each traced path with its projected surface, including occlusion.
No user-selected vertex, nearest mark or whole-figure average supplies these measurements.
"""
import math
import numpy as np
from contract import FLOORS,region_bindings
from feature_pixels import pupil_size,visible_feature,thin_stroke
from projection import matrix,perspective
from geometry_check import plain_name
from line_art import even,draw,widest
from steps import carried
from surface_checks import check_widths, hidden_pixels, directional_evidence, detailed_extent, later_overlap

# Features that need an identifiable surface of their own, even on a continuous skin.
DETAILS={"eye","iris","pupil","lash","brow","mouth","lip","glint","eyelid"}
SKIP_ROUGH={"fringe","back","locks","prop"}
FINE_DETAILS={"finger","toe","nail","fingernail","toenail"}


def profile_index(plan,views):
    rows={}
    for vi,v in enumerate(views,1):
        for i,(label,item) in enumerate(plan["items"].items(),1):
            paths=item["views"][v]
            if not isinstance(paths,list):
                continue
            part=item["part"]
            role=plan["parts"][part]
            rough=(role not in SKIP_ROUGH and item["mode"]=="mesh" and item["feature"] not in FINE_DETAILS and
                   (role!="head" or item["group"]=="head" and item["feature"] not in ("cheek","forehead")))
            key=f"{part}.trace@{vi}-{i}"
            rows[key]=dict(part=part,item=label,mode=item["mode"],view=v,paths=paths,rough=rough,feature=item["feature"])
    return rows


def raster(xyz,tri,shape):
    """Frontmost depth at original pixel centers. Work in bounded batches, including tiny faces."""
    h,w=shape
    dst=np.full((h,w),-np.inf,dtype=np.float32)
    if not len(tri):
        return dst
    for begin in range(0,len(tri),16000):
        abc=xyz[tri[begin:begin+16000]]
        low=np.maximum(np.ceil(abc[:,:,:2].min(axis=1)-.5).astype(int),0)
        high=np.minimum(np.floor(abc[:,:,:2].max(axis=1)-.5).astype(int),[w-1,h-1])
        dims=np.maximum(high-low+1,0)
        sizes=dims[:,0]*dims[:,1]
        ids=np.flatnonzero(sizes)
        if not len(ids):
            continue
        ends=np.cumsum(sizes[ids])
        for offset in range(0,int(ends[-1]),196608):
            at=np.arange(offset,min(int(ends[-1]),offset+196608))
            i=ids[np.searchsorted(ends,at,side="right")]
            # Convert each flattened triangle rectangle index to an image sample.
            local=at-(np.cumsum(sizes)[i]-sizes[i])
            x=low[i,0]+local%dims[i,0]
            y=low[i,1]+local//dims[i,0]
            a,b,c=abc[i].transpose(1,0,2)
            p,q=b-a,c-a
            u=x+.5-a[:,0]
            v=y+.5-a[:,1]
            det=p[:,0]*q[:,1]-p[:,1]*q[:,0]
            valid=np.abs(det)>1.e-10
            det[~valid]=1.
            s=(u*q[:,1]-v*q[:,0])/det
            t=(v*p[:,0]-u*p[:,1])/det
            valid&=(s>=-1.e-7)&(t>=-1.e-7)&(s+t<=1.0000001)
            z=a[:,2]+s*p[:,2]+t*q[:,2]
            np.maximum.at(dst,(y[valid],x[valid]),z[valid])
    return dst


def boundary(mask):
    m=np.pad(mask,1)
    return mask&~(m[1:-1,:-2]&m[1:-1,2:]&m[:-2,1:-1]&m[2:,1:-1])


def outline(mask):
    m=np.pad(mask,1)
    adjacent=m[1:-1,:-2]|m[1:-1,2:]|m[:-2,1:-1]|m[2:,1:-1]
    return boundary(mask)|(~mask&adjacent)


def jump(depth,scale):
    finite=np.isfinite(depth)
    result=np.zeros_like(finite)
    for axis in (0,1):
        p=np.roll(depth,1,axis)
        diff=np.zeros_like(depth)
        np.subtract(depth,p,out=diff,where=finite&np.isfinite(p))
        hit=np.abs(diff)>scale
        if axis: hit[:,0]=False
        else: hit[0,:]=False
        result|=hit|np.roll(hit,-1,axis)
    return result


class Appearance(dict):
    def __init__(self):
        super().__init__()
        self.rgb={}


def appearance_edges(geo,views,folder):
    """Measure actual shaded images in isolated CPU render scenes, without reference plates."""
    from overlay import Stage
    from tempfile import TemporaryDirectory
    from pathlib import Path
    stage=Stage(list(geo.objects.values()))
    stage.scene.cycles.samples=4
    pictures=Appearance()
    with TemporaryDirectory(dir=folder) as tmp:
        for view in views:
            # Supersample the calibrated view so a subpixel tip is repeatable.
            h,w=view.mask.shape
            scale=2 if max(h,w)<=1600 else 1
            pic=stage.shoot(view,view.box,scale,Path(tmp)/"surface.png")
            pic=pic.reshape(h,scale,w,scale,4).mean(axis=(1,3))
            alpha=pic[...,3:4]
            rgb=pic[...,:3]*alpha+(1-alpha)
            edges=np.zeros(rgb.shape[:2],bool)
            for axis in (0,1):
                change=np.max(np.abs(np.diff(rgb,axis=axis)),axis=2)>.055
                if axis==0:
                    edges[1:]|=change
                    edges[:-1]|=change
                else:
                    edges[:,1:]|=change
                    edges[:,:-1]|=change
            pictures[view.name]=edges
            pictures.rgb[view.name]=rgb
    return pictures


def distances(points,edges,reach):
    """Distance to the closest edge within reach. A miss stays explicitly over the limit."""
    x,y=np.floor(points).astype(int).T
    h,w=edges.shape
    d=np.full(len(x),float(reach+1)**2)
    # A small window is enough, because we test against a local pixel error limit.
    for j in range(-reach,reach+1):
        yy=y+j
        for i in range(-reach,reach+1):
            xx=x+i
            valid=(xx>=0)&(xx<w)&(yy>=0)&(yy<h)
            chosen=np.flatnonzero(valid)
            near=chosen[edges[yy[chosen],xx[chosen]]]
            if len(near):
                d[near]=np.minimum(d[near],(xx[near]+.5-points[near,0])**2+(yy[near]+.5-points[near,1])**2)
    return np.sqrt(d)


def longest_run(misses,closed):
    if not np.any(misses):
        return 0
    m=np.r_[misses,misses] if closed else misses
    borders=np.flatnonzero(np.diff(np.r_[False,m,False].astype(int)))
    return int(min(len(misses),max(borders[1::2]-borders[::2])))


class Projection:
    def __init__(self,geo,view):
        self.geo=geo
        self.view=view
        self.origin=np.asarray(view.box[:2])
        self.shape=view.mask.shape
        self.depth=np.full(self.shape,-np.inf,dtype=np.float32)
        self.features={}
        self.cache={}
        self.cam=matrix(view) if perspective(view) else None
        for name in geo.objects:
            region,depth=self.object(name)
            np.maximum(self.depth[region],depth,out=self.depth[region])

    def object(self,sel):
        if sel in self.cache:
            return self.cache[sel]
        name=plain_name(sel)
        ev,xyz,_,_=self.geo.data[name]
        mesh=ev.data
        triangles=mesh.loop_triangles
        ids=np.empty(3*len(triangles),dtype=np.int32)
        triangles.foreach_get("vertices",ids)
        tri=ids.reshape(-1,3)
        if "@" in sel:
            active=np.zeros(len(xyz),bool)
            active[self.geo.ids(sel)]=True
            tri=tri[active[tri].sum(axis=1)>=2]
            if not len(tri):
                raise ValueError(f"{sel}: no faces for this visible region")
        points=self.geo.pixels(self.view,name)-self.origin
        if self.cam is None:
            z=(xyz@np.asarray(self.view.toward))/self.view.unit
        else:
            z=1./(xyz@self.cam[3,:3]+self.cam[3,3])
        xy=points[self.geo.ids(sel)]
        low=np.clip(np.floor(xy.min(axis=0)-2).astype(int),0,self.shape[::-1])
        high=np.clip(np.ceil(xy.max(axis=0)+2).astype(int),0,self.shape[::-1])
        x,y=low
        X,Y=high
        region=np.s_[y:Y,x:X]
        depth=raster(np.column_stack((points-low,z)),tri,(Y-y,X-x))
        self.cache[sel]=(region,depth)
        return region,depth

    def epsilon(self,z):
        if self.cam is None:
            return 1.e-5
        return np.where(np.isfinite(z),np.maximum(1.e-10,np.abs(z)*2.e-6),0.)

    def folds(self,sel,region,z):
        """Locate self-occluding folds and material seams on the actual projected polygons."""
        if sel in self.features:
            return self.features[sel]
        name=plain_name(sel)
        ev,xyz,edges,_=self.geo.data[name]
        mesh=ev.data
        count=len(mesh.loops)
        points=self.geo.pixels(self.view,name)-self.origin
        indices=np.empty(count,dtype=np.int32)
        mesh.loops.foreach_get("edge_index",indices)
        sizes=np.empty(len(mesh.polygons),dtype=np.int32)
        mesh.polygons.foreach_get("loop_total",sizes)
        mats=np.empty(len(sizes),dtype=np.int32)
        mesh.polygons.foreach_get("material_index",mats)
        signs=np.empty(count,dtype=np.int32)
        mesh.loops.foreach_get("vertex_index",signs)
        pos=points[signs]
        starts=np.cumsum(sizes)-sizes
        after=np.roll(pos,-1,axis=0)
        after[starts+sizes-1]=pos[starts]
        orientation=np.add.reduceat(pos[:,0]*after[:,1]-pos[:,1]*after[:,0],starts)
        side=np.repeat(2*mats+(orientation>=0).astype(int),sizes)
        high=np.zeros(len(edges),dtype=np.int32)
        low=np.full(len(edges),2*max(1,len(mesh.materials))+2,dtype=np.int32)
        np.maximum.at(high,indices,side)
        np.minimum.at(low,indices,side)
        active=high!=low
        if "@" in sel:
            keep=np.zeros(len(points),bool)
            keep[self.geo.ids(sel)]=True
            active&=keep[edges].all(axis=1)
        a,b=edges[active].T
        result=np.zeros(z.shape,bool)
        if len(a):
            length=np.linalg.norm(points[b]-points[a],axis=1)
            n=np.minimum(np.ceil(2*length).astype(int)+1,4096)
            idx=np.repeat(np.arange(len(n)),n)
            t=(np.arange(len(idx))-(np.cumsum(n)-n)[idx])/np.maximum(n[idx]-1,1)
            u,v=a[idx],b[idx]
            xy=points[u]+t[:,None]*(points[v]-points[u])
            x,y=np.floor(xy-[region[1].start,region[0].start]).astype(int).T
            ok=(x>=0)&(y>=0)&(x<z.shape[1])&(y<z.shape[0])
            if self.cam is None:
                d=(xyz@np.asarray(self.view.toward))/self.view.unit
                tolerance=max(2,.008*max(self.shape))
            else:
                # Interpolate the same reciprocal camera-space depth as the z buffer.
                d=1./(xyz@self.cam[3,:3]+self.cam[3,3])
                focal=max(np.linalg.norm(self.cam[0,:3])*self.view.sheet["image_size"][0]/2,1.)
                tolerance=None
            depth=d[u]+t*(d[v]-d[u])
            visible=z[y[ok],x[ok]]
            if tolerance is None:
                tolerance=np.where(np.isfinite(visible),np.abs(visible)*2./focal,0.)
            ok[ok]&=depth[ok]>=visible-tolerance
            result[y[ok],x[ok]]=True
        self.features[sel]=result
        return result

    def masks(self,selectors,through=()):
        depth=self.depth
        if through:
            # Only a specifically declared backing is measured behind a sheer panel.
            # Color and delivery separately probe real optical transmission on that panel.
            depth=np.full(self.shape,-np.inf,dtype=np.float32)
            for name in self.geo.objects:
                if name not in through:
                    region,z=self.object(name)
                    np.maximum(depth[region],z,out=depth[region])
        raw=np.zeros(self.shape,bool)
        seen=np.zeros_like(raw)
        crease=np.zeros_like(raw)
        for sel in selectors:
            region,z=self.object(sel)
            has=np.isfinite(z)
            raw[region]|=has
            seen[region]|=has&(z>=depth[region]-self.epsilon(depth[region]))
            crease[region]|=self.folds(sel,region,z)
            if self.cam is None:
                crease[region]|=jump(z,max(4,.014*max(self.shape)))
        return raw,seen,crease


def item_selectors(geo,entry,labels,bindings):
    unit,name=entry["part"],entry["item"]
    by_item=bindings.get("items",{}).get(name)
    ids=[k.strip() for k in labels.get(name,"").split(",") if k.strip()]
    pool=geo.units[unit]
    if by_item is not None:
        chosen=by_item if isinstance(by_item,list) else [by_item]
        if not chosen or any(not geo.belongs(unit,sel) for sel in chosen):
            raise ValueError(f"{name}: bind the visible region on its own unit")
        if ids and any(not any(carried(key,[plain_name(s)]) for key in ids) for s in chosen):
            raise ValueError(f"{name}: item region and named carrier differ")
    else:
        chosen=[s for s in pool if any(carried(k,[plain_name(s)]) for k in ids)]
    if not chosen:
        if not ids:
            chosen=list(pool)
        else:
            raise ValueError(f"{name}: missing its carrier in {unit}")
    return chosen


def check_profile(coords,edge,closed,floor,percent,context=None):
    points=even(coords,.85)
    span=float(np.ptp(coords,axis=0).max())
    # Use the transverse extent, never the length of a long stroke, as the
    # scale for local distance. The two-dimensional slice test checks both sides.
    centered=points-points.mean(axis=0)
    axes=np.linalg.eigh(centered.T@centered)[1]
    local=float(np.ptp(centered@axes,axis=0).min())
    limit=max(float(floor),percent*local)
    # A boundary pixel is at most half a pixel diagonally from its cell boundary.
    radius=limit+math.sqrt(.5)
    hard_limit=radius+max(1.5,.65*limit)
    residual=distances(points,edge,math.ceil(hard_limit))
    missed=residual>radius
    interior_pending=0
    if context is not None:
        # The exterior must match at every stage. Some interior lines are contributed by
        # later occluders or surface paint. Test support here and recheck them in the assembly.
        exterior,support=context
        inside=distances(points,exterior,math.ceil(floor+1))>floor+math.sqrt(.5)
        near=distances(points,support,math.ceil(floor+1))<=floor+math.sqrt(.5)
        pending=missed&inside&near
        interior_pending=int(pending.sum())
        missed&=~pending
    gap=longest_run(missed,closed)
    peak=float(residual[missed].max()) if missed.any() else 0.
    return dict(local_span_px=round(local,3),peak_miss_px=round(peak,3),hard_limit=round(hard_limit,3),samples=len(points),span_px=round(span,3),limit=round(limit,4),awaiting_assembly=interior_pending,
                resolution_limited=percent*local<floor,verified_samples=int(len(points)-missed.sum()-interior_pending),
                coverage=round(float(np.mean(~missed)),4),median_px=round(float(np.median(residual)),4),
                p95_px=round(float(np.percentile(residual,95)),4),max_missed_run=gap,
                passed=bool(peak<=hard_limit and np.mean(missed)<=.15 and gap<=max(3,min(math.ceil(len(points)*.12),math.ceil(3*limit)))))


def evaluate_paths(plan,geo,views,curves,labels,bindings,stage,painted=None):
    index=profile_index(plan,curves)
    owners=region_bindings(plan,curves)
    rows,errors={},[]
    full=stage in ("layers","colors","delivery","outline","blockout")
    rough=stage=="blockout"
    for view in views:
        active={k:e for k,e in index.items() if e["view"]==view.name and (full or e["part"]==stage)
                and (not rough or e["rough"]) and (e["mode"]!="paint" or painted is not None)}
        if not active and (not full or rough):
            continue
        projection=Projection(geo,view)
        if full and not rough:
            errors.extend(hidden_pixels(plan,geo,projection,labels,bindings,view.name,item_selectors))
        exterior=outline(getattr(getattr(view,"correction",None),"expected",view.mask))
        floor=FLOORS[plan["clarity"][view.name]]
        rim=widest(exterior,int(math.ceil(floor+1)))>0
        perimeter=None if full else rim
        paint_by_unit={}
        for n,row in curves[view.name]["curves"].items():
            item=plan["items"].get(row["item"])
            if item and item["mode"]=="paint":
                if item["part"] not in paint_by_unit:
                    paint_by_unit[item["part"]]=np.zeros(view.mask.shape,bool)
                coords=np.asarray(row["pixels"])-projection.origin
                if getattr(view,"correction",None) is not None:
                    coords=view.correction.apply(coords)
                draw(paint_by_unit[item["part"]],coords,True)
        through={}
        if full:
            for row in active.values():
                sheer=plan["items"][row["item"]].get("sheer")
                if sheer:
                    carriers=item_selectors(geo,row,labels,bindings)
                    through.setdefault(sheer["under"],set()).update(plain_name(s) for s in carriers)
        claims={}
        base_surfaces=set()
        head_meshes=set()
        if plan["profile"]=="human" and not rough:
            for row in active.values():
                if row["mode"]=="mesh" and row["feature"] in {"skull","jaw","chin","cheek","neck"}:
                    for sel in item_selectors(geo,row,labels,bindings):
                        base_surfaces.add((plain_name(sel),geo.ids(sel).tobytes()))
                        head_meshes.add(plain_name(sel))
        for key,entry in active.items():
            part,item,feature=entry["part"],entry["item"],entry["feature"]
            role=plan["parts"][part]
            try:
                if entry["mode"]=="paint":
                    selectors=geo.units[part]
                    raw,seen,crease=projection.masks(selectors)
                    edge=painted[view.name]&(widest(seen,int(floor))>0)
                else:
                    selectors=item_selectors(geo,entry,labels,bindings)
                    if feature in DETAILS and plan["profile"]=="human":
                        signature=tuple(sorted((plain_name(s),geo.ids(s).tobytes()) for s in selectors))
                        if base_surfaces.intersection(signature) or any(
                                plain_name(s) in head_meshes and len(geo.ids(s))==len(geo.ids(plain_name(s))) for s in selectors):
                            raise ValueError(f"{item}: the entire head cannot stand in for a distinct facial feature")
                        for region in signature:
                            if region in claims:
                                raise ValueError(f"{item}: this surface is already assigned to {claims[region]}. Use distinct facial geometry")
                        claims.update({region:item for region in signature})
                        if any(len(geo.ids(s))<3 for s in selectors):
                            raise ValueError(f"{item}: visible geometry needs real faces")
                    raw,seen,crease=projection.masks(selectors,through.get(item))
                    edge=outline(seen)|outline(raw)|crease
                    if feature in DETAILS and any("@" in sel for sel in selectors):
                        # A boundary drawn by selecting arbitrary skin vertices has no
                        # visual meaning unless a fold, an occlusion or a material supports it.
                        _,visible_surface,actual=projection.masks(sorted({plain_name(s) for s in selectors}))
                        edge&=actual|outline(visible_surface)
                    if full and not rough:
                        # A single lucky ray or the outline of a hidden surface cannot prove
                        # that the depicted eyes, fasteners or earrings are actually visible.
                        edge&=widest(seen,1)>0
                    if painted is not None:
                        rendered=painted[view.name]&(widest(seen,int(floor))>0)
                        if feature in DETAILS:
                            edge=rendered
                        elif part in paint_by_unit:
                            # An enclosed color region on fabric can end at a printed
                            # border. It is shared only at an interior, traced and
                            # rendered print. The print has its own contrast check.
                            reach=int(math.ceil(floor))
                            shared=widest(paint_by_unit[part],reach)>0
                            edge|=rendered&shared&~(widest(exterior,reach)>0)
                    if not seen.any() and not rough:
                        raise ValueError(f"{item}/{view.name}: no visible surface in front of the camera")
                if full and not rough:
                    # Resolve the source labels again against the assembled, occlusion-tested surface.
                    regions=curves[view.name].get("audit",{}).get("regions",{})
                    for ident,region in regions.items():
                        if owners[view.name][ident]!=item:
                            continue
                        center=np.asarray(region["center"])-projection.origin
                        correction=getattr(view,"correction",None)
                        if correction is not None:
                            center=correction.apply([center])[0]
                        x,y=np.floor(center).astype(int)
                        radius=int(math.ceil(floor))
                        if not seen[max(0,y-radius):y+radius+1,max(0,x-radius):x+radius+1].any():
                            raise ValueError(f"{item}/{view.name}: color patch {ident} has no visible carrier near {region['center']}. Correct the trace owner or the model")
                paths={}
                strokes=[]
                for n in entry["paths"]:
                    line=curves[view.name]["curves"][n]
                    coords=np.asarray(line["pixels"],float)-projection.origin
                    correction=getattr(view,"correction",None)
                    if correction is not None:
                        coords=correction.apply(coords)
                    strokes.append(coords)
                    context=None
                    if (rough or not full) and feature not in DETAILS:
                        context=(exterior,raw)
                    elif painted is None and part in paint_by_unit:
                        context=(exterior,paint_by_unit[part])
                    paths[n]=check_profile(coords,edge,line.get("closed",False),floor,.02 if role in ("head","arms","legs","trunk","body") else .03,context)
                    if correction is not None:
                        paths[n]["primary"]=correction.primary
                        paths[n]["corrected_pixels"]=int(np.sum(np.linalg.norm(coords+projection.origin-np.asarray(line["pixels"]),axis=1)>.001))
                    if entry["mode"]=="paint" and hasattr(painted,"rgb"):
                        flow=directional_evidence(painted.rgb[view.name],coords)
                        paths[n]["directional_contrast"]=flow
                        if feature not in DETAILS:
                            paths[n]["passed"]&=flow
                sections={}
                if (role=="body" or role in {"arms","hands","legs","feet","trunk"} and feature not in FINE_DETAILS) and entry["mode"]=="mesh":
                    from overlay import ink_shell
                    shells=[]
                    for sel in selectors:
                        obj=geo.objects[plain_name(sel)]
                        for m in obj.modifiers:
                            if m.show_render and ink_shell(obj,m) and projection.cam is None:
                                shells.append(abs(m.thickness)*np.median(obj.matrix_world.to_scale())/view.unit)
                    control=dict(reference=getattr(getattr(view,"correction",None),"expected",view.mask),
                                 rim=rim,ink=min(2*floor,2*float(np.median(shells))) if shells else 0.)
                    sections=check_widths(strokes,seen,floor,perimeter,**control)
                    # At blockout a loose garment can already hide the shoulder. A
                    # genuinely exposed flank still has to fit the underlying solid.
                    # Evaluate the entire set of cuts together. Never pick the better side per row.
                    if rough and not sections["passed"] and np.any(raw&~seen):
                        solid=check_widths(strokes,raw,floor,perimeter,**control)
                        if solid["passed"] and solid["samples"]==sections["samples"]:
                            sections=dict(solid,requires_assembly=True,occluded_fit=sections)
                if sections and full and role in ("arms","legs","hands","feet","body"):
                    # One short cut at the wrist is no evidence for the rest of the forearm.
                    y,x=np.nonzero(seen)
                    if len(x):
                        length=max(float(np.ptp(x)),float(np.ptp(y)))
                        broad=len(x)/max(1.,length)
                        elongated=role!="body" or length>=1.65*broad
                        if elongated and length>=max(12,5*floor) and broad>=max(4,2*floor) and (
                                sections["samples"]<3 or sections.get("covered_span",0)<.20*length):
                            raise ValueError(f"{item}/{view.name}: trace both visible flanks along the limb. Only {sections['samples']} paired cuts across {sections.get('covered_span',0):.1f} px of a {length:.1f} px projection")
                bounded=len(strokes)==1 and line.get("closed",False)
                coords=np.concatenate(strokes)
                paint=entry["mode"]=="paint"
                foreground=None
                appearance={}
                diameter={}
                if feature in DETAILS and hasattr(painted,"rgb"):
                    foreground,appearance=visible_feature(view.picture[...,:3],painted.rgb[view.name],coords,feature,floor,paint=paint)
                if paint and feature in DETAILS:
                    if not hasattr(painted,"rgb"):
                        raise ValueError(f"{item}/{view.name}: painted detail needs the actual rendered colors")
                    if foreground is not None:
                        local=foreground&seen
                        if not local.any():
                            raise ValueError(f"{item}/{view.name}: painted detail is missing from its carrier")
                        support=outline(local)&painted[view.name]
                        for n,stroke in zip(entry["paths"],strokes):
                            fit=check_profile(stroke,support,curves[view.name]["curves"][n].get("closed",False),floor,.02)
                            paths[n]["paint_coverage"]=fit["coverage"]
                            paths[n]["passed"]&=fit["passed"]
                    else:
                        for path,stroke in zip(paths.values(),strokes):
                            contrast=path["directional_contrast"]
                            if feature in ("mouth","lip","lash","brow"):
                                contrast|=thin_stroke(painted.rgb[view.name],stroke)
                            path["passed"]&=contrast
                if not paint and bounded and feature=="pupil" and seen.any() and (seen&raw).sum()>=.85*raw.sum():
                    points=np.concatenate([geo.pixels(view,sel) for sel in selectors])
                    diameter=pupil_size(np.ptp(coords,axis=0),np.ptp(points,axis=0),floor)
                bad_extent=feature in DETAILS and not paint and not detailed_extent(feature,coords,seen,floor,bounded=bounded)
                deferred=0
                if bad_extent and not full and role=="head":
                    later=later_overlap(view,plan,curves[view.name],seen,owners[view.name])
                    if later.any() and (seen&~later).any() and detailed_extent(feature,np.concatenate(strokes),seen&~later,floor,bounded=bounded):
                        deferred=int(later.sum())
                        bad_extent=False
                if bad_extent or not diameter.get("passed",True):
                    bad_extent=True
                    errors.append(f"{item}/{view.name}: visible feature size differs from its trace")
                if not appearance.get("passed",True):
                    bad_extent=True
                    reason=appearance.get("reason") or (f"rendered width {appearance['actual_px']} px, "
                                                         f"source {appearance['expected_px']} px")
                    errors.append(f"{item}/{view.name}: {reason}")
                failed=[n for n,p in paths.items() if not p["passed"]]
                if failed:
                    errors.append(f"{item}/{view.name}: projected outline misses "+", ".join(f"{n} ({paths[n]['coverage']:.0%} covered)" for n in failed))
                if sections and not sections["passed"]:
                    overall=sections.get("uniform",{})
                    if not overall.get("passed",True):
                        errors.append(f"{item}/{view.name}: sustained width differs by {overall['delta']} px across {overall['samples']} exposed cuts (limit {overall['limit']} px)")
                    elif sections.get("local_band",0)>sections.get("band_limit",0):
                        errors.append(f"{item}/{view.name}: local width near {sections['center']} deviates by {sections['local_band']} px across seven cuts after accounting for ink (limit {sections['band_limit']} px)")
                    else:
                        errors.append(f"{item}/{view.name}: cross sections differ around {sections['center']}, expected {sections['expected']} px, got {sections['actual']} px")
                rows[key]=dict(items=[item],view=view.name,selectors=selectors,paths=paths,source="traced",sections=sections,
                               visible_color=appearance,diameter=diameter,
                               passed=not failed and not bad_extent and sections.get("passed",True),coverage=min(p["coverage"] for p in paths.values()),
                               error=max(p["max_missed_run"] for p in paths.values()),
                               resolution_limited=any(p["resolution_limited"] for p in paths.values()),
                               awaiting_assembly=deferred+sum(p["awaiting_assembly"] for p in paths.values()))
            except (KeyError,ValueError,IndexError) as e:
                errors.append(str(e))
    return rows,errors
