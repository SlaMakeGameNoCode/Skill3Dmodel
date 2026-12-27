"""Color patches extracted independently of anyone's item list or chosen strokes."""
import numpy as np
from line_art import labelled,draw,widest


def perimeter(mask):
    z=np.pad(mask,1)
    return mask&~(z[:-2,1:-1]&z[2:,1:-1]&z[1:-1,:-2]&z[1:-1,2:])


def islands(picture,mask):
    """Find connected stable color interiors. Ignore subpixel antialiasing, not small flat marks."""
    rgb=picture[...,:3].astype(np.float32,copy=False)
    core=mask.copy()
    # Weak ink can be only a few 8-bit levels darker than a flat hair mass.
    # Use the finer threshold only on art with large, genuinely flat interiors.
    changes=np.max(np.abs(np.diff(rgb,axis=1)),axis=2)
    samples=changes[mask[:,1:]&mask[:,:-1]]
    flat=bool(len(samples) and np.mean(samples<=2.1/255)>.70)
    for axis in (0,1):
        jumps=np.max(np.abs(np.diff(rgb,axis=axis)),axis=2)>(.017 if flat else .08)
        if axis:
            core[:,1:]&=~jumps
            core[:,:-1]&=~jumps
        else:
            core[1:]&=~jumps
            core[:-1]&=~jumps
    occupied=np.zeros_like(core)
    for record,edge in pieces(rgb,core,False,occupied,flat):
        yield record,edge
    # A one-pixel mouth, lash or hem can have no flat interior. Test opposite
    # banks of a narrow stroke instead of deleting it with the antialiasing.
    ridge=np.zeros_like(mask)
    for dy,dx in ((0,3),(3,0),(2,2),(2,-2)):
        a=np.roll(rgb,(dy,dx),(0,1))
        b=np.roll(rgb,(-dy,-dx),(0,1))
        delta=np.max(np.abs(rgb-.5*(a+b)),axis=2)
        similar=np.max(np.abs(a-b),axis=2)<np.minimum(.13,.60*delta)
        valid=np.roll(mask,(dy,dx),(0,1))&np.roll(mask,(-dy,-dx),(0,1))
        ridge|=valid&similar&(delta>(.048 if flat else .09))
    ridge[[0,-1]]=False
    ridge[:,[0,-1]]=False
    yield from pieces(rgb,mask&ridge,True,occupied,flat)


def pieces(rgb,core,thin,occupied,flat):
    assigned=labelled(core)
    y,x=np.nonzero(core)
    if not len(x):
        return
    ids=assigned[y,x]
    order=np.argsort(ids,kind="stable")
    ends=np.r_[0,np.nonzero(np.diff(ids[order]))[0]+1,len(ids)]
    h,w=core.shape
    for start,end in zip(ends,ends[1:]):
        if end-start<5:
            continue
        here=order[start:end]
        xx,yy=x[here],y[here]
        l,t,r,b=int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1)
        if thin:
            if max(r-l,b-t)<5 or occupied[yy,xx].mean()>.35:
                continue
        elif min(r-l,b-t)<2 or (end-start)<.018*(r-l)*(b-t):
            continue
        piece=assigned[t:b,l:r]==ids[here[0]]
        by,bx=np.nonzero(perimeter(piece))
        by+=t
        bx+=l
        # Use a real sample nearest the area centroid, including crescent-shaped patches.
        closest=np.argmin((xx-xx.mean())**2+(yy-yy.mean())**2)
        color=np.median(rgb[yy,xx],axis=0)
        # Very weak jitter on an otherwise uniform fill does not create another feature.
        contrast=np.zeros(len(bx),float)
        for dy,dx in ((0,3),(0,-3),(3,0),(-3,0)):
            sy,sx=(by+dy).clip(0,h-1),(bx+dx).clip(0,w-1)
            contrast=np.maximum(contrast,np.max(np.abs(rgb[sy,sx]-color),axis=1))
        if (contrast>(.04 if flat else .105)).mean()<.18:
            continue
        occupied[yy,xx]=True
        yield dict(kind="stroke" if thin else "fill",area=int(end-start),bounds=[l,t,r,b],center=[int(xx[closest]),int(yy[closest])],
                   rgb=np.rint(color*255).astype(int).tolist()),(by,bx)


