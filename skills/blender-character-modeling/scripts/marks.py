import secrets

import numpy as np

from line_art import labelled
from sheet_view import save_picture, spread
from steps import fresh_code

GLYPHS = {
    "C": (14, 17, 16, 16, 16, 17, 14),
    "F": (31, 16, 16, 30, 16, 16, 16),
    "H": (17, 17, 17, 31, 17, 17, 17),
    "J": (7, 2, 2, 2, 2, 18, 12),
    "K": (17, 18, 20, 24, 20, 18, 17),
    "L": (16, 16, 16, 16, 16, 16, 31),
    "M": (17, 27, 21, 21, 17, 17, 17),
    "N": (17, 25, 25, 21, 19, 19, 17),
    "P": (30, 17, 17, 30, 16, 16, 16),
    "R": (30, 17, 17, 30, 20, 18, 17),
    "T": (31, 4, 4, 4, 4, 4, 4),
    "X": (17, 17, 10, 4, 10, 17, 17),
    "Y": (17, 17, 10, 4, 4, 4, 4),
    "3": (31, 2, 4, 2, 1, 17, 14),
    "4": (2, 6, 10, 18, 31, 2, 2),
    "7": (31, 1, 2, 4, 8, 8, 8),
    "9": (14, 17, 17, 15, 1, 2, 12),
}
PINK = 0.95, 0.0, 0.72
EMPTY = 0.2, 0.75, 0.35
BLOCK = 8
SHIFT = 0.001
STRONG, SOFT, WORST = 18.0, 10.0, 60.0
LEAST, FACE = 7.0, 2.5
TWIN = 0.3
TOUCHED, SHARE = 5.0, 0.2


def grown(mask, count):
    for _ in range(count):
        mask = spread(mask, np.logical_or)
    return mask


def shrunk(mask, count):
    for _ in range(count):
        mask = spread(mask, np.logical_and)
    return mask


def size_for(picture):
    return 3 if max(picture.shape[:2]) < 1700 else 4


def glyphs(code, size):
    rows = np.zeros((7, 6 * len(code) - 1), dtype=bool)
    for k, char in enumerate(code):
        for i, bits in enumerate(GLYPHS[char]):
            for j in range(5):
                rows[i, 6 * k + j] = bits >> (4 - j) & 1
    return np.pad(rows.repeat(size, 0).repeat(size, 1), size)


def write_code(picture, code, x, y, size):
    ink = glyphs(code, size)
    window = picture[y : y + ink.shape[0], x : x + ink.shape[1]]
    ink = ink[: window.shape[0], : window.shape[1]]
    dark = window.mean() < 0.5
    window[grown(ink, size - 1)] = 0.0 if dark else 1.0
    window[ink] = 1.0 if dark else 0.0


