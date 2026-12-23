from dataclasses import dataclass, field

import numpy as np

UP = np.array([0.0, 0.0, 1.0])
BACK = np.array([0.0, 1.0, 0.0])
DOME_EDGE = np.radians(50)


@dataclass
class Cage:
    points: np.ndarray
    faces: list
    uvs: list
    islands: list = field(default_factory=list)
    sharp: list = field(default_factory=list)
    bare: list = field(default_factory=list)
    ink: list = field(default_factory=list, kw_only=True)
    rims: dict = field(default_factory=dict)
    firm: dict = field(default_factory=dict)
    grid: np.ndarray = field(default=None, kw_only=True)
    closed: bool = field(default=False, kw_only=True)
    marks: dict = field(default=None, kw_only=True)


def ordered(table, width, label="table"):
    if not len(table) or any(len(row) != width for row in table):
        raise ValueError(f"{label}: expected rows of {width} numbers")
    rows = np.asarray(table, dtype=float)
    if not np.isfinite(rows).all():
        raise ValueError(f"{label}: found a missing or non-finite number")
    rows = rows[np.argsort(rows[:, 0], kind="stable")]
    if (np.diff(rows[:, 0]) <= 0).any():
        raise ValueError(f"{label}: two rows share one station")
    return rows


def bends_of(x, flat):
    h = np.diff(x)
    bend = np.zeros_like(flat)
    if len(x) > 2:
        system = np.diag(2 * (h[:-1] + h[1:])) + np.diag(h[1:-1], 1) + np.diag(h[1:-1], -1)
        slope = np.diff(flat, axis=0) / h[:, None]
        bend[1:-1] = np.linalg.solve(system, 6 * np.diff(slope, axis=0))
    return bend


def spline(knots, values, at, bend=None):
    x, y = np.asarray(knots, float), np.asarray(values, float)
    t = np.atleast_1d(np.asarray(at, float))
    n = len(x)
    flat = y.reshape(n, -1)
    h = np.diff(x)
    bend = bends_of(x, flat) if bend is None else bend
    k = np.clip(np.searchsorted(x, t, side="right") - 1, 0, n - 2)
    w = h[k][:, None]
    a, b = (x[k + 1] - t)[:, None] / w, (t - x[k])[:, None] / w
    out = a * flat[k] + b * flat[k + 1] + ((a**3 - a) * bend[k] + (b**3 - b) * bend[k + 1]) * w * w / 6
    return out.reshape(len(t), *y.shape[1:])


def slopes_of(x):
    n, h = len(x), np.diff(x)
    secant = (np.eye(n)[1:] - np.eye(n)[:-1]) / h[:, None]
    out = np.vstack([secant[:1], np.zeros((n - 2, n)), secant[-1:]])
    out[1:-1] = (h[1:, None] * secant[:-1] + h[:-1, None] * secant[1:]) / (h[:-1] + h[1:])[:, None]
    return out


def nearby(x, slopes, at):
    k = np.clip(np.searchsorted(x, at, side="right") - 1, 0, len(x) - 2)
    w = (x[k + 1] - x[k])[:, None]
    u = (at - x[k])[:, None] / w
    out = u * (1 - u) ** 2 * w * slopes[k] + u * u * (u - 1) * w * slopes[k + 1]
    rows = np.arange(len(at))
    out[rows, k] += ((1 + 2 * u) * (1 - u) ** 2)[:, 0]
    out[rows, k + 1] += (u * u * (3 - 2 * u))[:, 0]
    return out


def flowing(values, stiff, held=()):
    y = np.asarray(values, float)
    bend = np.diff(np.eye(len(y)), 2, axis=0)
    weight = np.ones(len(y))
    weight[list(held)] = 1e6
    return np.linalg.solve(np.diag(weight) + stiff * bend.T @ bend, weight * y)


def monotone(knots, values, at):
    x, y = np.asarray(knots, float), np.asarray(values, float)
    t = np.clip(np.atleast_1d(np.asarray(at, float)), x[0], x[-1])
    n = len(x)
    if n == 1:
        return np.repeat(y, len(t), axis=0)
    flat = y.reshape(n, -1)
    h = np.diff(x)[:, None]
    slope = np.diff(flat, axis=0) / h
    tangent = np.zeros_like(flat)
    if n == 2:
        tangent[:] = slope[0]
    else:
        first, second = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
        same = slope[:-1] * slope[1:] > 0
        with np.errstate(divide="ignore", invalid="ignore"):
            mean = (first + second) / (first / slope[:-1] + second / slope[1:])
        tangent[1:-1] = np.where(same, mean, 0)
        for end, (i, j) in ((0, (0, 1)), (-1, (-1, -2))):
            value = ((2 * h[i] + h[j]) * slope[i] - h[i] * slope[j]) / (h[i] + h[j])
            value = np.where(np.sign(value) == np.sign(slope[i]), value, 0)
            steep = (np.sign(slope[i]) != np.sign(slope[j])) & (np.abs(value) > 3 * np.abs(slope[i]))
            tangent[end] = np.where(steep, 3 * slope[i], value)
    k = np.clip(np.searchsorted(x, t, side="right") - 1, 0, n - 2)
    u, w = ((t - x[k])[:, None] / h[k]), h[k]
    out = (
        (1 + 2 * u) * (1 - u) ** 2 * flat[k]
        + u * (1 - u) ** 2 * w * tangent[k]
        + u * u * (3 - 2 * u) * flat[k + 1]
        + u * u * (u - 1) * w * tangent[k + 1]
    )
    return out.reshape(len(t), *y.shape[1:])


def distance_along(points):
    steps = np.linalg.norm(np.diff(np.asarray(points, float), axis=0), axis=1)
    return np.concatenate([[0.0], np.cumsum(steps)])


def smooth_path(points, samples=512):
    p = np.asarray(points, float)
    if p.ndim != 2 or p.shape[1] != 3 or len(p) < 2 or not np.isfinite(p).all():
        raise ValueError("A path needs at least two XYZ points")
    s = distance_along(p)
    if (np.diff(s) <= 0).any():
        raise ValueError("A path repeats a point")
    fine = spline(s, p, np.linspace(0, s[-1], samples))
    return distance_along(fine), fine


