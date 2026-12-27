"""Paired, registered reference and candidate views for retopology and delivery checks."""
from types import SimpleNamespace
import numpy as np
import bpy
from mathutils import Vector
from overlay import Stage
from marks import coded
from steps import seal
from line_art import labelled,widest

SIZE=896


def cameras(bounds,*,turns=False):
    lo,hi=np.asarray(bounds,dtype=float)
    center=Vector((lo+hi)*.5)
    unit=1.10*max(hi-lo)/SIZE
    if unit<=0:
        raise ValueError("An empty model cannot define a comparison frame")
    views=[]
    axes=[("front",(1,0,0),(0,-1,0)),("side",(0,1,0),(1,0,0)),("back",(-1,0,0),(0,1,0))]
    if turns:
        from overlay import Turned
        from turn_check import TEST
        for angle in TEST:
            view=Turned(angle,unit)
            axes.append((f"turn-{angle}",view.right,view.toward))
    for name,right,toward in axes:
        across=center.dot(Vector(right))
        scale=max(unit,1.10*float(np.dot(abs(np.asarray(right)),hi-lo))/SIZE)
        def place(x,y,offset=across,pixel=scale):
            return offset+(x-SIZE*.5)*pixel,center.z-(y-SIZE*.5)*pixel
        views.append(SimpleNamespace(name=name,right=Vector(right),toward=Vector(toward),unit=scale,place=place))
    return views


def render_views(objects,views,out):
    stage=Stage(objects)
    scene=stage.scene
    scene.cycles.samples=4
    scene.cycles.max_bounces=2
    scene.world=bpy.data.worlds.new("Comparison light")
    scene.world.color=(.8,.8,.8)
    return {v.name:stage.shoot(v,(0,0,SIZE,SIZE),1,out/"comparison-raw.png").copy() for v in views}


def over_gray(image):
    return image[...,:3]*image[...,3:]+.65*(1-image[...,3:])


def unsupported(a,b,relief=None):
    """A difference survives when a color or opaque surface has no nearby counterpart."""
    missing=(a[...,3]>.65)&(widest(b[...,3],2)<.35)
    gap=np.zeros(missing.shape,dtype=np.float32)
    for k in range(3):
        ch=b[...,k]
        gap=np.maximum(gap,np.maximum(a[...,k]-widest(ch,1),-widest(-ch,1)-a[...,k]))
    color=(gap>.12)&(a[...,3]>.85)&(-widest(-b[...,3],1)>.80)
    if relief is not None:
        # Apply the ordinary color support test at the measured parallax
        # only where a baked mark already passed its independent ink test.
        for radius in (2,3):
            y,x=np.nonzero(color&(relief==radius))
            if not len(y):
                continue
            low=np.ones((len(x),3))
            high=np.zeros_like(low)
            for dy in range(-radius,radius+1):
                for dx in range(-radius,radius+1):
                    seen=b[(y+dy).clip(0,len(b)-1),(x+dx).clip(0,b.shape[1]-1)]
                    use=seen[:,3]>.80
                    low[use]=np.minimum(low[use],seen[use,:3])
                    high[use]=np.maximum(high[use],seen[use,:3])
            gap=np.maximum(a[y,x,:3]-high,low-a[y,x,:3])
            color[y,x]=gap.max(axis=1)>.12
    return missing,color


def islands(mask):
    if not mask.any():
        return dict(pixels=0,largest=0,box=None)
    groups=labelled(widest(mask,1)>0)
    y,x=np.nonzero(mask)
    ids=groups[y,x]
    counts=np.bincount(ids)
    keep=ids==counts.argmax()
    xx,yy=x[keep],y[keep]
    return dict(pixels=len(x),largest=int(counts.max()),box=[int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1)])


def paired(reference,current,out,seals,*,require_color,parallax=None,prefix=""):
    report={}
    for side,a in reference.items():
        b=current[side]
        zone=(parallax or {}).get(side)
        ma,ca=unsupported(a,b,zone)
        mb,cb=unsupported(b,a,zone)
        shape=ma|mb
        color=ca|cb
        silhouette,paint=islands(shape),islands(color)
        # Allow a small geometric sampling band at a coarse cage. Preserve small
        # interior marks at delivery, including white eyes on a skin-colored face.
        passed=silhouette["largest"]<8 and (not require_color or paint["largest"]<6)
        report[side]=dict(silhouette=silhouette,color=paint,color_required=require_color,passed=passed)
        left,right=over_gray(a),over_gray(b)
        changes=.15+.35*right
        changes[widest(color,1)>0]=[1.,.46,.02]
        changes[widest(shape,1)>0]=[1.,.02,.44]
        image=np.concatenate((left,right,changes),axis=1)
        path=out/f"{prefix}reference-candidate-{side}.png"
        seals[path.name]=seal(f"{out} {path.name}",coded(image,path))
    return dict(views=report,passed=all(row["passed"] for row in report.values()))
