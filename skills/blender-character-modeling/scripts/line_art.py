import numpy as np

NEAR = [(b, a) for b in (-1, 0, 1) for a in (-1, 0, 1) if a or b]
NEXT = [(b, a) for b in range(-2, 3) for a in range(-2, 3) if max(abs(a), abs(b)) == 2]


def bell(sigma, order):
    reach = max(1, int(np.ceil(3.5 * sigma)))
    x = np.arange(-reach, reach + 1)
    g = np.exp(-x * x / (2 * sigma * sigma))
    g /= g.sum()
    if order == 1:
        return -x / sigma**2 * g
    if order == 2:
        g = (x * x / sigma**4 - 1 / sigma**2) * g
        return g - g.mean()
    return g


def filtered(field, sigma, order_y, order_x):
    out = np.asarray(field, float)
    for axis, order in ((0, order_y), (1, order_x)):
        weights = bell(sigma, order)[::-1]
        reach = len(weights) // 2
        pad = [(0, 0), (0, 0)]
        pad[axis] = reach, reach
        wide = np.moveaxis(np.pad(out, pad, mode="edge"), axis, 0)
        count = len(wide) - 2 * reach
        out = np.moveaxis(sum(w * wide[k : k + count] for k, w in enumerate(weights)), 0, axis)
    return out


def widest(field, reach):
    out = np.asarray(field, float)
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = reach, reach
        wide = np.moveaxis(np.pad(out, pad, mode="edge"), axis, 0)
        count = len(wide) - 2 * reach
        out = np.moveaxis(np.max([wide[k : k + count] for k in range(2 * reach + 1)], axis=0), 0, axis)
    return out


def contours(field, level=0.5):
    height, width = field.shape
    f = np.asarray(field, float) - level
    inside = f > 0
    near = {}

    def spot(edge):
        flat, across = edge % (height * width), edge < height * width
        i, j = divmod(flat, width)
        a, b = f[i, j], f[i, j + 1] if across else f[i + 1, j]
        t = a / (a - b)
        return (j + t + 0.5, i + 0.5) if across else (j + 0.5, i + t + 0.5)

    down = height * width
    corners = inside[:-1, :-1].astype(int) + inside[:-1, 1:] + inside[1:, 1:] + inside[1:, :-1]
    for i, j in np.argwhere((corners > 0) & (corners < 4)).tolist():
        tl, tr, br, bl = inside[i, j], inside[i, j + 1], inside[i + 1, j + 1], inside[i + 1, j]
        top, right, bottom, left = i * width + j, down + i * width + j + 1, (i + 1) * width + j, down + i * width + j
        cut = [e for e, on in ((top, tl != tr), (right, tr != br), (bottom, br != bl), (left, bl != tl)) if on]
        if len(cut) == 4:
            full = f[i : i + 2, j : j + 2].mean() > 0
            cut = [top, right, bottom, left] if full != tl else [left, top, right, bottom]
        for a, b in zip(cut[::2], cut[1::2]):
            near.setdefault(a, []).append(b)
            near.setdefault(b, []).append(a)
    lines, used = [], set()
    for start in sorted(near, key=lambda e: len(near[e])):
        if start in used:
            continue
        line = [start]
        used.add(start)
        while True:
            after = [e for e in near[line[-1]] if e not in used]
            if not after:
                break
            line.append(after[0])
            used.add(after[0])
        closed = len(line) > 2 and line[0] in near[line[-1]]
        points = np.array([spot(e) for e in line + line[:1] * closed])
        lines.append(points)
    return sorted(lines, key=lambda p: -length(p))


def length(points):
    return float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum())


def area(points):
    x, y = points.T
    return float((x * np.roll(y, -1) - y * np.roll(x, -1)).sum() / 2)


def tidy(points, sigma=1.0):
    closed = len(points) > 8 and np.allclose(points[0], points[-1])
    line = even(points, 0.5)
    weights = bell(sigma / 0.5, 0)
    reach = len(weights) // 2
    if len(line) <= 2 * reach:
        return line
    if closed:
        wide = np.vstack([line[-1 - reach : -1], line, line[1 : 1 + reach]])
    else:
        wide = np.vstack([2 * line[0] - line[reach:0:-1], line, 2 * line[-1] - line[-2 : -2 - reach : -1]])
    return np.stack([np.convolve(wide[:, i], weights, mode="valid") for i in range(2)], axis=1)


def nearest(points, others, block=1024):
    parts = [np.sqrt(((points[i : i + block, None] - others[None]) ** 2).sum(axis=2).min(axis=1)) for i in range(0, len(points), block)]
    return np.concatenate(parts)


def even(points, step=1.0):
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
    keep = np.concatenate([[True], np.diff(run) > 0])
    run, points = run[keep], points[keep]
    at = np.linspace(0, run[-1], max(2, int(round(run[-1] / step)) + 1))
    return np.stack([np.interp(at, run, points[:, i]) for i in range(2)], axis=1)


