"""Independent cross sections of a labeled projected region in source pixels."""
import math
import numpy as np


def paired_sections(paths,mask,floor,*,axis=None,exterior=None):
    """Intersect the traced flanks with parallel cuts and follow just the connected run on the model.
    A pair must face opposite directions. Open tips do not invent an edge across missing evidence.
    """
    segments=[np.stack((p[:-1],p[1:]),axis=1) for p in paths if len(p)>1]
    if not segments:
        return []
    seg=np.concatenate(segments)
    d=seg[:,1]-seg[:,0]
    lengths=np.linalg.norm(d,axis=1)
    center=np.average(seg.mean(axis=1),axis=0,weights=np.maximum(lengths,1.e-6))
    if axis is None:
        xy=seg.mean(axis=1)-center
        axis=np.linalg.eigh((xy*lengths[:,None]).T@xy)[1][:,-1]
    normal=np.array([-axis[1],axis[0]])
    pt=(seg-center)@axis
    across=(seg-center)@normal
    lo,hi=pt.min(),pt.max()
    if hi-lo<max(6,3*floor):
        return []
    row=np.arange(lo+1,hi-1,1.)
    hit=(pt[:,0][None,:]>row[:,None])!=(pt[:,1][None,:]>row[:,None])
    rates=(pt[:,1]-pt[:,0])
    transverse=np.abs(rates)>=np.maximum(.35*lengths,1.e-6)
    by_row=[]
    for j in np.flatnonzero(hit.sum(1)>=2):
        ids=np.flatnonzero(hit[j])
        cross=across[ids,0]+(row[j]-pt[ids,0])*(across[ids,1]-across[ids,0])/rates[ids]
        order=np.argsort(cross)
        if len(ids)%2:
            continue
        for a,b in order.reshape(-1,2):
            if not transverse[ids[a]] or not transverse[ids[b]]:
                continue
            span=cross[b]-cross[a]
            if span<max(4.,2*floor) or span>(hi-lo)*1.6:
                continue
            mid=center+axis*row[j]+normal*((cross[a]+cross[b])/2)
            by_row.append((row[j],span,*mid))
    if not by_row:
        return []
    # The caps and contact seams are checked by the path test. At a rounded tip a
    # one-pixel shift along the axis can turn a cross section into an empty row.
    ends=np.asarray([r[0] for r in by_row])
    inset=min(3*floor,.16*np.ptp(ends))
    by_row=[r for r in by_row if ends.min()+inset<=r[0]<=ends.max()-inset]
    # Subpixel sampling along each normal measures both width and translation. The
    # raster is discrete, so a single sample at a jagged edge is never a verdict.
    h,w=mask.shape
    checks=[]
    for start in range(0,len(by_row),128):
        batch=np.asarray(by_row[start:start+128])
        off,width=batch.T[:2]
        mid=batch[:,2:]
        samples=np.arange(0,math.ceil(width.max()+floor+3),.5)
        reach=[]
        for sign in (-1,1):
            pixels=np.floor(mid[:,None,:]+sign*normal*samples[:,None]).astype(int)
            x,y=pixels.transpose(2,0,1)
            inside=(x>=0)&(x<w)&(y>=0)&(y<h)
            inside[inside]=mask[y[inside],x[inside]]
            reach.append(np.where(inside.all(axis=1),samples[-1],.5*np.argmin(inside,axis=1)-.25))
        left,right=np.maximum(reach,0.)
        actual=left+right
        delta=np.abs(actual-width)
        residual=np.maximum(abs(left-width/2),abs(right-width/2))
        limit=np.maximum(floor,.025*width)
        supported=np.ones(len(width),bool)
        if exterior is not None:
            for side in (-1,1):
                x,y=np.floor(mid+side*normal*width[:,None]/2).astype(int).T
                supported&=exterior[y.clip(0,h-1),x.clip(0,w-1)]
        for i in np.flatnonzero(supported):
            checks.append((float(off[i]),float(width[i]),float(actual[i]),float(delta[i]),
                           float(residual[i]),float(limit[i]),mid[i].tolist()))
    return checks


def width_bias(expected,actual):
    """Signed width across a sustained run, independent of the local bulge test."""
    if len(expected)<9:
        return {}
    width=float(np.median(expected))
    shift=float(np.median(actual-expected))
    budget=max(1.25,.06*width)
    return dict(samples=len(expected),expected=round(width,3),delta=round(shift,3),
                limit=round(budget,3),passed=abs(shift)<=budget)


def summarize(checks,control=None):
    if not checks:
        return dict(samples=0,passed=True)
    # Ink on both sides can widen the source by up to two independent edge floors.
    # A common displacement across many cuts is bounded by the floor on each edge.
    # It cannot hide a local change in width, even on a very long limb.
    rows=np.asarray([r[:6] for r in checks])
    u,expected,actual,diff,offset,limit=rows.T
    if control is None:
        control=width_bias(expected,actual)
    bias=float(np.median(actual-expected)) if len(rows)>=9 else 0.
    bias=np.clip(bias,-1.5*limit,1.5*limit)
    local=np.abs(actual-expected-bias)
    excess=np.maximum.reduce([offset-limit, diff-2*limit, local-limit])
    peak=int(np.argmax(excess))
    max_excess=float(excess[peak])
    consecutive=0
    longest=0
    for i,score in enumerate(excess):
        consecutive=(consecutive+1 if i and 0<u[i]-u[i-1]<=1.01 else 1) if score>.75 else 0
        longest=max(longest,consecutive)
    med=np.array([0.])
    if len(rows)>=3:
        centers=(u[2:]-u[:-2]<=2.01)&(u[2:]-u[:-2]>1)
        med=np.where(centers,np.median(np.stack([excess[:-2],excess[1:-1],excess[2:]]),axis=0),-1.)
    # A smooth local bulge may be smaller than the ink allowance on each edge.
    # Compare its signed width over seven consecutive cuts with the typical
    # offset of the same trace. Do not bridge a gap or trust a tiny foreshortened tip.
    local_band=0.
    band_limit=0.
    if len(rows)>=15:
        window=np.lib.stride_tricks.sliding_window_view
        width=np.median(window(expected,7),axis=1)
        band=np.abs(np.median(window(actual-expected-bias,7),axis=1))
        budget=np.maximum(1.6,np.maximum(.8*limit[3:-3],.075*width))
        continuous=(u[6:]-u[:-6]<=6.01)&(u[6:]-u[:-6]>=5.99)
        eligible=continuous&(width>=14)
        if eligible.any():
            j=int(np.argmax(np.where(eligible,band-budget,-np.inf)))
            local_band=float(band[j])
            band_limit=float(budget[j])
            if local_band>band_limit:
                peak=j+3
    return dict(samples=len(rows),covered_span=round(float(np.ptp(u)),3),
                uniform=control,passed=bool(max_excess<=2.25 and longest<3 and med.max()<=1.2
                                            and local_band<=band_limit and control.get("passed",True)),
                local_band=round(local_band,3),band_limit=round(band_limit,3),
                largest_error=round(float(diff.max()),3),max_excess=round(max_excess,3),
                edge_bias=round(float(bias[peak]),3),max_local_error=round(float(local.max()),3),
                max_median_excess=round(float(med.max()),3),max_run=int(longest),
                expected=round(float(expected[peak]),3),actual=round(float(actual[peak]),3),
                center=[round(float(x),2) for x in checks[peak][6]])
