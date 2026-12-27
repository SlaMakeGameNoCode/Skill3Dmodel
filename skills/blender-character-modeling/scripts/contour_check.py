"""Verify, classify and render named source paths. Input coordinates remain reusable by Drawing."""
import json
import numpy as np
from contract import GROUPS, FLOORS, ownership, valid_text, visibility_pins
from metrology import pin_on_traces
from line_art import draw, even, enlarged, widest
from measure_sheet import write
from regions import resolve

COLORS = {
    "silhouette": (.94,.065,.09), "head": (1.,.39,.02), "face": (1.,.49,.045), "hair": (.99,.77,.005),
    "body": (.0,.68,.29), "clothes": (.03,.38,.99), "accessories": (.62,.045,.93)
}


def catalog_lines(view):
    for i,(kind,line) in enumerate(view.drawing()):
        xy = line+view.box[:2]
        yield dict(id=i, kind=kind, length=round(float(np.linalg.norm(np.diff(xy,axis=0),axis=1).sum()),1),
                   bounds=np.r_[xy.min(axis=0),xy.max(axis=0)].round(1).tolist(), start=xy[0].round(1).tolist())


def selected(view, index):
    if type(index) is not int or not 0<=index<len(view.drawing()):
        raise ValueError(f"{view.name}: choose a valid detected id from candidates.json")
    kind, ps = view.drawing()[index]
    if not len(ps):
        raise ValueError(f"{view.name}/{index}: empty path")
    return dict(points=[[round(float(u),7) for u in view.exact(*(p+view.box[:2]))] for p in ps],
                snap="detected", detected=index, closed=bool(np.linalg.norm(ps[-1]-ps[0])<1.5), moved_px=[0.,0.])


def strokes(paths, shape):
    mask = np.zeros(shape,bool)
    for path in paths:
        draw(mask, path, True)
    return mask


def near(mask, path):
    pts=even(path,0.5)
    x,y=np.floor(pts).astype(int).T
    h,w=mask.shape
    good=(x>=-1)&(y>=-1)&(x<=w)&(y<=h)
    return (mask[y.clip(0,h-1),x.clip(0,w-1)] > 0) & good


def check_pins(view,curves,plan):
    shape=view.mask.shape
    tolerance=round(FLOORS[plan["clarity"][view.name]])
    for item,entry in plan["items"].items():
        for point in visibility_pins(item,entry).get(view.name,[]):
            x,y=np.floor(np.asarray(point)-view.box[:2]).astype(int)
            owned=[curves[n] for n in entry["views"][view.name]]
            if not (0<=y<shape[0] and 0<=x<shape[1] and view.mask[y,x] and pin_on_traces(point,owned,tolerance)):
                raise ValueError(f"{view.name}/{item}: visible_at {point} must be inside this item's traced region on the source")


