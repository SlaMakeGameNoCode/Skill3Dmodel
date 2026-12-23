import numpy as np
from mathutils.bvhtree import BVHTree

from line_art import flowing
from section_loft import Cage, distance_along, monotone, slab, spline

VIEWS = {
    "front": ((1, 0, 0), (0, 0, 1), (0, -1, 0)),
    "back": ((1, 0, 0), (0, 0, 1), (0, 1, 0)),
    "side_pos_x": ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
    "side_neg_x": ((0, 1, 0), (0, 0, 1), (-1, 0, 0)),
    "top": ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
    "bottom": ((1, 0, 0), (0, 1, 0), (0, 0, -1)),
}


class Views(dict):
    def __missing__(self, name):
        raise ValueError(f"No view {name!r}. Name the side of the character: {', '.join(self)}. side_pos_x is its left side, whatever the sheet calls it")


VIEWS = Views({name: np.array(axes, float) for name, axes in VIEWS.items()})


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class Host:
    def __init__(self, shells):
        points, tris = [], []
        count = 0
        for p, faces in shells:
            quads = np.asarray(faces) + count
            points.append(p)
            tris += [quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]
            count += len(p)
        self.points, self.tris = np.concatenate(points), np.concatenate(tris)
        corners = self.points[self.tris]
        flat = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
        total = np.zeros_like(self.points)
        for i in range(3):
            np.add.at(total, self.tris[:, i], flat)
        self.normals = unit(total)
        self.size = float(np.ptp(self.points, axis=0).max())
        self.tree = BVHTree.FromPolygons(self.points.tolist(), self.tris.tolist())

    def smooth_normal(self, tri, at):
        a, b, c = self.points[self.tris[tri]]
        area = np.cross(b - a, c - a)
        size = max(area @ area, 1e-24)
        w = np.array([np.cross(c - b, at - b) @ area, np.cross(a - c, at - c) @ area, np.cross(b - a, at - a) @ area]) / size
        return unit(np.clip(w, 0, 1) @ self.normals[self.tris[tri]])

    def settle(self, spots):
        spots = np.asarray(spots, float)
        flat = spots.reshape(-1, 3)
        out, normals = np.empty_like(flat), np.empty_like(flat)
        for k, p in enumerate(flat):
            hit, _, tri, _ = self.tree.find_nearest(p.tolist())
            normals[k] = self.smooth_normal(tri, np.array(hit))
            out[k] = p - ((p - np.array(hit)) @ normals[k]) * normals[k]
        return out.reshape(spots.shape), normals.reshape(spots.shape)

    def drape(self, view, grid, reach=0.09):
        right, up, toward = VIEWS[view]
        spots, missed = self.cast(view, grid, reach, True)
        raw = spots @ toward
        weight = np.where(missed, 0.02, 1.0)
        depth, trust = raw, weight
        for _ in range(3):
            seat = right * grid[..., :1] + up * grid[..., 1:] + toward * depth[..., None]
            along = distance_along(seat[:, seat.shape[1] // 2])
            across = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(seat, axis=1), axis=2).mean(axis=0))])
            depth = rested(raw, trust, along, across)
            trust = weight / (1 + ((raw - depth) / (0.03 * along[-1])) ** 2)
        return right * grid[..., :1] + up * grid[..., 1:] + toward * depth[..., None]

    def cast(self, view, spots, reach=0.05, tell=False):
        right, up, toward = VIEWS[view]
        spots = np.asarray(spots, float)
        flat = spots.reshape(-1, 2)
        out = np.empty((len(flat), 3))
        missed = np.zeros(len(flat), dtype=bool)
        far = self.size * 4 + np.abs(self.points).max()
        seen = np.stack([self.points @ right, self.points @ up], axis=1)
        facing = self.normals @ toward > -0.2
        for k, (a, b) in enumerate(flat):
            hit = self.tree.ray_cast((right * a + up * b + toward * far).tolist(), (-toward).tolist())[0]
            if hit is not None:
                out[k] = hit
                continue
            gap = np.linalg.norm(seen - (a, b), axis=1) + np.where(facing, 0, self.size)
            near = int(np.argmin(gap))
            if gap[near] > reach:
                raise ValueError(f"The traced point {a:.3f}, {b:.3f} lies {gap[near]:.3f} away from the host in the {view} view")
            out[k] = right * a + up * b + toward * (self.points[near] @ toward)
            missed[k] = True
        out = out.reshape(*spots.shape[:-1], 3)
        return (out, missed.reshape(spots.shape[:-1])) if tell else out


def bending(run):
    step = np.diff(run)
    mean = (step[:-1] + step[1:]) / 2
    out, k = np.zeros((max(len(run) - 2, 0), len(run))), np.arange(len(run) - 2)
    out[k, k], out[k, k + 2] = 1 / (step[:-1] * mean), 1 / (step[1:] * mean)
    out[k, k + 1] = -out[k, k] - out[k, k + 2]
    return out * np.sqrt(mean)[:, None]


def rested(raw, weight, along, across, slack=0.05, spread=0.12):
    along, across = along / along[-1], across / across[-1]
    long, wide = np.gradient(along), np.gradient(across)
    down, over = bending(along), bending(across)
    pull = np.diag((weight * long[:, None] * wide).ravel())
    stiff = slack**4 * np.kron(down.T @ down, np.diag(wide)) + spread**4 * np.kron(np.diag(long), over.T @ over)
    return np.linalg.solve(pull + stiff, pull @ raw.ravel()).reshape(raw.shape)


def table(value, at, label):
    if np.ndim(value) == 0:
        return np.full(len(at), float(value))
    rows = np.asarray(value, float)
    if rows.ndim == 1:
        rows = np.stack([np.linspace(0, 1, len(rows)), rows], axis=1)
    if rows.ndim != 2 or rows.shape[1] != 2 or (np.diff(rows[:, 0]) <= 0).any() or not np.isfinite(rows).all():
        raise ValueError(f"{label}: give a number, a list of numbers, or rows of [run fraction, number]")
    return monotone(rows[:, 0], rows[:, 1], at)


def spots_of(points, view, host, closed=False, angle=30):
    if view and all(len(p) == 2 for p in points):
        p = np.asarray(points, float)
        run = distance_along(np.vstack([p, p[:1]]) if closed else p)[-1]
        points = flowing(p, closed, 180 if angle is None else angle, run / 80)[0][: -1 if closed else None]
    out = []
    for p in points:
        if isinstance(p[0], str):
            out.append(host.cast(p[0], p[1:]))
        elif len(p) == 3:
            out.append(np.asarray(p, float))
        elif view:
            out.append(host.cast(view, p))
        else:
            raise ValueError("Name the view of the traced points")
    return np.array(out)