def ring_stations(start, end, rings, joints=(), at=None):
    if at is not None:
        stations = np.unique(np.asarray(at, float))
        if len(stations) < 2:
            raise ValueError("Give at least two ring stations")
        return stations
    if rings < 2 or not end > start:
        raise ValueError("A part needs at least two rings and a positive length")
    groups = []
    for center, zone, count in sorted(map(tuple, joints)):
        if count < 2 or not zone > 0:
            raise ValueError("A joint needs a positive zone and at least two rings")
        rows = np.linspace(center - zone / 2, center + zone / 2, int(count))
        if rows[0] <= start or rows[-1] >= end or (groups and rows[0] <= groups[-1][-1]):
            raise ValueError(f"The joint zone at {center} overlaps an end or another joint")
        groups.append(rows)
    pieces, last = [], np.array([start])
    step = (end - start) / (rings - 1)
    for group in [*groups, np.array([end])]:
        count = max(1, round((group[0] - last[-1]) / step))
        pieces += [last, np.linspace(last[-1], group[0], count + 1)[1:-1]]
        last = group
    return np.concatenate([*pieces, last])


def evenly(stations, run_at, fixed):
    if fixed or len(stations) < 3:
        return stations
    dense = np.linspace(stations[0], stations[-1], 400)
    run = run_at(dense)
    return np.interp(np.linspace(0, run[-1], len(stations)), run, dense)


def keeping_shape(stations, rails, count, miss, even=0.6):
    n, length = len(stations), stations[-1] - stations[0]
    cost = np.full((n, n), np.inf)
    for i in range(n - 1):
        ahead, way = stations[i + 1 :] - stations[i], rails[i + 1 :] - rails[i]
        share = np.minimum(ahead[:, None] / ahead[None], 1)
        off = np.linalg.norm(way[:, None] - share[..., None, None] * way[None], axis=3).max(axis=2)
        off = np.where(ahead[:, None] <= ahead[None], off, 0).max(axis=0)
        pace = ahead * (count - 1) / length
        cost[i, i + 1 :] = np.where(pace < 0.25, np.inf, (off / miss) ** 2 + even * pace**2)
    best, back = cost[0], []
    for _ in range(count - 2):
        total = best[:, None] + cost
        back.append(total.argmin(axis=0))
        best = total.min(axis=0)
    chosen = [n - 1]
    for row in back[::-1]:
        chosen.append(int(row[chosen[-1]]))
    return stations[[0, *chosen[::-1]]]


def frames(tangents, depth):
    depth = np.asarray(depth, float)
    second = np.empty_like(tangents)
    guess = depth
    for i, tangent in enumerate(tangents):
        side = guess - tangent * (guess @ tangent)
        size = np.linalg.norm(side)
        if size < 0.05 * np.linalg.norm(guess):
            if i == 0:
                raise ValueError("The path runs along its depth direction. Set another depth vector")
            side, size = second[i - 1], 1.0
        second[i] = side / size
        guess = depth if abs(depth @ tangent) < 0.9 * np.linalg.norm(depth) else second[i]
    return np.cross(second, tangents), second


def turn(share, power, soft=0.0):
    curve = lambda x: 1 - np.maximum(1 - x**power, 0) ** (1 / power)
    if not soft:
        return curve(share)
    first = curve(soft / np.sqrt(1 + soft**2))
    return (curve(np.sqrt((share**2 + soft**2) / (1 + soft**2))) - first) / (1 - first)


def sections(front, side, power, stations, angle, twist=0.0):
    x = monotone(front[:, 0], front[:, 1:3], stations)
    y = monotone(side[:, 0], side[:, 1:3], stations)
    widest = monotone(side[:, 0], side[:, 3], stations)
    c, s = np.cos(angle).round(12)[None], np.sin(angle).round(12)[None]
    p = np.where(s < 0, monotone(power[:, 0], power[:, 1], stations)[:, None], monotone(power[:, 0], power[:, -1], stations)[:, None])
    half = np.maximum((x[:, 1] - x[:, 0]) / 2, 1e-9)[:, None]
    lower = np.maximum(widest - y[:, 0], 1e-9)[:, None]
    upper = np.maximum(y[:, 1] - widest, 1e-9)[:, None]
    deep = np.where(s > 0, upper, lower)
    a = np.sign(c) * np.abs(c) ** (2 / p)
    b = np.sign(s) * np.where(p < 2, 1 - turn(np.abs(a), p, 0.2), np.abs(s) ** (2 / p))
    a, b = half * a, deep * b
    twist = np.broadcast_to(np.radians(twist), len(stations))[:, None]
    a, b = a * np.cos(twist) - b * np.sin(twist), a * np.sin(twist) + b * np.cos(twist)
    return x.mean(axis=1)[:, None] + a, widest[:, None] + b


def full_ring(around):
    return np.pi / 2 + 2 * np.pi * np.arange(around) / around


