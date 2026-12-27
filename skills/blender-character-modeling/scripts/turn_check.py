"""Look for unaccounted color on the interiors exposed between the sheet cameras."""
from pathlib import Path
from tempfile import TemporaryDirectory
import bpy
import numpy as np
from line_art import labelled,widest
from overlay import Stage,Turned
from profiles import raster

BASE=(0,90,180)
TEST=(45,135,225,270,315)


def frame(stage,angle,unit,bounds,path):
    """Orthographic color and frontmost object at the very same pixel centers."""
    view=Turned(angle,unit)
    lo,hi=bounds
    center=(lo+hi)*.5
    extent=(hi-lo)*.5
    side=np.array(view.right)
    offset=np.dot(center,side)
    radius=np.dot(extent,abs(side))
    box=[round(v/unit) for v in (offset-radius,-hi[2],offset+radius,-lo[2])]
    image=stage.shoot(view,box,1,path)
    h,w=image.shape[:2]
    owner=owner_index(stage,view,(h,w),box[0],box[1])
    # Exclude silhouettes, outline shells, contact edges and antialiased transparency.
    inside=(image[...,3]>.92)&(owner>0)
    for axis in (0,1):
        for offset in (-2,-1,1,2):
            inside&=owner==np.roll(owner,offset,axis)
    inside[:2]=inside[-2:]=False
    inside[:,:2]=inside[:,-2:]=False
    return image,np.where(inside,owner,0),owner


def owner_index(stage,view,shape,x,y):
    """Resolve the actual visible mesh per pixel, with nearer pieces occluding far ones."""
    h,w=shape
    unit=view.unit
    axes=np.stack((np.asarray(view.right),[0,0,-1],np.asarray(view.toward)))
    best=np.full((h,w),-np.inf,np.float32)
    owner=np.zeros((h,w),np.int32)
    for i,obj in enumerate(stage.copies.values(),1):
        me=obj.data
        co=np.empty(3*len(me.vertices),np.float32)
        me.vertices.foreach_get("co",co)
        co=co.reshape(-1,3)
        tri=np.empty(3*len(me.loop_triangles),np.int32)
        me.loop_triangles.foreach_get("vertices",tri)
        if not len(co) or not len(tri):
            continue
        pixels=co@axes.T/unit-[x,y,0.]
        a,b=np.maximum(np.floor(pixels[:,:2].min(0)).astype(int),0)
        c,d=np.minimum(np.ceil(pixels[:,:2].max(0)).astype(int),[w,h])
        if c<=a or d<=b:
            continue
        z=raster(pixels-[a,b,0.],tri.reshape(-1,3),(d-b,c-a))
        here=best[b:d,a:c]
        owner[b:d,a:c][z>here]=i
        np.maximum(here,z,out=here)
    return owner


def palette(samples):
    """Stable interior colors, allowing small legitimate accent regions."""
    colors=np.concatenate(samples)
    if len(colors)<48:
        return None
    bins=np.rint(np.clip(colors,0,1)*15).astype(np.int32)
    counts=np.bincount(bins@[256,16,1],minlength=4096)
    ids=np.flatnonzero(counts>=max(3,.0025*len(colors)))
    if not len(ids):
        return None
    return np.stack(np.unravel_index(ids,(16,16,16)),axis=1)/15.


def suspicious(rgb,known):
    # Use a palette lookup so a painted garment costs no more per pixel than skin.
    key=np.rint(np.clip(rgb,0,1)*31).astype(np.int32)@[1024,32,1]
    unique,inv=np.unique(key,return_inverse=True)
    colors=np.stack(np.unravel_index(unique,(32,32,32)),axis=1)/31.
    distance=np.concatenate([np.max(abs(chunk[:,None]-known),axis=2).min(1)
                             for chunk in np.array_split(colors,1+len(colors)//512)])
    return distance[inv]>.21


def scan(stage,folder):
    names=dict(enumerate(stage.copies,1))
    bounds=np.asarray(stage.corners)
    lo,hi=bounds.min(0),bounds.max(0)
    size=float(max(hi-lo))
    if size<=0:
        raise ValueError("The model cannot define a rotation frame")
    unit=size/720
    bounds=(lo-4*unit,hi+4*unit)
    samples={i:[] for i in names}
    issues=[]
    counts={}
    accents={i:[] for i in names}
    with TemporaryDirectory(dir=folder) as tmp:
        path=Path(tmp)/"angle.png"
        for angle in BASE:
            image,owner,full=frame(stage,angle,unit,bounds,path)
            y,x=np.nonzero(owner)
            ids=owner[y,x]
            for i in np.unique(ids):
                samples[i].append(image[y[ids==i],x[ids==i],:3])
            y,x=np.nonzero((full>0)&(image[...,3]>.95))
            ids=full[y,x]
            for i in np.unique(ids):
                pick=ids==i
                accents[i].append(np.column_stack((y[pick],image[y[pick],x[pick],:3])))
        palettes={i:palette(rows) for i,rows in samples.items() if rows}
        for angle in TEST:
            image,owner,_=frame(stage,angle,unit,bounds,path)
            y,x=np.nonzero(owner)
            ids=owner[y,x]
            counts[str(angle)]=len(y)
            for i in np.unique(ids):
                known=palettes.get(i)
                if known is None:
                    continue
                v,u=y[ids==i],x[ids==i]
                bad=suspicious(image[v,u,:3],known)
                if bad.sum()<12:
                    continue
                a,b=u[bad],v[bad]
                area=np.zeros((np.ptp(b)+1,np.ptp(a)+1),bool)
                yy,xx=b-b.min(),a-a.min()
                area[yy,xx]=True
                groups=labelled(widest(area,1)>0)[yy,xx]
                for k in np.unique(groups):
                    hit=groups==k
                    n=int(hit.sum())
                    if n<max(12,.002*len(u)):
                        continue
                    left,top=int(a[hit].min()),int(b[hit].min())
                    right,bottom=int(a[hit].max()+1),int(b[hit].max()+1)
                    if min(right-left,bottom-top)<2 and n<24:
                        continue
                    # A drawn cuff can cross an object seam and therefore be
                    # absent from eroded interiors. Require actual pixels of
                    # that color on this object at the same world height.
                    color=np.median(image[b[hit],a[hit],:3],axis=0)
                    if bottom-top<=8 and right-left>=2*(bottom-top):
                        evidence=0
                        for row in accents[i]:
                            band=row[(row[:,0]>=top-2)&(row[:,0]<=bottom+2),1:]
                            evidence+=int((np.max(abs(band-color),axis=1)<.10).sum())
                        if evidence>=max(3,.25*n):
                            continue
                    issues.append(dict(object=names[i],angle=angle,pixels=n,
                                       fraction=round(n/len(u),4),box=[left,top,right,bottom],
                                       rgb=np.rint(color*255).astype(int).tolist()))
    return dict(reference_angles=list(BASE),angles=list(TEST),interior_pixels=counts,
                sampled=[names[i] for i,p in palettes.items() if p is not None],
                insufficient=[n for i,n in names.items() if palettes.get(i) is None],
                issues=issues,passed=not issues)


def check_turns(objects,folder):
    stage=Stage(objects)
    scene=stage.scene
    scene.cycles.samples=4
    scene.cycles.max_bounces=2
    scene.world=bpy.data.worlds.new("Turn comparison light")
    scene.world.color=(.8,.8,.8)
    report=scan(stage,folder)
    messages=[f"{row['object']} at {row['angle']} degrees ({row['pixels']} pixels)" for row in report["issues"]]
    return report,["Inspect unexpected interior color on rotation. "+", ".join(messages[:12])] if messages else []
