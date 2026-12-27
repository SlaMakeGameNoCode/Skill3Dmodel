"""Prove that a shallow HIGH feature survives on the declared textured LOW surface."""
import numpy as np
from mathutils.bvhtree import BVHTree
from line_art import widest
from finish_images import SIZE
from mesh_policy import summary,surface_samples
from overlay import Stage
from turn_check import owner_index


def mappings(config):
    items=config.get("evidence",{}).get("15",{}).get("texture_receivers",{})
    if (not isinstance(items,dict) or (items and 15 not in config["requested"])
            or any(not isinstance(x,str) or not x.strip() for pair in items.items() for x in pair)):
        raise ValueError("In LOW evidence 15, map each exact HIGH relief name to a textured LOW mesh in texture_receivers")
    return items


def masks(objects,names,views):
    stage=Stage(objects)
    order={n:i for i,n in enumerate(stage.copies,1)}
    result={n:{} for n in names}
    for v in views:
        x,z=v.place(0,0)
        owner=owner_index(stage,v,(SIZE,SIZE),x/v.unit,-z/v.unit)
        for name in result:
            result[name][v.name]=owner==order[name]
    return result


def receivers(items,objects,views):
    if not items:
        return None
    by_name={o.name:o for o in objects}
    trees={}
    for feature,name in items.items():
        if feature in by_name:
            raise ValueError(f"{feature}: use the normal surface comparison for retained geometry")
        obj=by_name.get(name)
        if obj is None or not obj.data.uv_layers:
            raise ValueError(f"{feature}: missing UV receiver {name}")
        audit=summary([obj])
        if not audit["textures"] or audit["missing"]:
            raise ValueError(f"{feature}: {name} needs a connected texture image")
        if name not in trees:
            xyz,faces,_=surface_samples([obj])
            trees[name]=BVHTree.FromPolygons(xyz.tolist(),faces.tolist(),all_triangles=True)
    return trees,masks(objects,trees,views)


def local_match(footprint,receiver,source,current,radius=1):
    """Allow only the small parallax attributable to the measured shallow relief."""
    y,x=np.nonzero(footprint)
    if len(x)<4:
        return None
    expected=source[y,x,:3]
    bg=(widest(footprint,4)>0)&~(widest(footprint,1)>0)&receiver
    if not bg.any():
        return dict(samples=len(x),passed=False,reason="no surrounding surface")
    surround=np.median(source[bg,:3],axis=0)
    contrast=np.max(abs(expected-surround),axis=1)
    distinct=(contrast>.095)&(source[y,x,3]>.85)
    best=np.full(len(x),np.inf)
    covered=np.zeros(len(x),bool)
    for dy in range(-radius,radius+1):
        for dx in range(-radius,radius+1):
            a,b=(y+dy).clip(0,SIZE-1),(x+dx).clip(0,SIZE-1)
            visible=receiver[a,b]&(current[a,b,3]>.85)
            covered|=visible
            gap=np.max(abs(expected-current[a,b,:3]),axis=1)
            best=np.minimum(best,np.where(visible,gap,np.inf))
    # A nearby blank face or the wrong receiver is never evidence of a bake.
    ink=best<np.minimum(.165,.55*contrast)
    support=float(np.mean(ink[distinct])) if distinct.any() else 0.
    exposure=float(np.mean(covered))
    return dict(samples=len(x),distinct=int(distinct.sum()),receiver_coverage=round(exposure,4),
                color_coverage=round(support,4),passed=bool(exposure>=.85 and support>=.72 and distinct.sum()>=3))


def verify(items,low,source_objects,surface,views,reference,current,fit,parallax=None):
    if not items:
        return {}
    trees,low_masks=low
    points={name:cloud for name,cloud,_ in surface[2]}
    unknown=set(items)-set(points)
    if unknown:
        raise ValueError(f"Missing exact HIGH source feature(s) {sorted(unknown)}")
    high_masks=masks(source_objects,items,views)
    proof={}
    scale=fit["reference_span"]
    pixels={v.name:v.unit for v in views}
    for feature,receiver in items.items():
        cloud=points[feature]
        tree=trees[receiver]
        distances=np.array([tree.find_nearest(p)[3] for p in cloud])
        distance=float(np.quantile(distances,.95))/scale
        maximum=float(distances.max())/scale
        size=float(np.ptp(cloud,axis=0).max())/scale
        results={}
        for view in reference:
            radius=min(2,max(1,int(np.ceil(.5+distance*scale/pixels[view]))))
            observed=local_match(high_masks[feature][view],low_masks[receiver][view],reference[view],current[view],radius)
            if observed:
                results[view]=dict(observed,radius_px=radius)
        passed=(size<=.20 and distance<=.006 and maximum<=.01 and
                any(r.get("distinct",0)>=6 for r in results.values()) and all(r["passed"] for r in results.values()))
        proof[feature]=dict(receiver=receiver,p95_height=distance,peak_height=maximum,span=size,
                            views=results,passed=bool(passed))
        if passed and parallax is not None:
            for v,row in results.items():
                reach=min(3,int(np.ceil(maximum*scale/pixels[v]+2**-.5)))
                if reach>1:
                    zone=widest(high_masks[feature][v],reach)>0
                    allowed=parallax.setdefault(v,np.zeros(zone.shape,np.uint8))
                    allowed[zone]=np.maximum(allowed[zone],reach)
        if passed and feature in fit["failed"]["source_to_model"]:
            fit["failed"]["source_to_model"].remove(feature)
            fit["source_to_model"]["parts"][feature]["verified_texture_receiver"]=receiver
    fit["passed"]=not any(fit["failed"].values()) and all(r["passed"] for r in proof.values())
    return proof