def open_rings(x, y, gap, columns, back):
    if columns < 4 or columns % 2:
        raise ValueError("around must be even and at least four on an open part")
    side = -1 if back else 1
    pieces = []
    for a, b, (low, high) in zip(x, y, gap):
        first, last = (low, high) if back else (high, low)
        middle = len(a) // 2
        i = max(int(np.argmax(side * (a[:middle] - first) >= 0)), 1)
        j = len(a) - 1 - max(int(np.argmax(side * (last - a[:middle:-1]) >= 0)), 1)
        if side * (a[i] - first) < 0 or side * (last - a[j]) < 0:
            raise ValueError("The opening is wider than the part")
        line = np.stack([a, b], axis=1)
        w = np.clip((first - a[i - 1]) / (a[i] - a[i - 1] or 1), 0, 1)
        v = np.clip((last - a[j + 1]) / (a[j] - a[j + 1] or 1), 0, 1)
        line = np.vstack([line[i - 1] * (1 - w) + line[i] * w, line[i:j + 1], line[j + 1] * (1 - v) + line[j] * v])
        far = side * line[:, 0]
        ends = [0, int(np.argmax(far[: len(far) // 2])), int(np.argmax(side * line[:, 1])), 0, len(line) - 1]
        ends[3] = len(far) // 2 + int(np.argmin(far[len(far) // 2 :]))
        pieces.append((line, distance_along(line), ends))
    runs = np.array([np.diff(s[e]) for _, s, e in pieces]).mean(axis=0)
    front = min(max(1, round(columns / 2 * (runs[0] + runs[3]) / runs.sum())), columns // 2 - 1)
    counts = front, columns // 2 - front, columns // 2 - front, front
    out = []
    for line, s, e in pieces:
        at = np.concatenate([np.linspace(s[e[k]], s[e[k + 1]], n + 1)[:-1] for k, n in enumerate(counts)] + [[s[-1]]])
        out.append(np.stack([np.interp(at, s, line[:, i]) for i in range(2)], axis=1))
    out = np.array(out)
    return out[..., 0], out[..., 1]


def dome(stations, height, at_end, spacing):
    count = max(1, round(1.1 * height / spacing))
    angle = np.linspace(0, DOME_EDGE, count + 1)[1:]
    if at_end:
        base = stations[-1] - height
        rows = np.concatenate([stations[stations < base - 1e-9], [base], base + height * np.sin(angle)])
        return rows, np.concatenate([np.ones(len(rows) - count), np.cos(angle)])
    base = stations[0] + height
    rows = np.concatenate([(base - height * np.sin(angle))[::-1], [base], stations[stations > base + 1e-9]])
    return rows, np.concatenate([np.cos(angle)[::-1], np.ones(len(rows) - count)])


def grid_cap(count, pads, corner):
    faces = []
    rim = np.arange(count)
    for ring in range(1, pads + 1):
        inner = rim + count
        faces += [(int(a), int(b), int(c), int(d)) for a, b, c, d in zip(rim, np.roll(rim, -1), np.roll(inner, -1), inner)]
        rim = inner
    total = count * (pads + 1)
    across = count // 4
    down = count // 2 - across
    ids = np.empty((down + 1, across + 1), int)
    rim = np.roll(rim, -corner)
    ids[0] = rim[: across + 1]
    ids[:, across] = rim[across : across + down + 1]
    ids[down] = rim[across + down : 2 * across + down + 1][::-1]
    ids[1:, 0] = rim[2 * across + down :][::-1]
    inner = (across - 1) * (down - 1)
    ids[1:-1, 1:-1] = total + np.arange(inner).reshape(down - 1, across - 1)
    faces += [
        (int(ids[i, j]), int(ids[i, j + 1]), int(ids[i + 1, j + 1]), int(ids[i + 1, j]))
        for i in range(down)
        for j in range(across)
    ]
    return faces, total + inner


def relax(rim, faces, total):
    n = len(rim)
    if total == n:
        return np.asarray(rim, float)
    edges = np.array(sorted({tuple(sorted(e)) for f in faces for e in zip(f, f[1:] + f[:1])}))
    system = np.zeros((total, total))
    system[edges[:, 0], edges[:, 1]] = system[edges[:, 1], edges[:, 0]] = -1
    system[np.arange(total), np.arange(total)] = -system.sum(axis=1)
    inner = np.linalg.solve(system[n:, n:], -system[n:, :n] @ rim)
    return np.vstack([rim, inner])


def cap_corner(ring):
    n = len(ring)
    across = n // 4
    edge = np.roll(ring, -1, axis=0) - ring
    edge /= np.maximum(np.linalg.norm(edge, axis=1, keepdims=True), 1e-12)
    turn = 1 - (edge * np.roll(edge, 1, axis=0)).sum(axis=1)
    corners = np.array([0, across, n // 2, n // 2 + across])
    order = (np.arange(n) + across // 2) % n
    score = np.array([turn[(k + corners) % n].sum() for k in order])
    return int(order[np.argmax(np.round(score, 6))])


def add_cap(cage, ring, flip, axes):
    rim = np.asarray(ring)
    pads = 0 if len(rim) < 12 else 1 if len(rim) < 28 else 2
    faces, total = grid_cap(len(rim), pads, cap_corner(cage.points[rim]))
    points = relax(cage.points[rim], faces, total)
    ids = np.concatenate([rim, len(cage.points) + np.arange(total - len(rim))])
    cage.points = np.vstack([cage.points, points[len(rim) :]])
    middle = (points.max(axis=0) + points.min(axis=0)) / 2
    flat = (points - middle) @ np.stack(axes, axis=1)
    if flip:
        flat[:, 0] *= -1
    start = len(cage.faces)
    for f in faces:
        order = f[::-1] if flip else f
        cage.faces.append(tuple(int(ids[i]) for i in order))
        cage.uvs.append(flat[list(order)])
    cage.islands.append(range(start, len(cage.faces)))
    return ids[len(rim) :]


def raise_cap(cage, ring, inner, outward, height, shrink):
    rim = cage.points[ring]
    middle = (rim.max(axis=0) + rim.min(axis=0)) / 2
    spread = (rim - middle) - ((rim - middle) @ outward)[:, None] * outward
    first = spread[np.argmax(np.linalg.norm(spread, axis=1))]
    wide = np.linalg.norm(first)
    first = first / wide
    second = np.cross(outward, first)
    narrow = np.abs(spread @ second).max()
    away = cage.points[inner] - middle
    radius = np.hypot(away @ first / wide, away @ second / max(narrow, 1e-12)).clip(0, 1) * shrink
    cage.points[inner] += (height * (np.sqrt(1 - radius**2) - np.sqrt(1 - shrink**2)))[:, None] * outward


def envelope(line, low):
    at = np.linspace(line[:, 0].min(), line[:, 0].max(), 800)
    best = np.full(len(at), np.nan)
    pick = np.fmax if low else np.fmin
    for p, q in zip(line[:-1], line[1:]):
        first, last = (p, q) if p[0] <= q[0] else (q, p)
        own = (at >= first[0]) & (at <= last[0])
        best[own] = pick(best[own], np.interp(at[own], [first[0], last[0]], [first[1], last[1]]))
    return at, best


def cut_heights(grid, border, low):
    axis, line = border
    above = grid[..., 2] - np.interp(grid[..., axis], *envelope(np.asarray(line, float), low))
    above = above if low else -above[::-1]
    count = len(above)
    out = []
    for column in above.T:
        below = np.flatnonzero(column < 0)
        k = int(below[-1]) if len(below) else -1
        if k == count - 1:
            raise ValueError("The lower or upper line leaves nothing of the part")
        out.append(0.0 if k < 0 else k + column[k] / (column[k] - column[k + 1]))
    return np.array(out) if low else count - 1 - np.array(out)


def traced(solid, line, start, stop):
    line = np.asarray(line, float)
    way = np.sign(solid[0, stop, 1] - solid[0, start, 1])
    line = line if (line[-1, 0] - line[0, 0]) * way > 0 else line[::-1]
    run = distance_along(line)
    at = np.linspace(0, run[-1], 600)
    across, up = (np.interp(at, run, line[:, k]) for k in (0, 1))
    rows = np.interp(up, solid[:, 0, 2], np.arange(len(solid)))
    below = np.minimum(rows.astype(int), len(solid) - 2)
    share = (rows - below)[:, None]
    seen = way * ((1 - share) * solid[below, start : stop + 1, 1] + share * solid[below + 1, start : stop + 1, 1])
    columns = start + np.array([np.interp(way * value, row, np.arange(len(row))) for value, row in zip(across, seen)])
    return np.concatenate([[start], columns, [stop]]), np.concatenate([rows[:1], rows, rows[-1:]])


def bends(line, reach, least=40.0):
    run = distance_along(line)
    here, ahead, behind = (np.stack([np.interp(np.clip(run + step, 0, run[-1]), run, line[:, k]) for k in range(line.shape[1])], axis=1) for step in (0, reach, -reach))
    first, second = here - behind, ahead - here
    size = np.linalg.norm(first, axis=1) * np.linalg.norm(second, axis=1)
    turned = np.degrees(np.arccos(np.clip((first * second).sum(axis=1) / np.maximum(size, 1e-18), -1, 1)))
    turned[(run < 1.5 * reach) | (run > run[-1] - 1.5 * reach)] = 0
    found = []
    for k in np.argsort(-turned, kind="stable"):
        if turned[k] < least:
            break
        if all(abs(run[k] - run[other]) > 2 * reach for other in found):
            found.append(int(k))
    return sorted(found)


def turning(line, reach):
    run = distance_along(line)
    ahead, behind = (np.stack([np.interp(np.clip(run + step, 0, run[-1]), run, line[:, k]) for k in range(line.shape[1])], axis=1) for step in (reach / 2, -reach / 2))
    way = (ahead - behind) / np.maximum(np.linalg.norm(ahead - behind, axis=1, keepdims=True), 1e-18)
    return np.append(0, np.arccos(np.clip((way[1:] * way[:-1]).sum(axis=1), -1, 1)))


def spaced(solid, heights, angle, around, border):
    wide, half = len(angle) - 1, around // 2
    out = []
    for start in (0, wide // 2):
        stop = start + wide // 2
        columns, rows = traced(solid, border[1], start, stop) if border[0] else (np.arange(start, stop + 1.0), heights[start : stop + 1])
        rim = between(solid, rows[None], columns[None])[0]
        run = distance_along(rim)
        keep = np.append(True, np.diff(run) > 0)
        rim, run, own, rows = rim[keep], run[keep], np.interp(columns, np.arange(wide + 1), angle)[keep], rows[keep]
        turned = np.cumsum(turning(rim, run[-1] / half / 2))
        ahead, bent = np.maximum.accumulate(own) - own[0], 0.25 * min(1, turned[-1] / np.pi)
        load = (0.7 - bent) * run / run[-1] + 0.3 * ahead / ahead[-1] + bent * turned / max(turned[-1], 1e-9)
        even = np.interp(np.linspace(0, 1, half + 1), load, run)
        place = np.interp(run, even, np.arange(half + 1.0))
        marks = {0: 0.0, half: float(half)}
        for k in bends(rim, run[-1] / half / 2):
            marks.setdefault(int(round(place[k])), place[k])
        pins = sorted(marks)
        at = np.interp(np.interp(np.arange(half), pins, [marks[pin] for pin in pins]), np.arange(half + 1.0), even)
        out.append([np.interp(at, run, own), np.interp(at, run, rows)])
    return np.concatenate(out, axis=1)


def unfolded(grid, period):
    rows, columns = grid.shape[1:]
    flat = np.concatenate([grid, grid[:, :, :1] + np.array([period, 0])[:, None, None]], axis=2)
    spots = np.stack([*flat, np.zeros(flat.shape[1:])], axis=2).reshape(-1, 3)
    ids = np.arange(len(spots)).reshape(rows, columns + 1)
    faces = np.stack([ids[:-1, :-1], ids[:-1, 1:], ids[1:, 1:], ids[1:, :-1]], axis=2).reshape(-1, 4)
    return ease(spots, faces).reshape(rows, columns + 1, 3)[:, :-1, :2].transpose(2, 0, 1)


def woven(across, up, period, rounds=400):
    grid = np.stack([across, up])
    lap = np.array([period, 0])[:, None]
    for _ in range(rounds):
        east, west = np.roll(grid, -1, axis=2), np.roll(grid, 1, axis=2)
        east[:, :, -1] += lap
        west[:, :, 0] -= lap
        over, rise = (east - west)[:, 1:-1] / 2, (grid[:, 2:] - grid[:, :-2]) / 2
        a, b, c = (rise**2).sum(axis=0), (over * rise).sum(axis=0), (over**2).sum(axis=0)
        cross = east[:, 2:] - west[:, 2:] - east[:, :-2] + west[:, :-2]
        fresh = (a * (east + west)[:, 1:-1] + c * (grid[:, 2:] + grid[:, :-2]) - b * cross / 2) / np.maximum(2 * (a + c), 1e-18)
        moved = np.abs(fresh - grid[:, 1:-1]).max()
        grid[:, 1:-1] = fresh
        if moved < 1e-5 * period:
            break
    return grid


def between(solid, row, column):
    i, j = (np.clip(np.floor(v).astype(int), 0, n - 2) for v, n in zip((row, column), solid.shape))
    a, b = (row - i)[..., None], (column - j)[..., None]
    return (1 - a) * ((1 - b) * solid[i, j] + b * solid[i, j + 1]) + a * ((1 - b) * solid[i + 1, j] + b * solid[i + 1, j + 1])


def heights(rings, levels, spots):
    middle = (rings.max(axis=1) + rings.min(axis=1)) / 2
    out = []
    for spot in spots:
        away = spot - middle
        reach = rings - middle[:, None]
        turn = np.arctan2(reach[..., 1], reach[..., 0])
        own = np.arctan2(away[:, 1], away[:, 0])
        near = np.abs((turn - own[:, None] + np.pi) % (2 * np.pi) - np.pi).argsort(axis=1)[:, :2]
        pick = np.arange(len(levels))[:, None]
        gap = np.abs((turn[pick, near] - own[:, None] + np.pi) % (2 * np.pi) - np.pi)
        radius = np.linalg.norm(reach[pick, near], axis=2)
        edge = (radius * gap[:, ::-1]).sum(axis=1) / np.maximum(gap.sum(axis=1), 1e-12)
        over = np.linalg.norm(away, axis=1) - edge
        k = int(np.argmax(over > 0)) if (over > 0).any() else len(levels) - 1
        out.append(levels[0] if not k else levels[k - 1] + (levels[k] - levels[k - 1]) * np.clip(-over[k - 1] / max(over[k] - over[k - 1], 1e-12), 0, 1))
    return np.array(out)


def shelled(cage, thickness):
    count = len(cage.points)
    corners = np.asarray(cage.faces)
    p = cage.points[corners]
    normal = np.zeros_like(cage.points)
    flat = np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1])
    for i in range(4):
        np.add.at(normal, corners[:, i], flat)
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
    out = Cage(
        np.vstack([cage.points, cage.points - normal * thickness]), list(cage.faces), list(cage.uvs), list(cage.islands), list(cage.sharp),
        grid=cage.grid, closed=cage.closed,
    )
    for island in cage.islands:
        start = len(out.faces)
        for f in island:
            out.faces.append(tuple(i + count for i in cage.faces[f][::-1]))
            out.uvs.append(cage.uvs[f][::-1] * [-1, 1])
        out.islands.append(range(start, len(out.faces)))
    out.sharp += [(a + count, b + count) for a, b in cage.sharp]
    used = {}
    for f in cage.faces:
        for a, b in zip(f, f[1:] + f[:1]):
            used[a, b] = used.get((a, b), 0) + 1
    after = {b: a for a, b in used if (b, a) not in used}
    while after:
        first = next(iter(after))
        loop = [first]
        while loop[-1] in after:
            loop.append(after.pop(loop[-1]))
        run = distance_along(cage.points[loop])
        start = len(out.faces)
        for k, (a, b) in enumerate(zip(loop[:-1], loop[1:])):
            out.faces.append((a, b, b + count, a + count))
            out.uvs.append(np.array([[run[k], 0], [run[k + 1], 0], [run[k + 1], thickness], [run[k], thickness]]))
            out.sharp += [(a, b), (a + count, b + count)]
        out.islands.append(range(start, len(out.faces)))
    return out


def loft(
    front,
    side,
    *,
    path=None,
    depth=BACK,
    power=2.0,
    around=16,
    rings=12,
    joints=(),
    at=None,
    start="open",
    end="open",
    round_start=0.0,
    round_end=0.0,
    twist=None,
    opening=None,
    opening_side="front",
    thickness=0.0,
    lower=None,
    upper=None,
    faceted=0.0,
):
    front = ordered(front, 3, "front")
    side = ordered([[*row, (row[1] + row[2]) / 2] if len(row) == 3 else row for row in side], 4, "side")
    if (front[:, 1] >= front[:, 2]).any() or (side[:, 1] >= side[:, 2]).any():
        raise ValueError("Each row lists its smaller edge first")
    if ((side[:, 3] <= side[:, 1]) | (side[:, 3] >= side[:, 2])).any():
        raise ValueError("The widest depth of a side row lies between its two edges")
    power = [[*row, row[-1]][:3] for row in power] if np.ndim(power) else [[0.0, float(power), float(power)]]
    power = ordered(power, 3, "power")
    if opening is None and (around < 4 or around % 4):
        raise ValueError("around must be a multiple of four, so that a point sits on every extreme")
    if opening is None and thickness and start == end == "cap":
        raise ValueError("thickness belongs to a part with an opening or an open end")
    if (lower is not None or upper is not None) and (opening is not None or path is not None):
        raise ValueError("lower and upper cut an upright tube without an opening")
    if (lower is not None and (start != "open" or round_start)) or (upper is not None and (end != "open" or round_end)):
        raise ValueError("An end cut by a drawn line stays open")
    if opening is not None and (start != "open" or end != "open" or round_start or round_end):
        raise ValueError("A part with an opening keeps both ends open")
    if {start, end} - {"open", "cap", "crown"} or (start == "crown" and round_start) or (end == "crown" and round_end):
        raise ValueError("An end is open, cap or crown. A crown follows the drawn edges and takes no rounding")
    if opening_side not in ("front", "back"):
        raise ValueError("opening_side is front or back")
    if path is None:
        first, last = front[0, 0], front[-1, 0]
    else:
        travelled, fine = smooth_path(path)
        first, last = max(0.0, front[0, 0]), min(travelled[-1], front[-1, 0])
    size = lambda z: (np.diff(monotone(front[:, 0], front[:, 1:3], z))[:, 0] + np.diff(monotone(side[:, 0], side[:, 1:3], z))[:, 0]) / 4
    crowns = {}
    for name, kind in (("start", start), ("end", end)):
        if kind == "crown":
            z = np.linspace(first, last, 2001)
            z = z if name == "start" else z[::-1]
            wide = np.maximum.accumulate(size(z))
            stop = int(np.argmax(wide >= 0.4 * wide.max()))
            if not stop:
                raise ValueError("A crown needs front and side edges that run together at that end")
            crowns[name] = wide[: stop + 1] / wide[stop], z[: stop + 1]
            first, last = (z[stop], last) if name == "start" else (first, z[stop])
    stations = ring_stations(first, last, rings, joints, at)
    placed = bool(len(joints)) or at is not None or bool(round_start or round_end)
    if placed or lower is not None or upper is not None or not 3 <= len(stations) <= 40:
        faceted = 0.0
    if path is None and opening is None:
        run_at = lambda z: np.concatenate([[0], np.cumsum(np.hypot(np.diff(z), np.diff(size(z))))])
        stations = evenly(stations, run_at, placed)
    spacing = (stations[-1] - stations[0]) / max(len(stations) - 1, 1)
    shrink = np.ones(len(stations))
    if round_start:
        stations, shrink = dome(stations, round_start, False, spacing)
        start = "cap"
    if round_end:
        before = dict(zip(stations, shrink))
        stations, scale = dome(stations, round_end, True, spacing)
        shrink = np.array([before.get(s, 1.0) for s in stations]) * scale
        end = "cap"
    turns = None if twist is None else ordered(twist, 2, "twist")

    def place(at, scale, angle, columns=None):
        twisted = np.zeros(len(at)) if turns is None else monotone(turns[:, 0], turns[:, 1], at)
        x, y = sections(front, side, power, at, angle, twisted)
        x, y = ((v - v.mean(axis=1, keepdims=True)) * scale[:, None] + v.mean(axis=1, keepdims=True) for v in (x, y))
        if path is None:
            axes = np.array([1.0, 0, 0]), BACK, UP
            across, deep, tangent = (np.repeat(v[None], len(at), axis=0) for v in axes)
            center = at[:, None] * UP
        else:
            slope = np.gradient(fine, travelled, axis=0)
            center, tangent = (np.stack([np.interp(at, travelled, v[:, i]) for i in range(3)], axis=1) for v in (fine, slope))
            tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
            across, deep = frames(tangent, depth)
        if columns:
            x, y = open_rings(x, y, monotone(gap[:, 0], gap[:, 1:], at), columns, opening_side == "back")
        return center[:, None] + x[..., None] * across[:, None] + y[..., None] * deep[:, None], across, deep, tangent, center

    if faceted:
        dense = np.linspace(first, last, 121)
        stations = keeping_shape(dense, place(dense, np.ones(121), full_ring(4))[0], len(stations), faceted)
        shrink = np.ones(len(stations))

    if opening is not None:
        gap = ordered(opening, 3, "opening")
        around_it = np.linspace(0, 2 * np.pi, 721) + (np.pi / 2 if opening_side == "back" else 1.5 * np.pi)
        grid = place(stations, shrink, around_it, around)[0][::-1]
        cage = slab(grid, grid - grid_normals(grid) * thickness if thickness else None)
        cage.grid = grid
        return cage
    points, across, deep, tangent, center = place(stations, shrink, full_ring(around))
    dense = np.linspace(stations[0], stations[-1], 256)
    rows = len(stations)
    levels = np.repeat(stations[:, None], around, axis=1)
    turned = np.tile(full_ring(around), (rows, 1))
    if lower is not None or upper is not None:
        full = int(np.argmin(shrink > 1 - 1e-9)) if round_end else rows
        body = np.linspace(stations[0], stations[full - 1], 256)
        wide = 8 * around
        angle = np.append(full_ring(wide), full_ring(wide)[0] + 2 * np.pi)
        solid = place(body, np.ones(256), angle)[0]
        step = body[1] - body[0]
        first = step * (cut_heights(solid, lower, True) if lower is not None else np.zeros(wide + 1))
        last = step * (cut_heights(solid, upper, False) if upper is not None else np.full(wide + 1, 255.0))
        if (last - first < 2 * step).any():
            raise ValueError("The lower and the upper line cross")
        share = (stations[:full] - stations[0]) / (stations[full - 1] - stations[0])
        exact = []
        for border, edge, row, pull in ((lower, first, 0, (1 - share) ** 1.5), (upper, last, full - 1, share**1.5)):
            if border is not None:
                spots, reached = spaced(solid, edge / step, angle, around, border)
                turned[:full] += pull[:, None] * (spots - turned[-1])
                exact.append((row, reached * step))
        lows, highs = (np.interp(turned[:full], angle, edge) for edge in (first, last))
        rise = lows + (highs - lows) * share[:, None]
        for row, reached in exact:
            rise[row] = reached
        rise = np.interp(body[0] + rise, stations[:full], np.arange(full)) * step * 255 / (full - 1)
        long = np.append(0, np.cumsum(np.linalg.norm(np.diff(solid, axis=1), axis=2).mean(axis=0)))
        laps = [np.concatenate([v[:-1] - v[-1] + v[0], v, v[1:] + v[-1] - v[0]]) for v in (angle, long)]
        flat, rise = unfolded(woven(np.interp(turned[:full], *laps), rise, long[-1]), long[-1])
        turned[:full] = np.interp(flat, *laps[::-1])
        levels[:full] = np.interp(rise / (step * 255 / (full - 1)), np.arange(full), stations[:full])
        points[:full] = between(solid, (levels[:full] - body[0]) / step, (turned[:full] - angle[0]) / (angle[1] - angle[0]))
    reference = place(dense, np.interp(dense, stations, shrink), full_ring(32))[0]
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(reference, axis=0), axis=2).mean(axis=1))])
    girth = np.linalg.norm(np.roll(reference, -1, axis=1) - reference, axis=2).sum(axis=1).mean()
    ids = np.arange(rows * around).reshape(rows, around)
    u, v = girth * (np.column_stack([turned, turned[:, 0] + 2 * np.pi]) - np.pi / 2) / (2 * np.pi), np.interp(levels, dense, run)
    cage = Cage(points.reshape(-1, 3), [], [], grid=points.transpose(1, 0, 2), closed=True)
    for i in range(rows - 1):
        for j in range(around):
            k = (j + 1) % around
            cage.faces.append((int(ids[i, j]), int(ids[i, k]), int(ids[i + 1, k]), int(ids[i + 1, j])))
            cage.uvs.append(np.array([[u[i, j], v[i, j]], [u[i, j + 1], v[i, k]], [u[i + 1, j + 1], v[i + 1, k]], [u[i + 1, j], v[i + 1, j]]]))
    cage.islands.append(range(len(cage.faces)))
    for key, name, i, sign, height in (("start", start, 0, -1, round_start), ("end", end, rows - 1, 1, round_end)):
        if name == "crown":
            inner = add_cap(cage, ids[i], sign < 0, (across[i], deep[i]))
            axes = np.stack([across[i], deep[i]], axis=1)
            flat = (cage.points[inner] - center[i]) @ axes
            z = crowns[key][1][::-1]
            z = z[np.unique(np.round((1 - np.linspace(1, 0, 120) ** 2) * (len(z) - 1)).astype(int))]
            twisted = np.zeros(len(z)) if turns is None else monotone(turns[:, 0], turns[:, 1], z)
            level = heights(np.stack(sections(front, side, power, z, full_ring(96), twisted), axis=2), z, flat)
            cage.points[inner] = center[i] + flat @ axes.T + (level - stations[i])[:, None] * tangent[i]
        elif name == "cap":
            inner = add_cap(cage, ids[i], sign < 0, (across[i], deep[i]))
            if height:
                raise_cap(cage, ids[i], inner, sign * tangent[i], height, shrink[i])
            else:
                cage.sharp += list(zip(ids[i].tolist(), np.roll(ids[i], -1).tolist()))
    return shelled(cage, thickness) if thickness else cage


def surface(controls, rows, columns):
    grid = np.asarray(controls, float)
    if grid.ndim != 3 or grid.shape[2] != 3 or min(grid.shape[:2]) < 2:
        raise ValueError("A sheet needs at least two rows and two columns of XYZ points")
    out = grid
    for axis, count in ((0, rows), (1, columns)):
        moved = np.moveaxis(out, axis, 0)
        step = np.linalg.norm(np.diff(moved, axis=0), axis=2).mean(axis=1)
        knots = np.concatenate([[0], np.cumsum(step)])
        if (step <= 0).any():
            raise ValueError("A sheet repeats a row or a column")
        fine = spline(knots, moved, np.linspace(0, knots[-1], 256))
        length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=2).mean(axis=1))])
        even = np.interp(np.linspace(0, length[-1], count), length, np.linspace(0, knots[-1], 256))
        out = np.moveaxis(spline(knots, moved, even), 0, axis)
    return out