def turning(points):
    way = np.diff(points, axis=0)
    size = np.linalg.norm(way, axis=1)
    if (size == 0).any():
        raise ValueError("A drawn curve repeats a point")
    way /= size[:, None]
    return np.degrees(np.arccos(np.clip((way[:-1] * way[1:]).sum(axis=1), -1, 1)))


def cornered(turn, sharp, near):
    return turn > sharp if sharp else (turn > 75) | (turn > np.maximum(50, 3 * near))


def curved(points, looped=False, fine=40):
    step = np.sqrt(np.linalg.norm(np.diff(points, axis=0), axis=1))[:, None]
    way = np.diff(points, axis=0) / step
    if looped:
        way, step = np.vstack([way[-1:], way, way[:1]]), np.vstack([step[-1:], step, step[:1]])
    slope = way[:-1] + way[1:] - (way[:-1] * step[:-1] + way[1:] * step[1:]) / (step[:-1] + step[1:])
    if looped:
        step = step[1:-1]
    elif len(points) > 2:
        slope = np.vstack([1.5 * way[0] - slope[0] / 2, slope, 1.5 * way[-1] - slope[-1] / 2])
    else:
        slope = np.vstack([way, way])
    s = np.linspace(0, 1, fine, endpoint=False)[None, :, None]
    a, b, m, n = (v[:, None] for v in (points[:-1], points[1:], slope[:-1] * step, slope[1:] * step))
    out = (2 * s**3 - 3 * s**2 + 1) * a + (s**3 - 2 * s**2 + s) * m + (3 * s**2 - 2 * s**3) * b + (s**3 - s**2) * n
    return np.vstack([out.reshape(-1, points.shape[1]), points[-1:]])


def flowing(points, closed, sharp, step):
    p = np.asarray(points, float)
    if closed:
        p = p if np.allclose(p[0], p[-1]) else np.vstack([p, p[:1]])
        turn = turning(np.vstack([p[-2:-1], p]))
        bent = np.flatnonzero(cornered(turn, sharp, (np.roll(turn, 1) + np.roll(turn, -1)) / 2))
        if not len(bent):
            return even(curved(p, True), step), np.array([], int)
        p = np.roll(p[:-1], -bent[0], axis=0)
        p = np.vstack([p, p[:1]])
    if len(p) == 2:
        return even(p, step), np.array([0, 1])
    turn = np.pad(turning(p), 1)
    stops = [0, *np.flatnonzero(cornered(turn, sharp, np.convolve(turn, [0.5, 0, 0.5], "same"))).tolist(), len(p) - 1]
    pieces = []
    for a, b in zip(stops[:-1], stops[1:]):
        piece = even(curved(p[a : b + 1]), step)
        pieces.append(piece if not pieces else piece[1:])
    corners = np.cumsum([len(q) for q in pieces])[:-1] - 1
    return np.concatenate(pieces), corners


def simplified(points, tolerance):
    keep = np.zeros(len(points), dtype=bool)
    keep[[0, -1]] = True
    spans = [(0, len(points) - 1)]
    if len(points) > 3 and np.allclose(points[0], points[-1]):
        middle = int(np.argmax(np.linalg.norm(points - points[0], axis=1)))
        keep[middle] = True
        spans = [(0, middle), (middle, len(points) - 1)]
    while spans:
        a, b = spans.pop()
        if b - a < 2:
            continue
        way = points[b] - points[a]
        off = points[a + 1 : b] - points[a]
        far = np.abs(off[:, 0] * way[1] - off[:, 1] * way[0]) / max(np.hypot(*way), 1e-9)
        k = int(np.argmax(far))
        if far[k] > tolerance:
            keep[a + 1 + k] = True
            spans += [(a, a + 1 + k), (a + 1 + k, b)]
    return points[keep]


def difference(picture, background):
    return np.linalg.norm(picture[..., :3] - background, axis=2)