def junctions(patches):
    """A tie between three similar fills is easily swallowed by any one of their long borders."""
    from itertools import combinations
    fills=[(r,m) for _,r,m in patches if r["kind"]=="fill" and r["area"]>=20]
    seen=set()
    for _,stroke,(y,x) in patches:
        a,b,c,d=stroke["bounds"]
        if stroke["kind"]!="stroke" or max(c-a,d-b)>48:
            continue
        nearby=[]
        for r,(v,u) in fills:
            left,top,right,bottom=r["bounds"]
            if left>c+6 or top>d+6 or right<a-6 or bottom<b-6:
                continue
            close=(u>=a-6)&(u<c+6)&(v>=b-6)&(v<d+6)
            if not close.any():
                continue
            squared=((x[:,None]-u[close])**2+(y[:,None]-v[close])**2).min(axis=1)
            if squared.min()<=36:
                nearby.append((r,squared))
        for trio in combinations(nearby,3):
            colors=np.asarray([r["rgb"] for r,_ in trio])
            if np.ptp(colors,axis=0).max()>15:
                continue
            radius=np.max([q for _,q in trio],axis=0)
            if np.sum(radius<=36)<3:
                continue
            k=int(np.argmin(radius))
            cx,cy=int(x[k]),int(y[k])
            if any((cx-u)**2+(cy-v)**2<=16 for u,v in seen):
                continue
            seen.add((cx,cy))
            # Local support must come from the junction itself. A long branch
            # cannot claim the attachment just by touching it with one end.
            core=(abs(x-cx)<=2)&(abs(y-cy)<=2)
            bg=np.rint(np.median(colors,axis=0)).astype(int).tolist()
            yield dict(kind="junction",area=int(core.sum()),bounds=[cx-2,cy-2,cx+3,cy+3],center=[cx,cy],
                       rgb=stroke["rgb"],surround=bg,vertical=d-b>c-a),(y[core],x[core])


def index(picture,mask):
    patches=[(str(i),info,pixels) for i,(info,pixels) in enumerate(islands(picture,mask),1)]
    extra=list(junctions(patches))
    return patches+[(str(i),info,pixels) for i,(info,pixels) in enumerate(extra,len(patches)+1)]


def support(lines,shape,margin):
    """Keep a local map for each owner. Neighbors and the global outline cannot pay for a missing feature."""
    xy=np.concatenate(lines)
    lo=np.maximum(0,np.floor(xy.min(axis=0)).astype(int)-margin-2)
    hi=np.minimum(shape[::-1],np.ceil(xy.max(axis=0)).astype(int)+margin+2)
    w,h=hi-lo
    result=np.zeros((max(1,h),max(1,w)),bool)
    for line in lines:
        draw(result,line-lo,True)
    return local_support(result,lo,margin)


def local_support(mask,offset,margin):
    y,x=np.nonzero(mask)
    if not len(x):
        return None
    lo=np.array([x.min(),y.min()])+offset
    hi=np.array([x.max()+1,y.max()+1])+offset
    return lo,hi,offset,widest(mask,margin)>0