def slab(outer, inner=None, closed=False):
    outer = np.asarray(outer, float)
    rows, columns = outer.shape[:2]
    ids = np.arange(rows * columns).reshape(rows, columns)
    around = np.concatenate([outer, outer[:1]]) if closed else outer
    u = np.linspace(0, np.linalg.norm(np.diff(outer, axis=1), axis=2).sum(axis=1).mean(), columns)
    v = -np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(around, axis=0), axis=2).mean(axis=1))])
    cage = Cage(outer.reshape(-1, 3), [], [])
    below = np.roll(ids, -1, axis=0) if closed else ids[1:]
    for i in range(len(below)):
        for j in range(columns - 1):
            cage.faces.append((int(ids[i, j]), int(below[i, j]), int(below[i, j + 1]), int(ids[i, j + 1])))
            cage.uvs.append(np.array([[u[j], v[i]], [u[j], v[i + 1]], [u[j + 1], v[i + 1]], [u[j + 1], v[i]]]))
    cage.islands.append(range(len(cage.faces)))
    if inner is None:
        return cage
    count = len(cage.points)
    front = list(zip(cage.faces, cage.uvs))
    cage.points = np.vstack([cage.points, np.asarray(inner, float).reshape(-1, 3)])
    start = len(cage.faces)
    for f, uv in front:
        cage.faces.append(tuple(i + count for i in f[::-1]))
        cage.uvs.append(uv[::-1] * [-1, 1])
    cage.islands.append(range(start, len(cage.faces)))
    if closed:
        borders = np.append(ids[:, -1], ids[0, -1]), np.append(ids[::-1, 0], ids[-1, 0])
    else:
        borders = ids[0], ids[:, -1], ids[-1, ::-1], ids[::-1, 0]
    for border in borders:
        run = distance_along(cage.points[border])
        start = len(cage.faces)
        for k, (a, b) in enumerate(zip(border[:-1].tolist(), border[1:].tolist())):
            deep = np.linalg.norm(cage.points[[a, b]] - cage.points[[a + count, b + count]], axis=1)
            cage.faces.append((a, b, b + count, a + count))
            cage.uvs.append(np.array([[run[k], 0], [run[k + 1], 0], [run[k + 1], deep[1]], [run[k], deep[0]]]))
        cage.islands.append(range(start, len(cage.faces)))
        loop = list(zip(border[:-1].tolist(), border[1:].tolist()))
        cage.sharp += loop + [(a + count, b + count) for a, b in loop]
    if not closed:
        cage.sharp += [(int(c), int(c) + count) for c in (ids[0, 0], ids[0, -1], ids[-1, -1], ids[-1, 0])]
    return cage