def corner_marks(line, closed, angle):
    if angle is None:
        return []
    step = unit(np.diff(np.vstack([line, line[:1]]) if closed else line, axis=0))
    turn = np.degrees(np.arccos(np.clip((step * np.roll(step, 1, axis=0)).sum(axis=1), -1, 1)))
    return [k for k in range(len(step)) if (closed or k) and turn[k] > angle]


def run_line(points, segments, closed, angle):
    marks = corner_marks(points, closed, angle)
    if closed:
        first = marks[0] if marks else 0
        points = np.roll(points, -first, axis=0)
        points = np.vstack([points, points[:1]])
        marks = [m - first for m in marks]
    looped = closed and not marks
    stops = sorted({0, *marks, len(points) - 1})
    pieces = []
    for a, b in zip(stops[:-1], stops[1:]):
        part = points[a : b + 1]
        knots = distance_along(part)
        if (np.diff(knots) <= 0).any():
            raise ValueError("A traced line repeats a point")
        at = np.linspace(0, knots[-1], 200)
        if looped:
            wrap = min(4, len(part) - 1)
            part = np.vstack([part[-1 - wrap : -1], part, part[1 : 1 + wrap]])
            knots = np.concatenate([knots[-1 - wrap : -1] - knots[-1], knots, knots[1 : 1 + wrap] + knots[-1]])
        pieces.append(spline(knots, part, at))
    lengths = np.array([distance_along(p)[-1] for p in pieces])
    counts = np.maximum(1, np.round(segments * lengths / lengths.sum())).astype(int)
    rows, before, after, hard = [], [], [], []
    for fine, count in zip(pieces, counts):
        s = distance_along(fine)
        at = np.linspace(0, s[-1], count + 1)
        slope = unit(np.gradient(fine, s, axis=0))
        spot = np.stack([np.interp(at, s, fine[:, i]) for i in range(3)], axis=1)
        way = unit(np.stack([np.interp(at, s, slope[:, i]) for i in range(3)], axis=1))
        if rows:
            after[-1], hard[-1] = way[0], True
            spot, way = spot[1:], way[1:]
        rows += list(spot)
        before += list(way)
        after += list(way)
        hard += [False] * len(spot)
    rows, before, after, hard = (np.array(v) for v in (rows, before, after, hard))
    if closed:
        before[0], hard[0] = before[-1], not looped
        if looped:
            before[0] = after[0] = unit(before[0] + after[0])
        rows, before, after, hard = rows[:-1], before[:-1], after[:-1], hard[:-1]
    return rows, before, after, hard


def strip(
    host,
    line,
    *,
    width,
    thickness,
    segments=None,
    across=2,
    lift=0.0,
    sink=None,
    crown=0.3,
    shift=0.0,
    corners=None,
    closed=False,
    follow=True,
):
    line = np.asarray(line, float)
    if closed and np.allclose(line[0], line[-1]):
        line = line[:-1]
    if len(line) < 2:
        raise ValueError("A strip needs at least two traced points")
    fine, length = np.linspace(0, 1, 60), distance_along(np.vstack([line, line[:1]]) if closed else line)[-1]
    broad = float(table(width, fine, "width").max())
    segments = segments or int(np.clip(round(length / (1.2 * broad)), 8, 64))
    pace = length / segments
    across = int(np.clip(round(2.5 * broad / pace), 1, across))
    rows, before, after, hard = run_line(line, segments, closed, corners)
    rows, normal = host.settle(rows)
    smooth = normal.copy()
    for _ in range(2):
        near = np.roll(smooth, 1, axis=0) + np.roll(smooth, -1, axis=0)
        if not closed:
            near[[0, -1]] = 2 * smooth[[0, -1]]
        smooth = unit(2 * smooth + near)
    normal = smooth
    run = distance_along(np.vstack([rows, rows[:1]]) if closed else rows)
    at = run[: len(rows)] / run[-1]
    wide, high, up = (table(v, at, n) for v, n in ((width, "width"), (thickness, "thickness"), (lift, "lift")))
    wide = np.maximum(wide, min(0.25 * broad, 0.2 * pace * across))
    first, second = unit(np.cross(normal, before)), unit(np.cross(normal, after))
    side = (first + second) / np.maximum(1 + (first * second).sum(axis=1, keepdims=True), 0.4)
    c = np.linspace(-1, 1, across + 1)
    spot = rows[:, None] + side[:, None] * ((c + shift) / 2)[None, :, None] * wide[:, None, None]
    if follow:
        spot, facing = host.settle(spot)
        facing = unit(facing + normal[:, None])
    else:
        facing = np.repeat(normal[:, None], across + 1, axis=1)
    height = high[:, None] * ((1 - crown) + crown * np.sqrt(np.maximum(1 - c**2, 0)))[None]
    deep = np.maximum(0.35 * high, 0.12 * pace - high * (1 - crown)) if sink is None else table(sink, at, "sink")
    outer = spot + facing * (up[:, None] + height)[..., None]
    inner = spot + facing * (up - deep)[:, None, None]
    cage = slab(outer, inner, closed)
    if hard.any():
        count = len(outer) * (across + 1)
        for i in np.flatnonzero(hard):
            rung = np.arange(across + 1) + i * (across + 1)
            cage.sharp += [(int(a), int(b)) for a, b in zip(rung[:-1], rung[1:])]
            cage.sharp += [(int(k), int(k) + count) for k in rung[[0, -1]]]
    return cage


def edge_line(grid, edge, inset, start, stop):
    side = {"top": (0, 0), "bottom": (0, -1), "left": (1, 0), "right": (1, -1)}
    if edge not in side:
        raise ValueError(f"edge is one of {sorted(side)}")
    axis, end = side[edge]
    lines = np.moveaxis(grid, axis, 0)
    lines = lines[::-1] if end else lines
    depth = np.stack([distance_along(lines[:, k]) for k in range(lines.shape[1])], axis=1)
    out = np.array([[np.interp(inset, depth[:, k], lines[:, k, i]) for i in range(3)] for k in range(lines.shape[1])])
    run = distance_along(out)
    at = np.linspace(start * run[-1], stop * run[-1], max(40, 2 * len(out)))
    return np.stack([np.interp(at, run, out[:, i]) for i in range(3)], axis=1)


def level(line):
    way = np.diff(line[:, 1])
    return bool((way > 0).all() or (way < 0).all())