def mild_light(view,path,reason,curves,plan,tolerance):
    """Only an open, low-contrast shift of the same surface can be a lighting note."""
    if not isinstance(reason,dict) or reason.get("kind") not in ("shadow","highlight") or not valid_text(reason.get("why"),6):
        return False
    item=plan["items"].get(reason.get("item"),{})
    keys=item.get("views",{}).get(view.name)
    if not isinstance(keys,list) or not keys or item.get("mode")=="omit" or np.linalg.norm(path[0]-path[-1])<1.5:
        return False
    ps=even(path,1.)
    if len(ps)<2:
        return False
    owned=[curves[n] for n in keys]
    if not all(pin_on_traces(pt+view.box[:2],owned,tolerance) for pt in ps[::max(1,len(ps)//10)]):
        return False
    delta=np.gradient(ps,axis=0)[:,::-1]*[1,-1]
    delta*=2.5/np.maximum(np.linalg.norm(delta,axis=1,keepdims=True),.01)
    h,w=view.mask.shape
    colors=[]
    for scale in (-1.,1.):
        x,y=np.floor(ps+scale*delta).astype(int).T
        if ((x<0)|(x>=w)|(y<0)|(y>=h)).any() or not view.mask[y,x].all():
            return False
        colors.append(view.picture[y,x,:3])
    a,b=colors
    chroma=lambda x:x/np.maximum(.12,x.max(axis=1,keepdims=True))
    consistent=(np.abs(chroma(a)-chroma(b)).max(axis=1)<.10)&(np.abs(a-b).max(axis=1)<.23)
    return bool(consistent.mean()>=.90)


def border_info(path,paid):
    fit=near(paid,path)
    starts=np.flatnonzero(np.diff(np.r_[False,~fit,False].astype(int)))
    longest=max((j-i for i,j in zip(starts[::2],starts[1::2])),default=0)
    if np.linalg.norm(path[0]-path[-1])<1.5 and len(starts)>2 and not fit[0] and not fit[-1]:
        longest=max(longest,starts[1]+len(fit)-starts[-2])
    return dict(samples=len(fit),missed=int((~fit).sum()),share=round(float(fit.mean()),4),
                longest_gap_px=round(float(longest)*.5,2))


def unclaimed(view,audit):
    """Locate every uncovered internal segment, including sub-tolerance gaps, in source coordinates."""
    out=.30+.50*view.picture[...,:3]
    for key,row in audit.get("edges",{}).items():
        if row["missed"]:
            pts=even(view.drawing()[int(key)][1],.5)
            for first,last in row["gaps"]:
                draw(out,pts[max(0,first-1):last+1],(1.,.03,.03) if row["state"]=="open" else (1.,.65,.02),2)
    for row in audit.get("regions",{}).values():
        if not row["item"]:
            a,b,c,d=np.array(row["bounds"])-np.tile(view.box[:2],2)
            draw(out,np.asarray([(a,b),(c,b),(c,d),(a,d),(a,b)]),(.95,.01,.69),2)
    return out


def check_covered_profile(plan,view,curves,tolerance):
    """A covering named in prose must actually extend over the claimed region."""
    from contract import covering_items,structural_profile
    if plan.get("profile")!="human" or view.entry.get("view",view.name)=="back":
        return
    angle=view.entry.get("view",view.name)
    items=plan["items"]
    def points(names):
        traces=[np.asarray(curves[k]["pixels"]) for n in names if isinstance(items[n]["views"][view.name],list)
                for k in items[n]["views"][view.name]]
        return np.concatenate(traces) if traces else np.empty((0,2))
    def landmark(*features):
        return points([n for n,i in items.items() if i["feature"] in features])
    eyes=landmark("eye","iris","brow")
    lower=landmark("mouth","chin","jaw")
    cheek=landmark("cheek")
    for name,item in items.items():
        key=item["feature"]
        if (item["mode"]=="omit" or isinstance(item["views"][view.name],list)
                or not structural_profile(key,{view.name:{"view":angle}}) or len(landmark(key))):
            continue
        covers=covering_items(items,item,view.name)
        anchors=points(covers)
        if not len(anchors):
            raise ValueError(f"{view.name}/{name}: missing traced covering for {key}")
        lo,hi=anchors.min(0)-tolerance,anchors.max(0)+tolerance
        # Use observed features, never a fixed human template. A front jaw
        # needs coverage on both sides. A one-sided lock leaves the other free.
        if key in ("jaw","chin"):
            top=max(eyes[:,1],default=-np.inf)
            bottom=max(cheek[:,1],default=-np.inf)
            lip=landmark("mouth")
            if len(lip):
                top=max(top,float(lip[:,1].min()))
            if np.isfinite(bottom) and np.isfinite(top) and bottom>top:
                top+=(bottom-top)*(.65 if key=="chin" else .20)
            horizontal=landmark("eye") if key=="jaw" else lip
            if angle=="front" and len(horizontal):
                xmin,xmax=horizontal[:,0].min(),horizontal[:,0].max()
                left,right=xmin+.25*(xmax-xmin),xmax-.25*(xmax-xmin)
            else:
                left,right=-np.inf,np.inf
            # Fail if an entire side is exposed even when multiple narrow
            # coverings have a combined bounding box spanning the face.
            reach=[points([c]) for c in covers]
            reach=[p for p in reach if len(p) and p[:,1].max()+tolerance>=top]
            covered=bool(reach) and (not np.isfinite(left) or all(
                any(p[:,0].min()-tolerance<=x<=p[:,0].max()+tolerance for p in reach)
                for x in (left,right)))
        else:
            covered=(not len(eyes) or hi[1]>=eyes[:,1].min()) and (
                     not len(lower) or lo[1]<=lower[:,1].max())
        if not covered:
            raise ValueError(f"{view.name}/{name}: {', '.join(covers)} does not cover the {key} in the drawing. Trace the exposed profile")


def validate(view, curves, plan, audit=None):
    own=ownership(plan,view.name)
    if own.keys()!=curves.keys():
        raise ValueError(f"{view.name}: missing traces {sorted(own.keys()-curves.keys())}, unassigned {sorted(curves.keys()-own.keys())}")
    found=view.drawing()
    outside=[p for kind,p in found if kind=="outline"]
    if not outside:
        raise ValueError(f"{view.name}: no source silhouette")
    tolerance=round(FLOORS[plan["clarity"][view.name]])
    shape=view.mask.shape
    # Draw lines into the crop raster instead of accepting the snapper's self-reported success.
    detected=widest(strokes([p for _,p in found],shape),tolerance)
    rim=widest(strokes(outside,shape),tolerance)
    traced, whole, signatures=[],[],set()
    for name,c in curves.items():
        group,item=own[name]
        if c.get("snap")=="none" or c.get("origin","original")!="original":
            raise ValueError(f"{view.name}/{name}: an unsnapped/proxy curve is a hidden construction guide only. Trace visible marks on the original")
        xy=np.array([view.to_pixel(*pt) for pt in c["points"]],float)
        path=xy-view.box[:2]
        if not np.isfinite(path).all() or len(path)<2 or np.ptp(path,axis=0).max()<1:
            raise ValueError(f"{view.name}/{name}: empty, non-finite or subpixel path")
        token=path.round(2).tobytes()
        if token in signatures or path[::-1].round(2).tobytes() in signatures:
            raise ValueError(f"{view.name}/{name}: the same trace cannot stand in for two items")
        signatures.add(token)
        on_edge=near(rim if group=="silhouette" else detected,path)
        share=float(on_edge.mean())
        start_stop=np.flatnonzero(np.diff(np.r_[False,~on_edge,False].astype(int)))
        missed=max((end-start for start,end in zip(start_stop[::2],start_stop[1::2])),default=0)
        if share < (.975 if group=="silhouette" else .90) or missed>max(6,4*tolerance):
            raise ValueError(f"{view.name}/{name}: {share:.1%} of the trace lies on source edges. Fix the path or visibility")
        c.update(group=group,item=item,origin="original",pixels=xy.round(4).tolist(),on_a_line=round(share,4))
        traced.append(path)
        if group=="silhouette":
            whole.append(path)
    check_pins(view,curves,plan)
    check_covered_profile(plan,view,curves,tolerance)
    paid=widest(strokes(whole,shape),tolerance)
    coverage=[]
    for path in outside:
        fit=near(paid,path)
        coverage.append(float(fit.mean()))
        if coverage[-1]<.975:
            raise ValueError(f"5.1 {view.name}: only {coverage[-1]:.1%} of a silhouette loop is covered. Complete the red line")
    paid=widest(strokes(traced,shape),max(2,tolerance))
    if audit is None:
        audit={}
    audit["regions"]=resolve(view,curves,plan,tolerance)
    audit["edges"]={}
    unmatched=[]
    for i,(kind,path) in enumerate(found):
        if kind=="outline" or len(path)<2:
            continue
        stats=border_info(path,paid)
        if stats["longest_gap_px"]>max(2,1.5*tolerance) or stats["share"]<.80:
            note=plan.get("other_borders",{}).get(view.name,{}).get(str(i))
            stats["state"]="lighting" if mild_light(view,path,note,curves,plan,tolerance) else "open"
            if stats["state"]=="open":
                unmatched.append(i)
        else:
            stats["state"]="within_tolerance" if stats["missed"] else "covered"
        stats["gaps"]=[]
        if stats["missed"]:
            missing=~near(paid,path)
            stats["gaps"]=np.flatnonzero(np.diff(np.r_[False,missing,False].astype(int))).reshape(-1,2).tolist()
        audit["edges"][str(i)]=stats
    unknown=[k for k,r in audit["regions"].items() if r["item"] is None]
    audit["totals"]=dict(regions=len(audit["regions"]),unowned=len(unknown),edges=len(audit["edges"]),
                         open=len(unmatched),samples=sum(row["samples"] for row in audit["edges"].values()),
                         missed=sum(row["missed"] for row in audit["edges"].values()))
    if unmatched or unknown:
        raise ValueError(f"{view.name}: unassigned source edges {unmatched[:20]}, unowned color patches {unknown[:20]}. "
                         "Trace missing marks on their own item. Use region_owners for ambiguous contacts. Only open lighting edges can use other_borders")
    return coverage


def render_group(view, curves, zoom, group=None):
    gray=(view.picture[...,:3]@np.array([.3,.59,.11],dtype=np.float32))
    base=np.repeat((.16+.48*gray)[...,None],3,axis=2)
    crop=np.zeros(2,dtype=int)
    focus=group in ("face","head")
    if focus:
        pts=np.concatenate([c["pixels"] for c in curves.values() if c["group"] in ("head","face")])-view.box[:2]
        # Keep the entire head in both crops, even if no mouth was selected.
        chin=getattr(view,"sheet",{}).get("landmarks",{}).get("Chin")
        if chin is not None:
            pt=np.asarray(chin)-view.box[:2]
            pts=np.vstack((pts,pt,[pt[0],view.sheet["top_y"]-view.box[1]]))
        padding=max(10,round(float(np.ptp(pts,axis=0).max())*.12))
        crop=np.maximum(0,np.floor(pts.min(axis=0)).astype(int)-padding)
        X,Y=np.minimum(view.mask.shape[::-1],np.ceil(pts.max(axis=0)).astype(int)+padding)
        base=base[crop[1]:Y,crop[0]:X]
        zoom=int(np.clip(round(1250/max(base.shape[:2])),1,32))
    image=enlarged(base,zoom).copy()
    side=74 if focus else 0
    if focus:
        image=np.pad(image,((0,0),(side,side),(0,0)),constant_values=.95)
    lines=[]
    for i,c in enumerate(curves.values(),1):
        if group is None or c["group"]==group:
            lines.append((i,(np.asarray(c["pixels"])-view.box[:2]-crop)*zoom+[side,0],COLORS[c["group"]]))
    # White key line keeps the trace legible over any reference color.
    for _,path,color in lines:
        draw(image,path,(1.,1.,1.),9 if color==COLORS["silhouette"] else 5)
    for _,path,color in sorted(lines,key=lambda item:item[2]!=COLORS["silhouette"]):
        draw(image,path,color,7 if color==COLORS["silhouette"] else 3)
    occupied=[]
    h,w=image.shape[:2]
    if focus:
        # Dense facial references need enough vertical space for every index.
        left_count=sum(p[:,0].mean()<w/2 for _,p,_ in lines)
        space=max(0,25*max(left_count,len(lines)-left_count)+6-h)
        if space:
            image=np.pad(image,((space//2,space-space//2),(0,0),(0,0)),constant_values=.95)
            lines=[(i,p+[0,space//2],c) for i,p,c in lines]
            h+=space
        for left in (True,False):
            lane=[(i,p,c) for i,p,c in lines if bool(p[:,0].mean()<w/2)==left]
            lane.sort(key=lambda row:row[1][:,1].mean())
            last=-24
            for j,(i,path,color) in enumerate(lane):
                anchor=path[np.argmin(path[:,0]) if left else np.argmax(path[:,0])]
                y=max(last+25,min(int(anchor[1]),h-25*(len(lane)-j)))
                x=8 if left else w-side+8
                start=(side-7 if left else w-side+7,y+9)
                draw(image,np.array([start,anchor]),np.array(color)*.55+.35,2)
                write(image,str(i),x,y,3,(.05,.05,.05))
                last=y
        return image
    for i,path,color in lines:
        x,y=map(int,path[len(path)//2])
        width=7+len(str(i))*11
        for dx,dy in ((7,5),(7,-23),(-width-6,5),(-width-6,-23),(15,25)):
            u,v=max(0,min(w-width,x+dx)),max(0,min(h-21,y+dy))
            if not any(u<r and u+width>l and v<b and v+21>t for l,t,r,b in occupied):
                break
        occupied.append((u,v,u+width,v+21))
        image[v:v+21,u:u+width]=.98
        image[v:v+21,u:u+3]=color
        write(image,str(i),u+5,v+3,3,(.05,.05,.05))
    return image