def grid_normals(grid, closed=False):
    down = np.roll(grid, -1, axis=0) - np.roll(grid, 1, axis=0) if closed else np.gradient(grid, axis=0)
    normal = np.cross(down, np.gradient(grid, axis=1))
    return normal / np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-12)


def sheet(controls, rows=12, columns=12, thickness=0.0):
    grid = surface(controls, rows, columns)
    return slab(grid, grid - grid_normals(grid) * thickness if thickness else None)


def ball(center, radius, divisions=6):
    if divisions < 2 or divisions % 2:
        raise ValueError("divisions must be even, so that a point sits on every extreme")
    radius = np.broadcast_to(np.asarray(radius, float), 3)
    step = np.tan(np.linspace(-1, 1, divisions + 1) * np.pi / 4)
    seen, points, faces, uvs, islands = {}, [], [], [], []
    for side in range(6):
        axis, high = side // 2, side % 2
        ids = np.empty((divisions + 1, divisions + 1), int)
        for i in range(divisions + 1):
            for j in range(divisions + 1):
                key = [0, 0, 0]
                key[axis], key[(axis + 1) % 3], key[(axis + 2) % 3] = divisions * high, j if high else divisions - j, i
                key = tuple(key)
                if key not in seen:
                    seen[key] = len(points)
                    unit = step[list(key)]
                    points.append(unit / np.linalg.norm(unit))
                ids[i, j] = seen[key]
        start = len(faces)
        size = np.pi / 2 * radius.mean() / divisions
        for i in range(divisions):
            for j in range(divisions):
                cells = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                faces.append(tuple(int(ids[c]) for c in cells))
                uvs.append(np.array([[c[1], c[0]] for c in cells], float) * size)
        islands.append(range(start, len(faces)))
    return Cage(np.asarray(points) * radius + np.asarray(center, float), faces, uvs, islands)