class Heights:
    def __init__(self, line):
        line = np.asarray(line, float)
        if not level(line):
            raise ValueError("A line that gives the depth has to rise or fall all the way. Give rows [fraction of the run, depth] for a lock that turns")
        self.rows = line[np.argsort(line[:, 1])]

    def reaching(self, depth, height):
        inside = self.rows[0, 1] <= height <= self.rows[-1, 1]
        return self if inside else Heights(np.vstack([self.rows, [depth, height]])[np.argsort([*self.rows[:, 1], height])])

    def __call__(self, heights):
        return monotone(self.rows[:, 1], self.rows[:, 0], heights)


def in_reach(gap, size):
    if gap > 3 * size:
        raise ValueError(f"extend: the root point lies {gap:.3g} from the lock, which is {size:.3g} long. Put it inside the hair, just behind the end the lock grows from")


def rooted(first, second, root, fine=14):
    root = np.asarray(root, float)
    middle = (first[0] + second[0]) / 2
    way = unit(middle - root)
    out = []
    for line in (first, second):
        beside, run = line[0] - middle, distance_along(line)
        start = root + 0.5 * (beside - (beside @ way) * way)
        size = np.linalg.norm(line[0] - start)
        if size < 1e-6:
            raise ValueError("extend: the root point lies on the end of the lock. Move it past that end, away from the tip")
        ahead = unit(line[max(1, int(np.searchsorted(run, 0.08 * run[-1])))] - line[0]) * size
        t = np.linspace(0, 1, fine, endpoint=False)[:, None]
        hidden = (1 + 2 * t) * (1 - t) ** 2 * start + t * (1 - t) ** 2 * (line[0] - start) + t**2 * (3 - 2 * t) * line[0] - t**2 * (1 - t) * ahead
        out.append(np.vstack([hidden, line]))
    return out


def unseen(line, count, spots):
    run = distance_along(line)
    fine = np.linspace(0, run[-1], 600)
    path = np.stack([np.interp(fine, run, line[:, k]) for k in range(line.shape[1])], axis=1)
    at = fine[np.linalg.norm(spots[:, None] - path[None], axis=2).argmin(axis=1)]
    t = np.clip(at / run[count], 0, 1)
    return (1 - t) ** 2 * (1 + 2 * t)


def halves(outline):
    line = np.asarray(outline, float)
    root = (line[0] + line[-1]) / 2
    tip = int(np.argmax(np.linalg.norm(line - root, axis=1)))
    if not 0 < tip < len(line) - 1:
        raise ValueError("Draw a lock from one side of its root, around its tip, to the other side of its root")
    return line[: tip + 1], line[tip:][::-1]


def evenly_on(line, count):
    run = distance_along(line)
    if (np.diff(run) <= 0).any():
        raise ValueError("A drawn line repeats a point")
    at = np.linspace(0, run[-1], count)
    return np.stack([np.interp(at, run, line[:, k]) for k in range(line.shape[1])], axis=1)


def matched(first, second, count, axes):
    fine = 90
    a, b = (evenly_on(line[:, :axes], fine) for line in (first, second))
    gap = np.linalg.norm(a[:, None] - b[None], axis=2)
    best = np.full((fine, fine), np.inf)
    best[0, 0] = gap[0, 0]
    for d in range(1, 2 * fine - 1):
        i = np.arange(max(0, d - fine + 1), min(d, fine - 1) + 1)
        j = d - i
        ways = [
            np.where(i > 0, best[i - 1, j], np.inf) + gap[i, j],
            np.where(j > 0, best[i, j - 1], np.inf) + gap[i, j],
            np.where((i > 0) & (j > 0), best[i - 1, j - 1], np.inf) + 1.8 * gap[i, j],
        ]
        best[i, j] = np.min(ways, axis=0)
    path = [(fine - 1, fine - 1)]
    while path[-1] != (0, 0):
        i, j = path[-1]
        ways = [(i - 1, j), (i, j - 1), (i - 1, j - 1)]
        path.append(min((w for w in ways if min(w) >= 0), key=lambda w: best[w]))
    path = np.array(path[::-1], float) / (fine - 1)
    runs = [distance_along(line[:, :axes]) for line in (first, second)]
    sizes = np.array([run[-1] for run in runs])
    at = np.linspace(0, 1, 2 * fine)
    step = np.diff(np.stack([np.interp(at, path @ sizes / sizes.sum(), path[:, k]) for k in (0, 1)], axis=1), axis=0)
    for _ in range(12):
        wide = np.pad(step, ((1, 1), (0, 0)), mode="edge")
        step = (wide[:-2] + 2 * step + wide[2:]) / 4
    share = np.vstack([[0, 0], np.cumsum(np.maximum(step, 0.3 / len(step)), axis=0)])
    share /= share[-1]
    pairs = []
    for k, (line, run) in enumerate(zip((first, second), runs)):
        spots = np.interp(np.linspace(0, 1, count), at, share[:, k]) * run[-1]
        pairs.append(np.stack([np.interp(spots, run, line[:, i]) for i in range(line.shape[1])], axis=1))
    return np.stack(pairs, axis=1)


def ribbon(first, second, angle, fine=72):
    marks = [[0, *corner_marks(line, False, angle), len(line) - 1] for line in (first, second)]
    if len(marks[0]) != len(marks[1]):
        marks = [[0, len(line) - 1] for line in (first, second)]
    pieces = [(first[p : q + 1], second[u : v + 1]) for p, q, u, v in zip(marks[0][:-1], marks[0][1:], marks[1][:-1], marks[1][1:])]
    sizes = np.array([distance_along(a)[-1] + distance_along(b)[-1] for a, b in pieces])
    return joined(pieces, [max(8, round(fine * size / sizes.sum())) for size in sizes], first.shape[1])


def joined(pieces, counts, axes):
    rows, hard = [], []
    for (a, b), count in zip(pieces, counts):
        rows.append(matched(a, b, count, axes)[bool(rows) :])
        hard.append(sum(map(len, rows)) - 1)
    return np.concatenate(rows), hard[:-1]