def candidates(patches,owners,margin):
    """Rank owners by contact with the perimeter and by the reach of their own strokes."""
    results=[]
    for key,area,(y,x) in patches:
        a,b,c,d=area["bounds"]
        center=np.asarray(area["center"])
        ratio=[]
        for name,box in owners.items():
            if box is None:
                continue
            low,high,origin,near=box
            if np.any(center<low-margin) or np.any(center>=high+margin):
                continue
            if area["kind"]=="junction" and max(high-low)>max(12,5*margin):
                continue
            xx=x-origin[0]
            yy=y-origin[1]
            valid=(xx>=0)&(yy>=0)&(xx<near.shape[1])&(yy<near.shape[0])
            contact=near[yy[valid],xx[valid]].sum()/len(x)
            if contact<=.04:
                continue
            fit=np.clip(np.array([c-a,d-b])/np.maximum(high-low,1),0.,1.)
            rank=contact*(.65+.35*float(fit.mean()))
            # A wide strip between occluders may expose only its two short ends.
            # Require support along both ends, not just touches at the corners.
            if max(c-a,d-b)>=3*min(c-a,d-b) and min(c-a,d-b)>=2*margin+2:
                sample=np.zeros_like(valid)
                sample[valid]=near[yy[valid],xx[valid]]
                def backed(side):
                    return bool(side.any() and sample[side].mean()>=.70)
                if c-a>d-b:
                    mid=(y>=b+margin)&(y<d-margin)
                    opposed=backed(mid&(x==a)) and backed(mid&(x==c-1))
                else:
                    mid=(x>=a+margin)&(x<c-margin)
                    opposed=backed(mid&(y==b)) and backed(mid&(y==d-1))
                if opposed:
                    rank=max(rank,.51)
            ratio.append((round(float(rank),4),name))
        results.append((key,area,sorted(ratio,reverse=True)))
    return results

def catalogue(view):
    """Export full-sheet coordinates so a reviewer can locate every patch before tracing."""
    out={}
    for key,record,_ in index(view.picture,view.mask&~view.ignored):
        out[key]=absolute(record,view.box[:2])
    return out


def absolute(record,origin):
    return dict(record,bounds=(np.asarray(record["bounds"])+np.tile(origin,2)).astype(int).tolist(),
                center=(np.asarray(record["center"])+origin).astype(int).tolist())


def threshold(area):
    a,b,c,d=area["bounds"]
    span=max(c-a,d-b)
    width=min(c-a,d-b)
    if area["kind"]=="junction":
        return .50
    if area["kind"]=="stroke":
        return .70 if span>=10 and width<=3 and area["area"]>=10 else .43
    if area["area"]>2000:
        return .15
    if span<=8 and width>=2 and area["area"]<=14:
        return .67
    return .46 if span<22 else .36


def resolve(view,curves,plan,tolerance):
    """An item needs its own nearby strokes. A global outline or a note about light supplies none."""
    from metrology import pin_on_traces
    owners={}
    for row in curves.values():
        if row["group"]!="silhouette" and plan["items"][row["item"]]["mode"]!="omit":
            owners.setdefault(row["item"],[]).append(row)
    margin=min(3,max(2,int(tolerance)))
    base=np.asarray(view.box[:2])
    lines={n:support([np.asarray(p["pixels"])-base for p in paths],view.mask.shape,margin)
           for n,paths in owners.items()}
    patches=index(view.picture,view.mask&~view.ignored)
    assigned=plan.get("region_owners",{}).get(view.name,{})
    if not isinstance(assigned,dict) or set(assigned)-{k for k,_,_ in patches}:
        raise ValueError(f"{view.name}: use current patch ids from regions.json in region_owners")
    checks={}
    for key,info,ranked in candidates(patches,lines,margin):
        rec=absolute(info,base)
        explicit=key in assigned
        eligible=[(score,name) for score,name in ranked if score>=.12 and
                  pin_on_traces(rec["center"],owners[name],margin)]
        minimum=threshold(info)
        automatic=next((name for score,name in eligible if score>=minimum),None)
        # At a shared edge the side of a small iris may touch the white of
        # the eye. Prefer a similarly supported interior over a peripheral hit.
        if automatic and info["kind"]=="fill" and not pin_on_traces(rec["center"],owners[automatic],0):
            best=eligible[0][0]
            automatic=next((name for score,name in eligible if score>=max(minimum-.01,.85*best)
                            and pin_on_traces(rec["center"],owners[name],0)),automatic)
        allowed=[name for _,name in eligible]
        choice=assigned.get(key,automatic)
        checks[key]=dict(rec,item=choice if choice in allowed else None,manual=explicit,
                         automatic=automatic,eligible=allowed,candidates=[[n,r] for r,n in ranked[:4]])
    return checks
