"""Measure incompatibilities of orthographic silhouettes, with local, signed corrections only."""
from itertools import combinations
import math
from contract import FLOORS


def relevant(pairs,plan):
    active={}
    for pair in pairs:
        views=pair["views"]
        if any(row["over"][plan["clarity"][row["view"]]]>.025 for row in pair["directions"]):
            active.setdefault(pair["axis"],[]).append(views)
    return active


def choices(pairs,plan,approved):
    """The side marked check_only is never itself approval to ignore errors."""
    result={}
    for axis,names in relevant(pairs,plan).items():
        item=plan.get("primary_views",{}).get(axis,{})
        available=sorted({n for group in names for n in group})
        view=item.get("view") if isinstance(item,dict) else None
        if view not in available or not approved("primary",view,item.get("quote")):
            from decisions import example
            sample=" / ".join(example("primary",name) for name in available)
            raise ValueError(f"Step 2: source outlines disagree on {axis} in {available}. Inspect view-disagreements.json, correct registration or ask which view is primary and record that separate reply in primary_views. Examples: {sample}")
        result[axis]=view
    return result


def boundary(view):
    import numpy as np
    from regions import perimeter
    y,x=np.nonzero(perimeter(view.mask)&~view.ignored)
    if not len(x):
        raise ValueError(f"{view.name}: no visible boundary for the source comparison")
    return np.column_stack((x+.5,y+.5))


def transfer(points,source,target):
    """Image pixels in one crop to the opposite camera, preserving scale, origin and handedness."""
    import numpy as np
    x,y=points.T+np.asarray(source.box[:2])[:,None]
    u,z=source.exact(x,y)
    return np.column_stack(target.to_pixel(u,z))-target.box[:2]


def closest(query,reference):
    from mathutils.kdtree import KDTree
    import numpy as np
    tree=KDTree(len(reference))
    for i,(x,y) in enumerate(reference):
        tree.insert((x,y,0.),i)
    tree.balance()
    idx=np.fromiter((tree.find((x,y,0.))[1] for x,y in query),dtype=int,count=len(query))
    return reference[idx]


def difference(target,other):
    import numpy as np
    own=boundary(target)
    across=transfer(boundary(other),other,target)
    paired=closest(own,across)
    distances=np.linalg.norm(paired-own,axis=1)
    row=dict(view=target.name,samples=len(own),p95_px=round(float(np.percentile(distances,95)),3),
             peak_px=round(float(distances.max()),3),
             over={k:round(float(np.mean(distances>v+math.sqrt(.5))),6) for k,v in FLOORS.items()})
    return row,own,paired,distances


def compare(views,output=None):
    import numpy as np
    report=[]
    flat=[v for v in views if not v.entry.get("perspective")]
    for a,b in combinations(flat,2):
        if a.axis!=b.axis:
            continue
        first,own,_,_=difference(a,b)
        second,*_=difference(b,a)
        row=dict(axis=a.axis,views=[a.name,b.name],directions=[first,second])
        if output is not None:
            from sheet_view import save_picture
            image=np.full((*a.mask.shape,3),.98,dtype=np.float32)
            for points,color in ((own,(.85,.06,.04)),(transfer(boundary(b),b,a),(.08,.32,.95))):
                x,y=np.floor(points).astype(int).T
                keep=(x>=0)&(x<image.shape[1])&(y>=0)&(y<image.shape[0])
                image[y[keep],x[keep]]=color
            row["overlay"]=f"registered-{len(report)+1}.png"
            save_picture(image,output/row["overlay"])
        report.append(row)
    return report


class Correction:
    """Keep original coordinates. Move only discrepant exterior samples to their calibrated counterparts."""

    def __init__(self,target,primary,floor):
        import numpy as np
        from mathutils.kdtree import KDTree
        self.primary=primary.name
        self.floor=floor
        _,own,paired,distance=difference(target,primary)
        self.edge=KDTree(len(own))
        self.delta=paired-own
        self.delta[distance<=floor+math.sqrt(.5)]=0
        for i,(x,y) in enumerate(own):
            self.edge.insert((x,y,0.),i)
        self.edge.balance()
        self.origin=np.asarray(target.box[:2])
        # The only allowed visual difference is where the two original masks disagree,
        # and only when the actual rendered occupancy agrees with the approved view.
        h,w=target.mask.shape
        x=np.arange(w)+.5
        y=np.arange(h)+.5
        xx=np.floor(transfer(np.column_stack((x,x*0)),target,primary)[:,0]).astype(int)
        yy=np.floor(transfer(np.column_stack((y*0,y)),target,primary)[:,1]).astype(int)
        H,W=primary.mask.shape
        valid=((yy>=0)&(yy<H))[:,None]&((xx>=0)&(xx<W))[None,:]
        src=np.ix_(yy.clip(0,H-1),xx.clip(0,W-1))
        self.expected=valid&primary.mask[src]
        self.difference=(self.expected!=target.mask)&~target.ignored&~(valid&primary.ignored[src])
        self.expected=np.where(self.difference,self.expected,target.mask)

    def apply(self,points):
        import numpy as np
        changed=np.asarray(points,dtype=float).copy()
        for n,(x,y) in enumerate(points):
            _,i,d=self.edge.find((x,y,0.))
            if d<=self.floor+math.sqrt(.5):
                changed[n]+=self.delta[i]
        return changed

    def measure(self,row):
        import numpy as np
        from metrology import value
        pts=np.asarray([row["a"],row["b"]])
        adjusted=self.apply(pts-self.origin)+self.origin
        if np.allclose(pts,adjusted,atol=1.e-6,rtol=0):
            return row
        a,b=adjusted.tolist()
        return dict(row,a=a,b=b,target=value(row["op"],a,b,row["ground"]),
                    primary=self.primary,original_target=row["target"])


def activate(views,pairs,plan,approved):
    selected=choices(pairs,plan,approved)
    affected=relevant(pairs,plan)
    for target in views:
        name=selected.get(target.axis)
        if not name or target.name==name or target.entry.get("perspective"):
            continue
        if not any(target.name in group for group in affected[target.axis]):
            continue
        primary=next(v for v in views if v.name==name)
        target.correction=Correction(target,primary,FLOORS[plan["clarity"][target.name]])
