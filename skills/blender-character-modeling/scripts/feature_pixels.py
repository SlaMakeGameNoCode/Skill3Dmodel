"""Compare the visible color of a small feature, including paint extending past its mesh."""
import math
import numpy as np
from line_art import draw, labelled, widest


def patch(rgb,coords,feature,floor):
    """Select a connected foreground seeded by the trace. Never crop at its endpoints."""
    extent=np.ptp(coords,axis=0)
    broad=float(extent.max())
    pad=max(5,int(math.ceil(2*floor)),int(math.ceil(.4*broad)))
    lo=np.maximum(0,np.floor(coords.min(0)).astype(int)-pad)
    hi=np.minimum(rgb.shape[1::-1],np.ceil(coords.max(0)).astype(int)+pad)
    x,y=lo
    a,b=hi
    if a<=x or b<=y:
        return None
    crop=rgb[y:b,x:a,:3].astype(float)
    local=coords-lo
    line=np.zeros(crop.shape[:2],bool)
    draw(line,local,True)
    near=widest(line,1)>0
    if not near.any():
        return None
    spots=feature in {"pupil","iris","glint"}
    if spots:
        # Measure a spot relative to its immediate surround. This also handles
        # a light highlight on a dark iris and a dark pupil on a colored iris.
        yy,xx=np.indices(line.shape)
        mid=.5*(local.min(0)+local.max(0))
        r=np.hypot((xx+.5-mid[0])/max(1,.5*extent[0]),(yy+.5-mid[1])/max(1,.5*extent[1]))
        core=(r<.52) if feature!="iris" else ((r>.55)&(r<.85))
        ring=(r>1.15)&(r<1.55)
        if not core.any() or not ring.any():
            return None
        fg=np.median(crop[core],axis=0)
        bg=np.median(crop[ring],axis=0)
        seed=core
    else:
        # The banks just above/below a stroke establish the surrounding skin,
        # not the hue of the whole head or the world background.
        annulus=(widest(line,4)>0)&~(widest(line,2)>0)
        if not annulus.any():
            return None
        bg=np.median(crop[annulus],axis=0)
        colors=crop[near]
        distance=np.linalg.norm(colors-bg,axis=1)
        fg=np.median(colors[distance>=np.percentile(distance,82)],axis=0)
        seed=near
    vec=fg-bg
    amplitude=float(np.linalg.norm(vec))
    if amplitude<.07:
        return None
    # Partial coverage at an antialiased end contributes to the length.
    weight=((crop-bg)@vec)/amplitude**2
    noise=np.linalg.norm(crop-bg-weight[...,None]*vec,axis=2)
    valid=(weight>=(.48 if spots else .32))&(noise<max(.12,.31*amplitude))
    if not (valid&seed).any():
        return None
    groups=labelled(widest(valid,1)>0)
    ids,count=np.unique(groups[valid&seed],return_counts=True)
    region=valid&(groups==ids[np.argmax(count)])
    yy,xx=np.nonzero(region)
    mask=np.zeros(rgb.shape[:2],bool)
    mask[y:b,x:a]=region
    return mask,np.array([int(xx.min()+x),int(yy.min()+y),int(xx.max()+x+1),int(yy.max()+y+1)])


def visible_feature(source,model,coords,feature,floor,*,paint=False):
    """Measure the actual supported stroke, rather than its carrier or a nearby edge."""
    span=np.ptp(coords,axis=0)
    axis=int(np.argmax(span))
    if span[axis]<max(4,2*floor):
        return None,{}
    if not paint and feature not in {"mouth","lip"}:
        return None,{}
    if feature not in {"mouth","lip","lash","brow","iris","pupil","glint"}:
        return None,{}
    ref=patch(source,coords,feature,floor)
    got=patch(model,coords,feature,floor)
    first,last=axis,axis+2
    if ref is None:
        return None,{}
    expected=ref[1]
    size=int(expected[last]-expected[first])
    if abs(size-span[axis])>max(floor,.15*span[axis]):
        # A neighboring ink line merges with this mark in the source. The
        # path contrast and position are still mandatory on this view.
        return None,{}
    if got is None:
        return None,dict(passed=False,reason="no resolved foreground on the traced feature")
    actual=got[1]
    measured=int(actual[last]-actual[first])
    position=int(np.abs(actual[[first,last]]-expected[[first,last]]).max())
    limit=max(1.5,.075*size)
    ok=bool(abs(measured-size)<=limit and position<=max(floor,.05*size))
    return got[0],dict(axis="xy"[axis],expected_px=size,actual_px=measured,limit_px=round(limit,3),
                       endpoint_error_px=position,passed=ok)


def thin_stroke(rgb,coords):
    """A thin painted line can have two identical banks and no color step."""
    from line_art import even
    points=even(coords,.65)
    if len(points)<3:
        return False
    tangent=np.gradient(points,axis=0)
    normal=np.column_stack((-tangent[:,1],tangent[:,0]))
    normal/=np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1.e-6)
    def at(offset):
        x,y=np.floor(points+offset*normal).astype(int).T
        return rgb[y.clip(0,len(rgb)-1),x.clip(0,rgb.shape[1]-1),:3]
    a,b=at(-2.5),at(2.5)
    axes=[]
    for offset in (-1.,0.,1.):
        ink=at(offset)
        delta=ink-.5*(a+b)
        norm=np.linalg.norm(delta,axis=1)
        aligned=((ink-a)*(ink-b)).sum(axis=1)>0
        axes.append(np.where(((norm>.10)&aligned)[:,None],delta/np.maximum(norm[:,None],1.e-6),0.))
    return bool(max(np.linalg.norm(axis.mean(0)) for axis in axes)>=.48)


def pupil_size(span,projected,floor):
    """Subpixel diameter from evaluated vertices for a fully traced, resolved pupil."""
    if min(span)<max(4.,2*floor) or min(span)<.66*max(span):
        return {}
    # A smoothed pixel contour rounds off the extreme tips of a 5–8 px circle.
    # Fit the mean diameter with a bounded sampling allowance. The two axes
    # independently guard against flattening the spot while keeping the mean.
    aim=float(np.mean(span))
    have=float(np.mean(projected))
    sampling=min(.20,1./aim)
    limit=max(.38,.066*aim)
    ok=abs(have-aim-sampling)<=limit and np.all(np.abs(projected-span-sampling)<=np.maximum(.53,.085*span))
    return dict(expected_px=round(aim,3),actual_px=round(have,3),sampling_px=round(sampling,3),
                limit_px=round(limit,3),passed=bool(ok))