def mirrored(cage, own_uvs=False):
    turn = [-1 if own_uvs else 1, 1]
    faces, uvs = [f[::-1] for f in cage.faces], [uv[::-1] * turn for uv in cage.uvs]
    return Cage(cage.points * [-1, 1, 1], faces, uvs, list(cage.islands), list(cage.sharp), list(cage.bare), dict(cage.rims), dict(cage.firm), ink=list(cage.ink))


def lean(corners, normals, most=55.0, slim=None):
    after, before = np.roll(corners, -1, axis=1) - corners, np.roll(corners, 1, axis=1) - corners
    size = np.linalg.norm(after, axis=2) * np.linalg.norm(before, axis=2)
    turned = np.degrees(np.arccos(np.clip((after * before).sum(axis=2) / np.maximum(size, 1e-18), -1, 1)))
    own = np.cross(corners[:, 2] - corners[:, 0], corners[:, 3] - corners[:, 1])
    turned = np.where(np.einsum("nkd,nd->nk", np.cross(after, before), own) < 0, 360 - turned, turned)
    facing = (own * normals).sum(axis=1) / np.maximum(np.linalg.norm(own, axis=1), 1e-18)
    score = (np.maximum(np.abs(turned - 90) - most, 0) ** 2).sum(axis=1) + 4e4 * np.maximum(0.2 - facing, 0) ** 2
    if slim is None:
        return score
    length = np.linalg.norm(after, axis=2)
    pairs = length[:, :2] + length[:, 2:]
    return score + 100 * np.maximum(pairs.max(axis=1) / np.maximum(pairs.min(axis=1), 1e-12) - slim, 0) ** 2


