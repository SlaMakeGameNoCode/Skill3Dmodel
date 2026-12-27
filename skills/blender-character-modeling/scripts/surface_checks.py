"""Independent surface support. A label or a region boundary alone never supplies a crease."""
import numpy as np
from sections import paired_sections,summarize,width_bias
from line_art import even
from geometry_check import plain_name


def check_widths(paths,mask,floor,exterior=None,*,reference=None,rim=None,ink=0.):
    checks=paired_sections(paths,mask,floor,exterior=exterior)
    if reference is None or not checks:
        return summarize(checks)
    # Paired traces can run along either edge of an ink stroke. On exposed
    # limbs compare against the drawing's actual occupied run, including the
    # projected thickness of a verified inverted outline on each side.
    measured=paired_sections(paths,mask,floor,exterior=rim)
    source=paired_sections(paths,reference,floor,exterior=rim)
    valid=[(r[2],m[2]+ink) for r,m in zip(source,measured)
           if r[1]>=6 and abs(r[2]-r[1])<=2*floor+1 and r[2]>0]
    control={}
    if len(valid)>=9:
        control=width_bias(*np.asarray(valid).T)
        control["ink"]=round(ink,3)
    return summarize(checks,control)


def hidden_pixels(plan,geo,pj,labels,bindings,view,resolve):
    errors=[]
    for name,item in plan["items"].items():
        if item["mode"] not in ("mesh","hidden") or isinstance(item["views"][view],list):
            continue
        role=plan["parts"][item["part"]]
        # The back of the head being visible does not expose a hidden chin or skull
        # landmark on the same continuous surface. Test dedicated anatomy independently.
        if role=="head" and item["feature"] in {"skull","nose","jaw","chin","neck","cheek","ear","forehead"}:
            shared=any(j!=name and e["part"]==item["part"] and labels.get(j)==labels.get(name)
                       for j,e in plan["items"].items())
            if shared and name not in bindings.get("items",{}):
                if (plan.get("profile")=="human" and item["mode"]=="hidden" and
                        item["feature"] in {"jaw","chin","nose"}):
                    errors.append(f"{name}/{view}: bind the covered region with items (Object@VertexGroup) to verify its occlusion")
                continue
        try:
            chosen=resolve(geo,dict(item=name,part=item["part"]),labels,bindings)
        except (ValueError,KeyError) as e:
            errors.append(f"{name}/{view}: hidden carrier is missing ({e})")
            continue
        pixels=np.zeros(pj.shape,bool)
        for selector in chosen:
            box,z=pj.object(selector)
            pixels[box]|=np.isfinite(z)&(z>=pj.depth[box]-pj.epsilon(pj.depth[box]))
        if pixels.any():
            y,x=np.nonzero(pixels)
            pos=[int(x[0]+pj.origin[0]),int(y[0]+pj.origin[1])]
            errors.append(f"{name}/{view}: declared hidden but {len(x)} pixels visible near {pos}. Fix the covering or trace the exposed region")
    return errors


def face_measurements(plan,geo,labels,bindings,table):
    """A point on the head near an eye is not a measurement of the eye surface."""
    from profiles import item_selectors
    if plan.get("profile")!="human":
        return []
    errors=[]
    for key,row in table.items():
        stem=row["name"].split("_")[0]
        if stem not in ("eye","brow","mouth") or "target" not in row or row["part"] not in geo.units:
            continue
        items=[n for n in row.get("items",[]) if plan["items"][n]["feature"]==stem]
        if not items or any(plan["items"][n]["mode"]=="paint" for n in items):
            continue
        owners={}
        for n in items:
            try:
                selectors=item_selectors(geo,dict(part=row["part"],item=n),labels,bindings)
            except (ValueError,KeyError):
                selectors=[]
            owners[n]=selectors
        pick=geo.measures.get(key,geo.units[row["part"]])
        anchors=list(pick.values()) if isinstance(pick,dict) else [{"on":m} for m in ([pick] if isinstance(pick,str) else pick)]
        hit=set()
        for anchor in anchors:
            sel=anchor["on"]
            who=set()
            for item,regions in owners.items():
                for region in regions:
                    if plain_name(sel)!=plain_name(region):
                        continue
                    ids=geo.ids(sel)
                    if type(anchor.get("pick")) is int:
                        ids=ids[anchor["pick"]:anchor["pick"]+1]
                    if len(ids) and np.isin(ids,geo.ids(region)).all():
                        who.add(item)
            if not who:
                errors.append(f"{key}: {sel} is not the traced {stem} surface. Bind the actual feature, including both sides for spacing")
                break
            hit.update(who)
        if row["name"]=="eye_spacing" and len(hit)<2:
            errors.append(f"{key}: spacing needs one independent anchor on each eye")
    return errors