def linked(strong, dx, dy, nx, ny, low, high, shortest):
    height, width = strong.shape
    free = strong > low
    lines = []
    for flat in np.argsort(-strong, axis=None):
        i, j = divmod(int(flat), width)
        if strong[i, j] < high:
            break
        if not free[i, j]:
            continue
        free[i, j] = False
        halves = []
        for way in (1, -1):
            y, x = i, j
            tx, ty = -ny[y, x] * way, nx[y, x] * way
            half = []
            while True:
                best = None
                for ring, least in ((NEAR, 0.5), (NEXT, 0.8)):
                    for b, a in ring:
                        p, q = y + b, x + a
                        if 0 <= p < height and 0 <= q < width and free[p, q]:
                            step = np.array([a + dx[p, q] - dx[y, x], b + dy[p, q] - dy[y, x]])
                            far = float(np.hypot(*step))
                            along = float(step @ (tx, ty)) / max(far, 1e-9)
                            same = abs(tx * -ny[p, q] + ty * nx[p, q])
                            if along > least and same > least + 0.1:
                                cost = far + 2 * (1 - same) + 2 * (1 - along)
                                if best is None or cost < best[0]:
                                    best = cost, p, q
                    if best is not None:
                        break
                if best is None:
                    break
                _, p, q = best
                sign = 1 if tx * -ny[p, q] + ty * nx[p, q] > 0 else -1
                tx, ty = -ny[p, q] * sign, nx[p, q] * sign
                for b in (-1, 0, 1):
                    for a in (-1, 0, 1):
                        r, s = y + b, x + a
                        if 0 <= r < height and 0 <= s < width:
                            free[r, s] = False
                y, x = p, q
                half.append((y, x))
            halves.append(half)
        cells = halves[1][::-1] + [(i, j)] + halves[0]
        points = np.array([(q + 0.5 + dx[p, q], p + 0.5 + dy[p, q]) for p, q in cells])
        if len(points) > 1 and length(points) >= shortest:
            lines.append(points)
    return sorted(lines, key=lambda p: -length(p))


def draw(paint, points, color, thick=1):
    step = even(points, 0.4)
    height, width = paint.shape[:2]
    for a in range(thick):
        for b in range(thick):
            x = np.floor(step[:, 0] + a - (thick - 1) / 2).astype(int)
            y = np.floor(step[:, 1] + b - (thick - 1) / 2).astype(int)
            ok = (x >= 0) & (x < width) & (y >= 0) & (y < height)
            paint[y[ok], x[ok]] = color


def enlarged(picture, zoom):
    out = np.asarray(picture, float)
    if zoom == 1:
        return out
    for axis in (0, 1):
        count = out.shape[axis]
        at = (np.arange(count * zoom) + 0.5) / zoom - 0.5
        first = np.floor(at).astype(int)
        t = (at - first).reshape([-1 if k == axis else 1 for k in range(out.ndim)])
        ahead = [np.take(out, np.clip(first + k, 0, count - 1), axis=axis) for k in (-1, 0, 1, 2)]
        out = ahead[1] + 0.5 * t * (
            ahead[2] - ahead[0] + t * (2 * ahead[0] - 5 * ahead[1] + 4 * ahead[2] - ahead[3] + t * (3 * (ahead[1] - ahead[2]) + ahead[3] - ahead[0]))
        )
    return out


def labelled(mask):
    parent = []

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    names = np.full(mask.shape, -1)
    before = []
    for y in range(len(mask)):
        spans = np.flatnonzero(np.diff(np.concatenate([[0], mask[y].astype(int), [0]]))).reshape(-1, 2).tolist()
        now = []
        for a, b in spans:
            k = len(parent)
            parent.append(k)
            names[y, a:b] = k
            now.append((a, b, k))
            for c, d, m in before:
                if c < b and a < d:
                    parent[root(k)] = root(m)
        before = now
    return np.array([root(k) for k in range(len(parent))] + [-1])[names]


def outer_pixels(empty):
    names = labelled(empty)
    rim = np.concatenate([names[0], names[-1], names[:, 0], names[:, -1]])
    return empty & np.isin(names, rim[rim >= 0])


def color_edges(picture, sigma, low, high, shortest, mask=None):
    gx = np.stack([filtered(picture[..., c], sigma, 0, 1) for c in range(3)], axis=-1)
    gy = np.stack([filtered(picture[..., c], sigma, 1, 0) for c in range(3)], axis=-1)
    size = np.sqrt((gx**2 + gy**2).sum(axis=2))
    a, b, c = (gx * gx).sum(axis=2), (gx * gy).sum(axis=2), (gy * gy).sum(axis=2)
    turn = 0.5 * np.arctan2(2 * b, a - c)
    nx, ny = np.cos(turn), np.sin(turn)
    height, width = size.shape
    y, x = np.mgrid[0:height, 0:width]

    def at(way):
        u, v = np.clip(x + way * nx, 0, width - 1), np.clip(y + way * ny, 0, height - 1)
        i, j = np.minimum(v.astype(int), height - 2), np.minimum(u.astype(int), width - 2)
        p, q = u - j, v - i
        return (size[i, j] * (1 - p) + size[i, j + 1] * p) * (1 - q) + (size[i + 1, j] * (1 - p) + size[i + 1, j + 1] * p) * q

    before, after = at(-1), at(1)
    curve = before + after - 2 * size
    t = np.where(np.abs(curve) > 1e-12, 0.5 * (before - after) / np.where(np.abs(curve) > 1e-12, curve, 1), 0)
    strong = np.where((size >= before) & (size > after) & (np.abs(t) <= 0.75), size, 0)
    if mask is not None:
        strong = np.where(mask, strong, 0)
    return linked(strong, t * nx, t * ny, nx, ny, low, high, shortest)