def ease(points, faces, held=(), rounds=40, reach=0.7, onto=None, slim=None):
    points, start = points.copy(), points
    corners = np.asarray(faces)
    edges = np.sort(np.concatenate([corners[:, [i, (i + 1) % 4]] for i in range(4)]), axis=1)
    edges, uses = np.unique(edges, axis=0, return_counts=True)
    fixed = np.zeros(len(points), dtype=bool)
    fixed[edges[uses == 1]] = True
    fixed[list(held)] = True
    beside = [[] for _ in points]
    for number, face in enumerate(corners.tolist()):
        for v in face:
            beside[v].append(number)
    turn = np.arange(16) * np.pi / 8
    ways = np.concatenate([np.stack([np.cos(turn), np.sin(turn)], axis=1) * r for r in (0.3, 0.12, 0.05)])
    for _ in range(rounds):
        p = points[corners]
        flat = np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1])
        up = np.zeros_like(points)
        for i in range(4):
            np.add.at(up, corners[:, i], flat)
        up /= np.maximum(np.linalg.norm(up, axis=1, keepdims=True), 1e-18)
        normals = up[corners].mean(axis=1)
        poor = np.unique(corners[lean(p, normals, slim=slim) > 9])
        moved = False
        for v in poor[~fixed[poor]]:
            mine = beside[v]
            shape = points[corners[mine]]
            score = lean(shape, normals[mine], slim=slim).sum()
            if not score:
                continue
            first = np.cross(up[v], [0.0, 0.0, 1.0] if abs(up[v][2]) < 0.9 else [1.0, 0.0, 0.0])
            first /= np.linalg.norm(first)
            size = np.linalg.norm(np.roll(shape, -1, axis=1) - shape, axis=2).mean()
            spots = points[v] + (ways @ np.array([first, np.cross(up[v], first)])) * size
            spots = spots if onto is None else onto(v, spots)
            spots = spots[np.linalg.norm(spots - start[v], axis=1) < reach * size]
            if not len(spots):
                continue
            trial = np.repeat(shape[None], len(spots), axis=0)
            trial[:, corners[mine] == v] = spots[:, None]
            scores = lean(trial.reshape(-1, 4, 3), np.tile(normals[mine], (len(spots), 1)), slim=slim).reshape(len(spots), -1).sum(axis=1)
            best = int(np.argmin(scores))
            if scores[best] < 0.98 * score:
                points[v], moved = spots[best], True
        if not moved:
            break
    return points