def blunted(pairs, least):
    middle, across = pairs.mean(axis=1), pairs[:, 1] - pairs[:, 0]
    along = unit(np.gradient(middle, axis=0))
    start = int(np.argmax(np.linalg.norm(across, axis=1)))
    held, worst = across.copy(), (0.0, 0)
    for order in (range(start, len(pairs)), range(start, -1, -1)):
        way = unit(across[start])
        for k in order:
            turned = unit(way - (way @ along[k]) * along[k])
            wide = across[k] @ turned
            if 0.15 * len(pairs) < k < 0.85 * len(pairs):
                worst = min(worst, (wide, k))
            held[k] = across[k] if wide > least else turned * least
            way = unit(held[k])
    if worst[0] < -0.25 * np.linalg.norm(across[start]):
        raise ValueError(f"The two edges cross at {np.round(middle[worst[1]], 4).tolist()}. Draw one edge on each side of the lock, both from its root to its tip")
    return np.stack([middle - held / 2, middle + held / 2], axis=1)


def whetted(pairs, pointed, least):
    middle, across = pairs.mean(axis=1), pairs[:, 1] - pairs[:, 0]
    run, wide = distance_along(middle), np.linalg.norm(across, axis=1)
    reach = min(6 * least, 0.12 * run[-1])
    size = wide.copy()
    for sharp, left in zip(pointed, (run, run[-1] - run)):
        if sharp:
            base = np.interp(reach, *(row[np.argsort(left)] for row in (left, wide)))
            size = np.where(left < reach, base * (0.2 + 0.8 * left / reach), size)
    held = across * (size / np.maximum(wide, 1e-9))[:, None]
    return np.stack([middle - held / 2, middle + held / 2], axis=1)


def tucked(pairs, amount):
    amount = np.broadcast_to(np.asarray(amount, float), 2)
    if (amount < 0).any():
        raise ValueError("tuck takes a width of zero or more, or one for each edge")
    at = distance_along(pairs.mean(axis=1))
    ease = np.clip(at / (0.15 * at[-1]), 0, 1)
    ease = ease * ease * (3 - 2 * ease)
    away = unit(pairs - pairs.mean(axis=1, keepdims=True))
    return pairs + away * (ease[:, None] * amount)[..., None]


def squared(seat):
    c = np.linspace(-0.5, 0.5, seat.shape[1])
    along = unit(np.gradient(seat.mean(axis=1), axis=0))
    across = seat[:, -1] - seat[:, 0]
    slide = (across * along).sum(axis=1)
    most = 0.5 * np.linalg.norm(across - slide[:, None] * along, axis=1)
    slide = slide - np.clip(slide, -most, most)
    for _ in range(2):
        near = np.pad(slide, 1, mode="edge")
        slide = (near[:-2] + 2 * slide + near[2:]) / 4
    return seat - (slide[:, None] * c)[..., None] * along[:, None]


def stops(run, room, hard, count):
    room = (room[None] + 0.5 * np.abs(run[:, None] - run[None])).min(axis=1)
    load = np.concatenate([[0], np.cumsum(2 * np.diff(run) / (room[1:] + room[:-1]))])
    edges = [0, *hard, len(run) - 1]
    share = count / load[-1] if count else 1.0
    out, marks = [0.0], []
    for p, q in zip(edges[:-1], edges[1:]):
        n = max(1, round((load[q] - load[p]) * share))
        out += np.interp(np.linspace(load[p], load[q], n + 1)[1:], load, run).tolist()
        marks.append(len(out) - 1)
    return np.array(out), marks[:-1]


def shown_edges(pairs, moves, right, up):
    flat = np.stack([moves @ right, moves @ up], axis=3)
    along = unit(np.gradient(pairs, axis=0))
    away = unit(pairs - pairs.mean(axis=1, keepdims=True))
    away = unit(away - (away * along).sum(axis=2, keepdims=True) * along)
    most = 0.3 * np.linalg.norm(pairs[:, 1] - pairs[:, 0], axis=1)[:, None]
    beyond = np.clip((flat * away).sum(axis=3).max(axis=0), -most, most)
    for _ in range(4):
        near = np.pad(beyond, ((1, 1), (0, 0)), mode="edge")
        beyond = (near[:-2] + 2 * beyond + near[2:]) / 4
    return pairs - away * beyond[..., None]