def directional_evidence(pixels,coords):
    """Compare the actual contrast normal to a painted path with tangential clutter.
    A busy checkerboard near a claimed stripe is not a continuous boundary.
    """
    points=even(coords,.85)
    if len(points)<3:
        return True
    delta=np.gradient(points,axis=0)
    tangent=delta/np.maximum(np.linalg.norm(delta,axis=1,keepdims=True),1.e-6)
    normal=np.stack([-tangent[:,1],tangent[:,0]],axis=1)
    h,w=pixels.shape[:2]
    def sample(p):
        x,y=np.floor(p).astype(int).T
        return pixels[y.clip(0,h-1),x.clip(0,w-1),:3]
    plus,minus=[np.mean([sample(points+sign*normal*d) for d in (1.,1.65,2.25)],axis=0) for sign in (-1,1)]
    v=plus-minus
    amp=np.linalg.norm(v,axis=1)
    side=np.mean([np.linalg.norm(sample(points+sign*normal*1.75+tangent*1.5)-
                                sample(points+sign*normal*1.75-tangent*1.5),axis=1) for sign in (-1,1)],axis=0)
    # A real edge may bend and its contrast may vary, but two sides remain coherent locally.
    coherent=(amp>.045)&(amp>side*.8)
    if len(points)>9:
        same=(v[3:]*v[:-3]).sum(1)>0.
        # A check pattern can align with a short fixed lag by accident. Its
        # light/dark direction keeps reversing over the length of the path.
        # Give every supported sample one vote so a few hard silhouette
        # corners cannot manufacture a consistent contrast for an empty band.
        unit=v/np.maximum(amp[:,None],1.e-6)
        agreement=np.linalg.norm(unit[amp>.045].sum(axis=0))/len(points)
        if same.mean()<.6 or agreement<.35:
            return False
    return bool(coherent.mean()>=.55)


def later_overlap(view,plan,curves,mask,owners):
    """At the isolated head only, find pixels with specific evidence of a later occluder.
    The assembly still checks every exposed pixel of the completed face.
    """
    deferred=np.zeros_like(mask)
    y,x=np.nonzero(mask)
    origin=np.asarray(view.box[:2])
    for key,patch in curves.get("audit",{}).get("regions",{}).items():
        owner=plan["items"].get(owners[key],{})
        if owner.get("group") not in {"hair","clothes","accessories"} or owner.get("mode")!="mesh":
            continue
        a,b,c,d=np.array(patch["bounds"])-np.tile(origin,2)
        local=(x>=a)&(x<c)&(y>=b)&(y<d)
        if not local.any():
            continue
        u,v=x[local],y[local]
        same=np.max(abs(255*view.picture[v,u,:3]-patch["rgb"]),axis=1)<=6
        deferred[v[same],u[same]]=True
    return deferred


def detailed_extent(feature,coords,seen,floor,*,bounded=False):
    """Check reverse extent and both axes of a resolved, closed pupil."""
    if feature not in {"iris","pupil","brow","glint","lash","mouth","lip"} or not seen.any():
        return True
    y,x=np.nonzero(seen)
    low=np.array([min(x),min(y)],float)
    high=np.array([max(x)+1,max(y)+1],float)
    extent=np.ptp(coords,axis=0)
    if feature=="pupil" and bounded and extent.min()>=max(4.,2*floor):
        # Closed pupils have two opposing edges. Compare the diameter directly
        # instead of allowing the full stroke floor independently on each side.
        allowed_diameter=np.maximum(1.25,.15*extent)
        if np.any(np.abs((high-low)-extent)>allowed_diameter):
            return False
    allowed=np.maximum(floor+1.,.04*extent)
    # A line represents the exposed side of an open curve, hence enforce only
    # the axis with clear extent. A closed curve also constrains the other one.
    test=(extent>=max(3.,2*floor))
    return bool(np.all(((low>=coords.min(0)-allowed)&(high<=coords.max(0)+allowed))|~test))