def quiet_spot(picture, height, width, taken):
    gray = picture.mean(axis=2)
    busy = np.abs(np.diff(gray, axis=0, append=gray[-1:])) + np.abs(np.diff(gray, axis=1, append=gray[:, -1:]))
    total = np.pad(busy, ((1, 0), (1, 0))).cumsum(axis=0).cumsum(axis=1)
    tall, wide = gray.shape
    y, x = (n.ravel() for n in np.mgrid[2 : tall - height - 1 : max(3, height // 3), 2 : wide - width - 1 : max(3, height // 3)])
    score = total[y + height, x + width] - total[y, x + width] - total[y + height, x] + total[y, x]
    for a, b, c, d in taken:
        score = np.where((x < c) & (x + width > a) & (y < d) & (y + height > b), np.inf, score)
    chance = np.random.default_rng(secrets.randbits(63)).random(len(score))
    best = np.lexsort((chance, np.round(score, 3)))[: max(12, len(score) // 6)]
    best = best[np.isfinite(score[best])]
    chosen = int(best[secrets.randbelow(len(best))]) if len(best) else 0
    return int(x[chosen]), int(y[chosen])


def coded(picture, path, taken=()):
    size = size_for(picture)
    height, width = glyphs("C" * 5, size).shape
    room = [(0, max(0, least - n)) for n, least in zip(picture.shape[:2], (2 * height, 2 * width))]
    picture = np.pad(np.array(picture, dtype=np.float32), (*room, (0, 0)), constant_values=1.0)
    code = fresh_code()
    write_code(picture, code, *quiet_spot(picture, height, width, taken), size)
    save_picture(picture, path)
    return code


def outline_box(picture, box, thick):
    x0, y0, x1, y1 = box
    for grow, color in ((1, (1.0, 1.0, 1.0)), (0, PINK)):
        a, b, c, d, t = max(x0 - thick - grow, 0), max(y0 - thick - grow, 0), x1 + thick + grow, y1 + thick + grow, thick + 2 * grow
        for rows, columns in ((slice(b, b + t), slice(a, c)), (slice(d - t, d), slice(a, c)), (slice(b, d), slice(a, a + t)), (slice(b, d), slice(c - t, c))):
            picture[rows, columns] = color


def overlapping(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def surface_of(box):
    return max(1, (box[2] - box[0]) * (box[3] - box[1]))


def label_spot(picture, box, height, width, taken):
    x0, y0, x1, y1 = box
    tall, wide = picture.shape[:2]
    spots = [(x0, y0 - height - 4), (x0, y1 + 4), (x1 + 4, y0), (x0 - width - 4, y0), (x1 - width, y0 - height - 4), (x1 - width, y1 + 4), (x0 + 3, y0 + 3), (x0 + 3, y1 - height - 3)]
    spots = [(int(np.clip(x, 0, wide - width)), int(np.clip(y, 0, tall - height))) for x, y in spots]
    return min(spots, key=lambda spot: sum(overlapping((*spot, spot[0] + width, spot[1] + height), other) for other in taken))


def lab(rgb):
    c = np.clip(rgb, 0, 1)
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    x = c @ np.array([[0.4339, 0.2126, 0.0177], [0.3762, 0.7152, 0.1095], [0.1899, 0.0722, 0.8728]])
    f = np.where(x > 0.008856, np.cbrt(x), 7.787 * x + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1).astype(np.float32)


def softened(picture):
    wide = np.pad(picture, ((1, 1), (1, 1), (0, 0)), mode="edge")
    wide = 0.25 * wide[:-2] + 0.5 * wide[1:-1] + 0.25 * wide[2:]
    return 0.25 * wide[:, :-2] + 0.5 * wide[:, 1:-1] + 0.25 * wide[:, 2:]


def apart(colors, others, reach):
    height, width = colors.shape[:2]
    wide = np.pad(others, ((reach, reach), (reach, reach), (0, 0)), mode="edge")
    best = np.full((height, width), np.inf, dtype=np.float32)
    for y in range(-reach, reach + 1):
        for x in range(-reach, reach + 1):
            if x * x + y * y <= reach * reach + 1:
                gap = colors - wide[y + reach : y + reach + height, x + reach : x + reach + width]
                np.minimum(best, (gap * gap).sum(axis=2), out=best)
    return np.sqrt(best)


def on_empty(rgba):
    return rgba[..., :3] * rgba[..., 3:] + (1 - rgba[..., 3:]) * np.array(EMPTY, dtype=np.float32)


def tall_px(view):
    return view.sheet["ground_y"] - view.sheet["top_y"]


def heat_of(view, model):
    drawn = np.where(view.mask[..., None], view.picture[..., :3], np.array(EMPTY, dtype=np.float32))
    ours, theirs = lab(softened(drawn)), lab(softened(model))
    reach = max(1, min(2, round(SHIFT * tall_px(view))))
    heat = np.minimum(np.maximum(apart(theirs, ours, reach), apart(ours, theirs, reach)), WORST)
    heat[view.ignored] = 0
    return heat


def patches(heat, limit, thin, join, weigh):
    mask = grown(shrunk(heat > limit, thin), thin) & (heat > 0.6 * limit)
    names = labelled(grown(mask, join))
    found = []
    for name in np.unique(names[names >= 0]):
        here = (names == name) & mask
        y, x = np.nonzero(here)
        if len(y):
            worth = weigh(float(y.mean())) * float(heat[here].sum())
            found.append({"worth": worth, "box": [int(x.min()), int(y.min()), int(x.max()) + 1, int(y.max()) + 1], "mask": here})
    return found


def local_range(image):
    """Per-channel envelope over a 3 by 3 neighborhood, without wrapping across borders."""
    low=high=image
    for axis in (0,1):
        low=np.minimum(low,np.minimum(np.roll(low,1,axis),np.roll(low,-1,axis)))
        high=np.maximum(high,np.maximum(np.roll(high,1,axis),np.roll(high,-1,axis)))
    return low,high


def supported_ink(source,model,valid,signal):
    """A thinner line is supported only by the matching colors on BOTH flanks,
    or by a corresponding stroke between two matching parts of the same surface.
    A dark mark in the middle of blank skin has neither kind of support.
    """
    y,x=np.nonzero(signal)
    keep=np.zeros(len(y),dtype=bool)
    center=source[y,x]
    light=np.array([.213,.715,.072],dtype=np.float32)
    value=center@light
    # Antialiased eye highlights can be darker than nearby sclera. They
    # are still *brighter* than the replacement iris at their own position.
    # Only a darker reference pixel can be a missing ink stroke.
    neutral=(np.ptp(center,axis=1)<.20)&(value<model[y,x]@light)
    h,w=valid.shape
    # A two-pixel band has an interior square even when both adjacent
    # colors survive. Treat that as an independent design element.
    dark=np.zeros_like(signal)
    dark[y,x]=neutral&(value<.40)
    squares=dark[:-1,:-1]&dark[1:,:-1]&dark[:-1,1:]&dark[1:,1:]
    thick=np.zeros_like(signal)
    for row in (0,1):
        for column in (0,1):
            thick[row:row+h-1,column:column+w-1]|=squares
    thin=~thick[y,x]
    for dy,dx in ((0,1),(1,0),(1,1),(1,-1)):
        # Interior samples are at least two pixels from the image edge.
        neighbors=np.minimum.reduce([model[y+dy*k,x+dx*k]@light for k in (-2,-1,0,1,2)])
        for d in (2,3,4):
            ya,yb=(y-dy*d).clip(0,h-1),(y+dy*d).clip(0,h-1)
            xa,xb=(x-dx*d).clip(0,w-1),(x+dx*d).clip(0,w-1)
            a,b=source[ya,xa],source[yb,xb]
            u,v=model[ya,xa],model[yb,xb]
            matched=(valid[ya,xa]&valid[yb,xb]&(np.max(abs(a-u),axis=1)<.115)&(np.max(abs(b-v),axis=1)<.115))
            la,lb=a@light,b@light
            shade=np.minimum(la,lb)-value
            ink=(np.maximum(la,lb)-value>.08)&neutral
            seam=(np.max(abs(a-b),axis=1)>.16)&(np.max(abs(u-v),axis=1)>.13)
            stroke=np.minimum(u@light,v@light)-neighbors
            # Antialiasing can put the mixed ink pixel above the darker flank.
            # On a single surface require an actual stroke of matching polarity.
            keep|=matched&((ink&seam&thin)|(neutral&(shade>.045)&(stroke>=np.maximum(.045,.25*shade))))
    out=np.zeros_like(signal)
    out[y[keep],x[keep]]=True
    return out


def resized_spots(source,rgb,inside):
    """A closed spot can shrink or grow by a whole rim while retaining every color.
    Look for an annulus with one signed change, a shared center and a matching surround.
    """
    delta=rgb-source
    signal=(np.max(abs(delta),axis=2)>.11)&inside
    if not signal.any():
        return []
    y,x=np.nonzero(signal)
    ids=labelled(grown(signal,1))[y,x]
    order=np.argsort(ids,kind="stable")
    limits=np.r_[0,np.flatnonzero(np.diff(ids[order]))+1,len(order)]
    found=[]
    for lo,hi in zip(limits,limits[1:]):
        if not 8<=hi-lo<=250:
            continue
        u,v=x[order[lo:hi]],y[order[lo:hi]]
        x0,y0,x1,y1=map(int,(u.min(),v.min(),u.max()+1,v.max()+1))
        a,b=x1-x0,y1-y0
        if min(a,b)<4 or max(a,b)>18 or min(a,b)<.6*max(a,b):
            continue
        cx,cy=(x0+x1)/2,(y0+y1)/2
        core=delta[int(cy),int(cx)]
        if np.max(abs(core))>.075:
            continue
        radius=((u+.5-cx)/a)**2+((v+.5-cy)/b)**2
        if (radius<.04).any() or len(set(zip(u<cx,v<cy)))<4:
            continue
        diff=delta[v,u]
        axis=int(np.argmax(abs(diff.sum(axis=0))))
        signed=float(abs(diff[:,axis].sum()))
        if signed<2.5 or signed<.90*abs(diff[:,axis]).sum():
            continue
        yy,xx=np.mgrid[y0-1:y1+1,x0-1:x1+1]
        rim=(yy==y0-1)|(yy==y1)|(xx==x0-1)|(xx==x1)
        yy,xx=yy[rim],xx[rim]
        if not inside[yy,xx].all() or np.percentile(abs(delta[yy,xx,axis]),85)>.08:
            continue
        color=source[int(cy),int(cx),axis]
        if np.median(abs(source[yy,xx,axis]-color))<.18:
            continue
        found.append(dict(box=[x0,y0,x1,y1],worth=LEAST+signed,reason="changed local diameter"))
    return found


def small_regions(view):
    """Reuse immutable source measurements when many candidate renders share a view."""
    from regions import index
    valid=view.mask&~view.ignored
    key=(hash(view.picture.tobytes()),hash(valid.tobytes()))
    old=getattr(view,"_small_regions",None)
    if old and old[0]==key:
        return old[1]
    patches=[r for _,r,_ in index(view.picture,valid) if r["kind"] in ("stroke","junction")]
    if hasattr(view,"__dict__"):
        view._small_regions=(key,patches)
    return patches


def tiny_changes(view,rgb,inside):
    """Check uninterrupted ties and the full length of isolated narrow strokes."""
    from feature_pixels import visible_feature
    results=[]
    source=view.picture[...,:3]
    h,w=inside.shape
    for patch in small_regions(view):
        x,y=patch["center"]
        a,b,c,d=patch["bounds"]
        if not inside[y,x]:
            continue
        if patch["kind"]=="junction":
            if x<2 or y<2 or x+2>=w or y+2>=h:
                continue
            surround=np.asarray(patch["surround"])/255.
            def strength(image):
                crop=image[y-1:y+2,x-1:x+2,:3]
                signal=np.max(abs(crop-surround),axis=2)
                return float(signal.max(axis=1 if patch["vertical"] else 0).min())
            expected,observed=strength(source),strength(rgb)
            if expected>=.12 and observed<min(.12,.86*expected):
                results.append(dict(box=[a,b,c,d],reason="interrupted junction",worth=LEAST+expected))
        elif 8<=max(c-a,d-b) and min(c-a,d-b)<=3 and patch["area"]>=.85*max(c-a,d-b):
            # A single line on an even surface can change length while the
            # missing or extra pixels at either end form two tiny clusters.
            if min(a,b,w-c,h-d)<4 or not inside[b-2:d+2,a-2:c+2].all():
                continue
            bank=source[b-3:d+3,a-3:c+3]
            rim=np.concatenate((bank[0],bank[-1],bank[:,0],bank[:,-1]))
            if np.ptp(rim,axis=0).max()>.10:
                continue
            axis=int(d-b>c-a)
            line=np.array([[(a+c)/2,b],[(a+c)/2,d]] if axis else [[a,(b+d)/2],[c,(b+d)/2]])
            _,check=visible_feature(source,rgb,line,"lip",2.)
            change=abs(check.get("actual_px",0)-check.get("expected_px",0))
            if not check.get("passed",True) and change>=3:
                results.append(dict(box=[a-2,b-2,c+2,d+2],reason="changed stroke length",worth=LEAST+change))
    return results


def missing_detail(view,model,covered):
    """Find small missing marks and extras on an otherwise unmarked surface."""
    rgb=model[...,:3]
    source=view.picture[...,:3]
    low,high=local_range(rgb)
    gap=np.maximum(source-high,low-source).max(axis=2)
    quiet=(high-low).max(axis=2)<.055
    valid=view.mask&~view.ignored
    inside=shrunk(valid,2)&~covered
    signal=(((gap>.05)&quiet)|(gap>.20))&inside
    if signal.any():
        signal&=~supported_ink(source,rgb,valid,signal)
    # The reciprocal test catches an extra mole or button on a flat surface.
    low,high=local_range(source)
    extra=np.maximum(rgb-high,low-rgb).max(axis=2)
    new=(extra>.18)&shrunk((high-low).max(axis=2)<.055,2)&inside
    gap=np.where(new,np.maximum(gap,extra),gap)
    signal|=new
    small=resized_spots(source,rgb,inside)+tiny_changes(view,rgb,inside)
    if not signal.any():
        return small
    ids=labelled(grown(signal,1))
    y,x=np.nonzero(signal)
    labels=ids[y,x]
    order=np.argsort(labels,kind="stable")
    bounds=np.r_[0,np.flatnonzero(np.diff(labels[order]))+1,len(y)]
    for lo,hi in zip(bounds,bounds[1:]):
        if hi-lo<4:
            continue
        keep=order[lo:hi]
        u,v=x[keep],y[keep]
        score=float(gap[v,u].sum())
        if score<.54:
            continue
        reason="extra local detail" if new[v,u].mean()>.5 else "missing local detail"
        if any(overlapping(p["box"],[int(u.min()),int(v.min()),int(u.max()+1),int(v.max()+1)])>0 for p in small if p["reason"]=="changed local diameter"):
            continue
        small.append(dict(box=[int(u.min()),int(v.min()),int(u.max()+1),int(v.max()+1)],
                          worth=LEAST+score,reason=reason))
    return small


def differing(view, model, chin, heat=None):
    if heat is None:
        heat=heat_of(view, model)
    scale = 1000 / tall_px(view) ** 2
    neck = view.to_pixel(0, chin)[1] - view.box[1] if chin is not None else -1
    weigh = lambda row: scale * (FACE if row < neck else 1.0)
    strong = [patch for patch in patches(heat, STRONG, 1, 2, weigh) if patch["worth"] >= LEAST]
    covered = np.any([patch["mask"] for patch in strong], axis=0) if strong else np.zeros(heat.shape, dtype=bool)
    soft = [patch for patch in patches(heat, SOFT, 2, 1, weigh) if patch["worth"] >= LEAST and (patch["mask"] & covered).sum() < 0.35 * patch["mask"].sum()]
    for patch in soft:
        covered|=patch["mask"]
    # A fragment fully enclosed in an existing frame is already presented to
    # the reviewer. Keep adjacent or partly overlapping details independent.
    fine=[piece for piece in missing_detail(view,model,covered)
          if not any(overlapping(p["box"],piece["box"])==surface_of(piece["box"]) for p in strong+soft)]
    found, twins = sorted(strong + soft + fine, key=lambda patch: -patch["worth"]), set()
    middle = view.sheet["axis_x"] - view.box[0]
    for number, patch in enumerate(found):
        patch["twin"] = None
        if view.axis != "x" or number in twins:
            continue
        x0, y0, x1, y1 = patch["box"]
        across = [2 * middle - x1, y0, 2 * middle - x0, y1]
        for other in range(number + 1, len(found)):
            box = found[other]["box"]
            if other not in twins and overlapping(across, box) > TWIN * min(surface_of(across), surface_of(box)):
                patch["twin"] = box
                twins.add(other)
                break
    return [patch for number, patch in enumerate(found) if number not in twins]


def touched(patch, model, before, view, previous=None, current=None):
    if before is None or before.shape != model.shape:
        return False
    x0, y0, x1, y1 = patch["box"]
    room = round(min(0.5 * max(x1 - x0, y1 - y0), 0.05 * len(model)))
    near = slice(max(y0 - room, 0), y1 + room), slice(max(x0 - room, 0), x1 + room)
    # A different render counts as a correction only if the residual against the same source got smaller.
    if previous is None:
        previous=heat_of(view,before)
    if current is None:
        current=heat_of(view,model)
    old=float(previous[near].mean())
    new=float(current[near].mean())
    return new+0.01 < old


def coarse(picture):
    tall, wide = (n // BLOCK * BLOCK for n in picture.shape[:2])
    return picture[:tall, :wide].reshape(tall // BLOCK, BLOCK, wide // BLOCK, BLOCK, 3).mean(axis=(1, 3)).clip(0, 1).__mul__(255).round().astype(np.uint8)


def alike(blocks, before):
    return before is not None and before.shape == blocks.shape and bool(np.abs(blocks.astype(int) - before).max() < 5)