def limit_positions(points, faces, sharp=()):
    corners = np.asarray(faces)
    count = len(points)
    valence = np.bincount(corners.ravel(), minlength=count)
    near, across = np.zeros_like(points), np.zeros_like(points)
    for i in range(4):
        np.add.at(near, corners[:, i], points[corners[:, (i + 1) % 4]] + points[corners[:, (i + 3) % 4]])
        np.add.at(across, corners[:, i], points[corners[:, (i + 2) % 4]])
    n = valence[:, None]
    out = (n * n * points + 2 * near + across) / np.maximum(n * (n + 5), 1)
    edges = np.sort(np.concatenate([corners[:, [i, (i + 1) % 4]] for i in range(4)]), axis=1)
    edges, uses = np.unique(edges, axis=0, return_counts=True)
    hard = edges[uses == 1]
    if len(sharp):
        hard = np.unique(np.concatenate([hard, np.sort(np.asarray(sharp), axis=1)]), axis=0)
    if len(hard):
        total = np.zeros_like(points)
        np.add.at(total, hard[:, 0], points[hard[:, 1]])
        np.add.at(total, hard[:, 1], points[hard[:, 0]])
        meeting = np.bincount(hard.ravel(), minlength=count)
        line = (meeting == 2) & (valence > 1)
        out[line] = (4 * points[line] + total[line]) / 6
        fixed = (meeting > 2) | ((meeting == 2) & (valence == 1))
        out[fixed] = points[fixed]
    return out


def fit_limit(cage, rounds=4, room=0.12):
    target, corners = cage.points, np.asarray(cage.faces)
    edges = np.unique(np.sort(np.concatenate([corners[:, [i, (i + 1) % 4]] for i in range(4)]), axis=1), axis=0)
    count = np.maximum(np.bincount(edges.ravel(), minlength=len(target)), 1)

    def around(values):
        total = np.zeros(len(target))
        np.add.at(total, edges[:, 0], values[edges[:, 1]])
        np.add.at(total, edges[:, 1], values[edges[:, 0]])
        return total / count

    size = np.linalg.norm(target[edges[:, 0]] - target[edges[:, 1]], axis=1)
    near = np.zeros(len(target))
    np.add.at(near, edges[:, 0], size)
    np.add.at(near, edges[:, 1], size)
    p = target[corners]
    flat = np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1])
    up = np.zeros_like(target)
    for i in range(4):
        np.add.at(up, corners[:, i], flat)
    up /= np.maximum(np.linalg.norm(up, axis=1, keepdims=True), 1e-18)
    lift = np.zeros(len(target))
    held, share = np.array(list(cage.firm), int), np.array(list(cage.firm.values()), float)
    most = np.full(len(target), room)
    most[held] = room * (1 + 2 * share)
    for _ in range(2 * rounds if cage.firm else rounds):
        lift = lift + ((target - limit_positions(target + up * lift[:, None], corners, cage.sharp)) * up).sum(axis=1)
        exact = lift[held]
        for _ in range(2):
            lift = (lift + around(lift)) / 2
        lift[held] += share * (exact - lift[held])
        lift = np.clip(lift, -most * near / count, most * near / count)
        lift[list(cage.bare)] = 0
    return Cage(target + up * lift[:, None], cage.faces, cage.uvs, cage.islands, cage.sharp, cage.bare, cage.rims, cage.firm, ink=cage.ink)


def pack(cages, margin=0.004):
    boxes = []
    for c, cage in enumerate(cages):
        for n, island in enumerate(cage.islands):
            corners = np.concatenate([cage.uvs[f] for f in island])
            low = corners.min(axis=0)
            boxes.append(((c, n), low, np.maximum(corners.max(axis=0) - low, 1e-9)))
    order = sorted(range(len(boxes)), key=lambda i: -boxes[i][2][1])

    def shelves(scale):
        x = y = margin
        tall = 0.0
        spots = {}
        for i in order:
            wide, high = boxes[i][2] * scale
            if x + wide + margin > 1:
                x, y, tall = margin, y + tall + margin, 0.0
            if x + wide + margin > 1 or y + high + margin > 1:
                return None
            spots[i] = np.array([x, y])
            x, tall = x + wide + margin, max(tall, high)
        return spots

    low, high = 0.0, 1 / max(box[2].max() for box in boxes)
    for _ in range(40):
        middle = (low + high) / 2
        low, high = (middle, high) if shelves(middle) else (low, middle)
    spots = shelves(low)
    if spots is None:
        raise ValueError("Too many UV islands for this margin")
    return low, {key: spots[i] - corner * low for i, (key, corner, _) in enumerate(boxes)}


def lay_out(cage, number, layout):
    scale, moves = layout
    for n, island in enumerate(cage.islands):
        for f in island:
            cage.uvs[f] = cage.uvs[f] * scale + moves[number, n]