def band(
    lines,
    host=None,
    view=None,
    *,
    thickness=0.004,
    lift=0.0,
    root=0.0,
    layer=0,
    crown=0.6,
    taper=0.0,
    across=None,
    segments=None,
    corners=35,
    flip=False,
    bulge=0.0,
    sweep=0.0,
    tilt=0.0,
    extend=0.0,
    depth=None,
    tuck=0.0,
):
    first, second = halves(np.asarray(lines[0], float)) if len(lines) == 1 else (np.asarray(line, float) for line in lines)
    if len(lines) > 1 and np.linalg.norm(first[0] - second[-1]) + np.linalg.norm(first[-1] - second[0]) < np.linalg.norm(first[0] - second[0]) + np.linalg.norm(first[-1] - second[-1]):
        second = second[::-1]
    root_depth = None
    if np.ndim(extend):
        aim = np.asarray(extend, float)
        if aim.shape != (3,) or not np.isfinite(aim).all():
            raise ValueError("extend takes a length, or the point [x, y, z] inside the hair where the lock is rooted")
        if first.shape[1] == 2:
            right, up, toward = VIEWS[view]
            aim, root_depth = np.array([aim @ right, aim @ up]), float(aim @ np.abs(toward))
            if isinstance(depth, list) and isinstance(depth[0], Heights):
                depth = [line.reaching(root_depth, aim[1]) for line in depth]
        first, second = from_root((first, second), aim)
        apart, length = np.linalg.norm((first[0] + second[0]) / 2 - aim), distance_along(first)[-1]
        in_reach(apart, length)
        drawn = len(first), len(second)
        first, second = rooted(first, second, aim)
        hidden = [(line, len(line) - count) for line, count in zip((first, second), drawn)]
    elif (gaps := [np.linalg.norm(first[k] - second[k]) for k in (0, -1)])[0] < 0.2 * gaps[1]:
        first, second = first[::-1], second[::-1]
    if not np.ndim(extend) and extend:
        ways = []
        for line in (first, second):
            far = line[min(int(np.searchsorted(distance_along(line), extend)), len(line) - 1)]
            ways.append(unit(line[0] - far))
        way = unit(ways[0] + ways[1])
        first, second = (np.vstack([line[0] + way * extend, line]) for line in (first, second))
    pairs, hard = ribbon(first, second, corners)
    flat = pairs.shape[2] == 2
    size = distance_along(pairs.mean(axis=1))[-1]
    wide = np.linalg.norm(pairs[:, 0] - pairs[:, 1], axis=1)
    most = wide.max()
    least = min(max(0.04 * most, 0.012 * size), 0.3 * most)
    pointed = [wide[k] < 0.2 * most for k in (0, -1)]
    pairs = tucked(whetted(blunted(pairs, least), pointed, least), tuck)
    if across is None:
        across = 2 if most < 0.01 else 4
    c = np.linspace(0, 1, across + 1)
    arch = np.sqrt(np.maximum(1 - (2 * c - 1) ** 2, 0))
    dome = (1 - crown) + crown * arch

    def spread(pairs):
        return pairs[:, :1] * (1 - c)[None, :, None] + pairs[:, 1:] * c[None, :, None]

    if flat:
        right, up, toward = VIEWS[view]

        def seated(grid):
            at = distance_along(pairs.mean(axis=1))
            at /= at[-1]
            if depth is None:
                seat = host.drape(view, grid)
            elif isinstance(depth, list) and isinstance(depth[0], Heights):
                sides = [depth[k](grid[:, k, 1]) for k in (0, -1)] if len(depth) == 2 else [depth[0](grid[:, across // 2, 1])] * 2
                seat = right * grid[..., :1] + up * grid[..., 1:] + np.abs(toward) * (sides[0][:, None] * (1 - c) + sides[1][:, None] * c)[..., None]
            else:
                seat = right * grid[..., :1] + up * grid[..., 1:] + np.abs(toward) * table(depth, at, "depth")[:, None, None]
            if root_depth is not None:
                fade = [unseen(line, count, grid[:, k]) for k, (line, count) in zip((0, -1), hidden)]
                drop = root_depth - (seat[0] @ np.abs(toward)).mean()
                in_reach(np.hypot(apart, drop), length)
                seat = seat + np.abs(toward) * (drop * (fade[0][:, None] * (1 - c) + fade[1][:, None] * c))[..., None]
            wide = np.linalg.norm(grid[:, -1] - grid[:, 0], axis=1)
            level = 1 - np.clip((wide - least) / (3 * least), 0, 1)
            away = (seat - seat[:, across // 2 : across // 2 + 1]) @ toward
            seat = seat - toward * (away * level[:, None])[..., None]
            lean = table(tilt, at, "tilt") * np.clip(wide / most, 0, 1)
            return seat + toward * (table(sweep, at, "sweep")[:, None] - lean[:, None] * (c - 0.5))[..., None]

        seat = seated(spread(pairs))
        edges = [np.column_stack([seat[:, k], pairs[:, k]]) for k in (0, -1)]
        cuts = [0, *hard, len(pairs) - 1]
        pieces = [[edge[p : q + 1] for edge in edges] for p, q in zip(cuts[:-1], cuts[1:])]
        pairs = whetted(blunted(joined(pieces, [len(a) for a, _ in pieces], 3)[0][..., 3:], least), pointed, least)
        grid = spread(pairs)
        seat = squared(seated(grid))
    else:
        seat = grid = spread(pairs)
    run = distance_along(seat[:, across // 2])
    at = run / run[-1]
    normal = np.cross(np.gradient(seat, run, axis=0), np.gradient(seat, axis=1))
    outward = toward if flat else seat * [1, 1, 0]
    if flat and depth is None:
        outward = host.settle(seat[::6])[1].repeat(6, axis=0)[: len(seat)]
    normal = unit(normal * (np.sign((unit(normal) * outward).sum()) or 1) * (-1 if flip else 1))
    for _ in range(6):
        near = np.pad(normal, ((1, 1), (1, 1), (0, 0)), mode="edge")
        normal = unit(2 * normal + near[:-2, 1:-1] + near[2:, 1:-1] + near[1:-1, :-2] + near[1:-1, 2:])
    wide = np.linalg.norm(seat[:, 0] - seat[:, -1], axis=1)
    tips = (at < 0.5) & pointed[0] | (at >= 0.5) & pointed[1]
    slim = np.where(tips, np.clip(wide / wide.max(), 0, 1) ** 0.7, 1.0) * (1 - taper * at)
    high = np.minimum(table(thickness, at, "thickness") * slim, 0.6 * wide)
    lifted = table(lift, at, "lift") + layer * 0.0024
    sunk = np.clip(1 - at / np.clip(1.6 * (root + high[0]) / run[-1], 0.08, 0.25), 0, 1) if root else np.zeros(len(at))
    sunk = sunk * sunk * (3 - 2 * sunk)
    below = unit((normal * sunk[:, None, None]).sum(axis=(0, 1))) * ((root + lifted + high) * sunk)[:, None, None]
    if flat:
        rims = [normal[:, [0, -1]] * (lifted + share * high * (1 - crown))[:, None, None] - below for share in (1, -0.45)]
        moved = spread(shown_edges(pairs, np.stack(rims), right, up)) - grid
        seat = seat + right * moved[..., :1] + up * moved[..., 1:]
        high = np.minimum(high, 0.6 * np.linalg.norm(seat[:, 0] - seat[:, -1], axis=1))
    seat = seat + normal * (table(bulge, at, "bulge")[:, None] * arch)[..., None] - below
    outer = seat + normal * (lifted[:, None] + high[:, None] * dome)[..., None]
    inner = seat + normal * (lifted[:, None] - 0.45 * high[:, None] * dome)[..., None]
    middle = seat[:, across // 2]
    turned = np.linalg.norm(np.diff(unit(np.gradient(middle, run, axis=0)), axis=0), axis=1) / np.diff(run)
    bent = np.convolve(np.pad(np.append(turned, turned[-1]), 2, mode="edge"), np.full(5, 0.2), mode="valid")
    cells = np.linalg.norm(np.diff(outer, axis=1), axis=2).min(axis=1)
    room = np.minimum(max(0.009, size / 24), 7 * cells)
    room = np.minimum(room, np.maximum(0.4 / np.maximum(bent, 1e-6), 0.002))
    where, hard = stops(run, room, hard, segments)
    outer, inner = (np.stack([[np.interp(where, run, side[:, j, i]) for i in range(3)] for j in range(across + 1)], axis=0).transpose(2, 0, 1) for side in (outer, inner))
    if (np.cross(np.gradient(outer, axis=0), np.gradient(outer, axis=1)) * (outer - inner)).sum() < 0:
        outer, inner = outer[:, ::-1], inner[:, ::-1]
    cage = slab(outer, inner)
    count = len(outer) * (across + 1)
    share = where / run[-1]
    drawn = np.where((share < 0.5) & pointed[0] | (share >= 0.5) & pointed[1], np.clip(np.interp(where, run, wide / wide.max()) / 0.35, 0.3, 1), 1.0)
    cage.ink = np.tile(drawn.repeat(across + 1), 2).round(3).tolist()
    for i in hard:
        rung = np.arange(across + 1) + i * (across + 1)
        cage.sharp += [(int(p), int(q)) for p, q in zip(rung[:-1], rung[1:])]
        cage.sharp += [(int(k), int(k) + count) for k in rung[[0, -1]]]
    return cage


def two_views(front, side, root=None):
    front, side = ([np.asarray(line, float) for line in lines] for lines in (front, side))
    pointed = False
    if len(front) == 2:
        front, side = (from_root(lines, None if root is None else np.asarray(root, float)[[k, 2]]) for k, lines in enumerate((front, side)))
        pointed = all(np.linalg.norm(a[-1] - b[-1]) < 0.35 * np.linalg.norm(a[0] - b[0]) for a, b in (front, side))
    return [paired(a, b, pointed) for a, b in zip(front, side)]


def from_root(lines, root=None):
    a, b = lines
    if np.linalg.norm(a[0] - b[-1]) + np.linalg.norm(a[-1] - b[0]) < np.linalg.norm(a[0] - b[0]) + np.linalg.norm(a[-1] - b[-1]):
        b = b[::-1]
    if root is None:
        away = [-np.linalg.norm(a[k] - b[k]) for k in (0, -1)]
    else:
        away = [np.linalg.norm((a[k] + b[k]) / 2 - root) for k in (0, -1)]
    return (a, b) if away[0] <= away[1] else (a[::-1], b[::-1])


def paired(front, side, pointed, count=60):
    lines = front, side
    even = level(front) and level(side)
    ways = [np.sign(line[-1, 1] - line[0, 1]) for line in lines]
    if even and pointed and ways[0] == ways[1]:
        shared = max(line[0, 1] * ways[0] for line in lines)
        if min(line[-1, 1] * ways[0] for line in lines) <= shared:
            raise ValueError("The two views of the lock share no height")
        share = [(line[:, 1] * ways[0] - shared) / (line[-1, 1] * ways[0] - shared) for line in lines]
        at = np.linspace(min(s[0] for s in share), 1, count)
        across, heights = [], []
        for line, s in zip(lines, share):
            lead = (np.interp(s[0] + 0.12, s, line[:, 0]) - line[0, 0]) / 0.12
            before = at < s[0] - 1e-9
            across.append(np.where(before, line[0, 0] + lead * (at - s[0]), np.interp(at, s, line[:, 0])))
            heights.append(np.where(before, np.nan, np.interp(at, s, line[:, 1])))
        return np.column_stack([*across, np.nanmean(heights, axis=0)])
    if even:
        side = side[::-1] if ways[0] != ways[1] else side
        share = [np.abs(line[:, 1] - line[0, 1]) / abs(line[-1, 1] - line[0, 1]) for line in (front, side)]
    else:
        share = [distance_along(line) / distance_along(line)[-1] for line in (front, side)]
    at = np.linspace(0, 1, count)
    a, b = (np.stack([np.interp(at, s, line[:, i]) for i in range(2)], axis=1) for s, line in zip(share, (front, side)))
    return np.column_stack([a[:, 0], b[:, 0], (a[:, 1] + b[:, 1]) / 2])


def outline_of(outline, angle):
    line = np.asarray(outline, float)
    if np.allclose(line[0], line[-1]):
        line = line[:-1]
    if len(line) < 3:
        raise ValueError("A plate outline needs at least three points")
    area = (line[:, 0] * np.roll(line[:, 1], -1) - line[:, 1] * np.roll(line[:, 0], -1)).sum() / 2
    line = line if area > 0 else line[::-1]
    marks = corner_marks(line, True, angle)
    first = marks[0] if marks else 0
    line = np.roll(line, -first, axis=0)
    return np.vstack([line, line[:1]]), [m - first for m in marks], abs(area)


def along(line, start, stop, count):
    run = distance_along(line)
    low, high = np.interp([start, stop], np.arange(len(line)), run)
    if stop <= start:
        line, run, high = np.vstack([line, line[1:]]), np.append(run, run[1:] + run[-1]), high + run[-1]
    at = np.linspace(low, high, count + 1)
    return np.stack([np.interp(at, run, line[:, i]) for i in range(2)], axis=1)


def sampled(line, marks, counts):
    stops = [*(marks or [0]), len(line) - 1]
    ring = np.concatenate([along(line, a, b, n)[:-1] for a, b, n in zip(stops[:-1], stops[1:], counts)])
    hard = np.zeros(len(ring), dtype=bool)
    if marks:
        hard[np.cumsum([0, *counts])[:-1]] = True
    return ring, hard


def grid_on(ids, across, first, turn):
    count, start = len(ids), int(max(ids)) + 1 if first is None else first
    deep = count // 2 - across
    rim = np.roll(ids, -turn)
    grid = np.empty((deep + 1, across + 1), int)
    grid[0] = rim[: across + 1]
    grid[:, across] = rim[across : across + deep + 1]
    grid[deep] = rim[across + deep : 2 * across + deep + 1][::-1]
    grid[1:, 0] = rim[2 * across + deep :][::-1]
    grid[1:-1, 1:-1] = start + np.arange((across - 1) * (deep - 1)).reshape(deep - 1, across - 1)
    return quads_of(grid), start + (across - 1) * (deep - 1)


def quads_of(grid):
    rows, columns = grid.shape[0] - 1, grid.shape[1] - 1
    return [(int(grid[i, j]), int(grid[i, j + 1]), int(grid[i + 1, j + 1]), int(grid[i + 1, j])) for i in range(rows) for j in range(columns)]


def rest(ring, faces, total):
    count = len(ring)
    edges = np.array(sorted({tuple(sorted(e)) for f in faces for e in zip(f, f[1:] + f[:1])}))
    matrix = np.zeros((total, total))
    matrix[edges[:, 0], edges[:, 1]] = matrix[edges[:, 1], edges[:, 0]] = -1
    matrix[np.arange(total), np.arange(total)] = -matrix.sum(axis=1)
    if total == count:
        return ring, np.zeros(count)
    inner = np.linalg.solve(matrix[count:, count:], np.column_stack([-matrix[count:, :count] @ ring, np.ones(total - count)]))
    return np.vstack([ring, inner[:, :2]]), np.append(np.zeros(count), inner[:, 2] / inner[:, 2].max())


def grade(points, faces):
    corners = points[np.array(faces)]
    edge = np.roll(corners, -1, axis=1) - corners
    back = -np.roll(edge, 1, axis=1)
    if points.shape[1] == 2:
        bend = np.degrees(np.arctan2(edge[..., 0] * back[..., 1] - edge[..., 1] * back[..., 0], (edge * back).sum(axis=2)))
    else:
        bend = np.degrees(np.arccos(np.clip((unit(edge) * unit(back)).sum(axis=2), -1, 1)))
    size = np.linalg.norm(edge, axis=2)
    pair = np.stack([size[:, 0] + size[:, 2], size[:, 1] + size[:, 3]], axis=1)
    long = float((pair.max(axis=1) / np.maximum(pair.min(axis=1), 1e-12)).max())
    worst = float(np.minimum(bend, 180 - bend).min())
    return worst, 90 - worst + 9 * np.log2(long) + 0.1 * len(faces)


def patches(line, marks, spacing):
    stops = [*(marks or [0]), len(line) - 1]
    run = distance_along(line)
    lengths = np.diff(run[stops])
    counts = np.maximum(1, np.round(lengths / spacing)).astype(int)
    while counts.sum() < 8 or counts.sum() % 2:
        counts[np.argmax(lengths / counts)] += 1
    ring, hard = sampled(line, marks, counts)
    count = len(ring)
    step = unit(np.roll(ring, -1, axis=0) - ring)
    before = np.roll(step, 1, axis=0)
    turn = np.arctan2(before[:, 0] * step[:, 1] - before[:, 1] * step[:, 0], (before * step).sum(axis=1))
    options = []
    for a in range(1, count // 2):
        for k in range(count // 2):
            picks = [k, k + a, k + count // 2, (k + count // 2 + a) % count]
            options.append((float(np.minimum(turn[picks], 1.8).sum()) + 0.3 * min(a, count // 2 - a) / (count // 2), a, k))
    options = [(a, k) for _, a, k in sorted(options, reverse=True)[:12]]
    for a, k in options:
        faces, total = grid_on(np.arange(count), a, count, k)
        yield ring, hard, faces, total
    if count >= 12:
        inner = count + np.arange(count)
        layer = [(i, (i + 1) % count, count + (i + 1) % count, count + i) for i in range(count)]
        for a, k in options + [(count // 4, k) for k in range(0, count // 2, max(count // 16, 1))]:
            faces, total = grid_on(inner, a, 2 * count, k)
            yield ring, hard, layer + faces, total


def star(line, marks, spacing):
    count = len(marks)
    if count not in (3, 5):
        return
    run = distance_along(line)
    lengths = np.diff(run[[*marks, len(line) - 1]]) / spacing
    share = np.zeros((count, count))
    for i in range(count):
        share[i, i - 1] = share[i, (i + 1) % count] = 1
    spokes = np.maximum(1, np.round(np.linalg.lstsq(share, lengths, rcond=None)[0])).astype(int)
    counts = [int(spokes[i - 1] + spokes[(i + 1) % count]) for i in range(count)]
    ring, hard = sampled(line, marks, counts)
    size, middle = len(ring), len(ring)
    start = np.cumsum([0, *counts])
    total = size + 1
    arms = []
    for j in range(count):
        arms.append([int(start[j] + spokes[j - 1]), *range(total, total + spokes[j] - 1), middle])
        total += spokes[j] - 1
    faces = []
    for j in range(count):
        deep, wide = spokes[j], spokes[j - 1]
        grid = np.empty((deep + 1, wide + 1), int)
        grid[0] = start[j] + np.arange(wide + 1)
        grid[:, 0] = (start[j] - np.arange(deep + 1)) % size
        grid[:, wide], grid[deep] = arms[j], arms[j - 1]
        inside = (deep - 1) * (wide - 1)
        grid[1:-1, 1:-1] = total + np.arange(inside).reshape(deep - 1, wide - 1)
        total += inside
        faces += quads_of(grid)
    yield ring, hard, faces, total


def ladder(line, marks, area, spacing, seated=None):
    body = line[:-1]
    far = np.linalg.norm(body[:, None] - body, axis=2)
    ends = np.unravel_index(int(far.argmax()), far.shape)
    run = distance_along(line)
    if run[-1] ** 2 < 22 * area:
        return
    reach = 2.4 * area / run[-1]
    around = lambda a, b: min((a - b) % run[-1], (b - a) % run[-1])
    gates = []
    for end in ends:
        near = [m for m in marks if around(run[m], run[end]) < reach]
        near = sorted(near, key=lambda m: (run[m] - run[end] + run[-1] / 2) % run[-1])
        gates.append((run[near[0]], run[near[-1]], True) if len(near) > 1 else (run[end], run[end], False))
    (a_in, a_out, a_flat), (b_in, b_out, b_flat) = gates
    twice, laps = np.vstack([line, line[1:]]), np.append(run, run[1:] + run[-1])
    at = lambda s: np.stack([np.interp(np.mod(s, run[-1]), laps, twice[:, i]) for i in range(2)], axis=-1)
    up, down = (b_in - a_out) % run[-1], (a_in - b_out) % run[-1]
    fine = np.linspace(0, 1, 400)
    wide = np.linalg.norm(at(a_out + up * fine) - at(a_in - down * fine), axis=1)
    least = min(0.14 * wide.max(), 0.3 * spacing)
    across = max(2, int(round(np.percentile(wide, 80) / spacing)))
    cells = max(2, int(np.ceil((up + down) / 2 / max(spacing, 0.25 * wide.max() / across))))
    middle = (at(a_out + up * fine) + at(a_in - down * fine)) / 2
    long = np.gradient(distance_along(seated(middle) if seated else middle))
    share = np.append(0, np.cumsum(((long / np.clip(wide / wide.max(), 0.35, 1))[1:])))
    room = 7 * np.maximum(wide, 0.3 * wide.max()) / across
    cells = max(cells, int(np.ceil((long / room).sum())))
    t = np.interp(np.linspace(0, 1, cells + 1), share / share[-1], fine)

    def kept(start, length, way):
        spots, free = t.copy(), set(range(1, cells))
        turns = sorted(way * (run[m] - start) % run[-1] / length for m in marks)
        pins = {0: t[0], cells: t[-1]}
        for turned in (v for v in turns if t[0] + 1e-6 < v < t[-1] - 1e-6 and free):
            k = min(free, key=lambda i: abs(spots[i] - turned))
            pins[k] = turned
            free -= set(range(k + 1))
        keys = sorted(pins)
        return np.interp(spots, spots[keys], [pins[k] for k in keys])

    first, second = at(a_out + up * kept(a_out, up, 1)), at(a_in - down * kept(a_in, down, -1))
    middle = (first + second) / 2
    way = unit(np.gradient(middle, axis=0))
    aside = np.stack([-way[:, 1], way[:, 0]], axis=1)
    aside *= np.sign(((first - second) * aside).sum())
    step = np.linalg.norm(np.diff(middle, axis=0), axis=1)
    floor = np.clip(across * np.maximum(np.append(step, 0), np.append(0, step)) / 9, least, 0.3 * wide.max())
    slim = np.linalg.norm(first - second, axis=1) < floor
    first[slim], second[slim] = (middle[slim] + side * floor[slim, None] / 2 * aside[slim] for side in (1, -1))
    c = np.linspace(0, 1, across + 1)[None, :, None]
    grid = first[:, None] * (1 - c) + second[:, None] * c
    for row, flat, (start, stop) in ((0, a_flat, (a_in, a_out)), (-1, b_flat, (b_out, b_in))):
        if flat and not slim[row]:
            length = (start - stop) % run[-1] if row else (stop - start) % run[-1]
            sign = 1 if row else -1
            grid[row] = at((b_in if row else a_out) + sign * length * c[0, :, 0])
    order = [(k, 0) for k in range(cells)] + [(cells, j) for j in range(across)]
    order += [(k, across) for k in range(cells, 0, -1)] + [(0, j) for j in range(across, 0, -1)]
    ids = -np.ones((cells + 1, across + 1), int)
    for number, spot in enumerate(order):
        ids[spot] = number
    ids[1:-1, 1:-1] = len(order) + np.arange((cells - 1) * (across - 1)).reshape(cells - 1, across - 1)
    points = np.empty((ids.size, 2))
    points[ids.ravel()] = grid.reshape(-1, 2)
    faces = [f[::-1] for f in quads_of(ids)]
    hard = np.zeros(len(order), dtype=bool)
    hard[[ids[0, 0], ids[0, -1], ids[-1, 0], ids[-1, -1]]] = True
    _, swell = rest(points[: len(order)], faces, len(points))
    yield points, faces, swell, len(order), hard


def filled(line, marks, area, spacing, seated, most=16):
    tried = []
    for source in (patches(line, marks, spacing), star(line, marks, spacing)):
        for ring, hard, faces, total in source:
            points, swell = rest(ring, faces, total)
            tried.append((points, faces, swell, len(ring), hard))
    tried += list(ladder(line, marks, area, spacing, seated))
    graded = sorted(((*grade(points, faces), n) for n, (points, faces, *_) in enumerate(tried)), key=fair)
    if seated:
        graded = sorted(((*grade(seated(tried[n][0]), tried[n][1]), n) for worst, _, n in graded[:most] if worst > 1), key=fair) or graded
    worst, cost, best = graded[0]
    return worst, cost, tried[best]


def fair(row):
    return row[0] <= 22, row[1]


def fill(outline, spacing, angle, seated=None):
    line, marks, area = outline_of(outline, angle)
    found = []
    for share in (1, 0.85, 1.2, 0.7, 1.45, 0.55):
        found.append(filled(line, marks, area, spacing * share, seated))
        if found[-1][0] > 22:
            break
    worst, _, best = min(found, key=lambda row: (row[0] <= 22, -row[0]))
    if worst <= 1:
        raise ValueError("The outline folds when filled with quads. Split it into two plates, or draw a thin stroke as one open line and lay a strip along it")
    return best


def expanded(outline, amount):
    p = np.asarray(outline, float)
    p = p[:-1] if np.allclose(p[0], p[-1]) else p
    way = unit(np.roll(p, -1, axis=0) - p)
    out = np.stack([way[:, 1], -way[:, 0]], axis=1)
    x, y = p.T
    out *= np.sign((x * np.roll(y, -1) - y * np.roll(x, -1)).sum())
    corner = unit(out + np.roll(out, 1, axis=0))
    return p + corner * (amount / np.maximum((corner * out).sum(axis=1), 0.5))[:, None]


def plate(
    host,
    outline,
    view,
    *,
    thickness,
    spacing=None,
    offset=0.0,
    sink=None,
    crown=0.3,
    corners=30,
):
    right, up, toward = VIEWS[view]
    if spacing is None:
        spacing = float(np.clip(distance_along(np.vstack([outline, outline[:1]]))[-1] / 20, 0.001, 0.01))
    points, faces, swell, rim, hard = fill(outline, spacing, corners, lambda spots: host.cast(view, spots))
    seat, normal = host.settle(host.cast(view, points))
    normal = unit(normal + 0.35 * normal[:rim].mean(axis=0))
    height = thickness * ((1 - crown) + crown * np.sqrt(swell))
    deep = max(0.35 * thickness, 0.12 * spacing - thickness) if sink is None else sink
    base = seat + toward * (offset / np.maximum(normal @ toward, 0.4))[:, None]
    outer, inner = base + normal * height[:, None], base - normal * deep
    if np.cross(right, up) @ toward < 0:
        faces = [f[::-1] for f in faces]
    count = len(outer)
    cage = Cage(np.vstack([outer, inner]), [], [])
    flat = points * (1 if np.cross(right, up) @ toward > 0 else np.array([-1, 1]))
    for f in faces:
        cage.faces.append(f)
        cage.uvs.append(flat[list(f)])
    cage.islands.append(range(len(faces)))
    for f in faces:
        cage.faces.append(tuple(i + count for i in f[::-1]))
        cage.uvs.append(flat[list(f[::-1])] * [-1, 1])
    cage.islands.append(range(len(faces), 2 * len(faces)))
    order = np.arange(rim)
    order = order if np.cross(right, up) @ toward > 0 else order[::-1]
    run = distance_along(outer[np.append(order, order[0])])
    tall = float(thickness + deep)
    for k in range(rim):
        a, b = int(order[k]), int(order[(k + 1) % rim])
        cage.faces.append((b, a, a + count, b + count))
        cage.uvs.append(np.array([[run[k + 1], tall], [run[k], tall], [run[k], 0], [run[k + 1], 0]]))
        cage.sharp += [(a, b), (a + count, b + count)]
    cage.islands.append(range(2 * len(faces), len(cage.faces)))
    cage.sharp += [(int(k), int(k) + count) for k in np.flatnonzero(hard)]
    return cage


def disc(center, radius, points=16):
    angle = 2 * np.pi * np.arange(points) / points
    radius = np.broadcast_to(np.asarray(radius, float), 2)
    return np.asarray(center, float) + np.stack([np.cos(angle), np.sin(angle)], axis=1) * radius
