import numpy as np

from edge_flow import CORNER_LIMITS, STRETCH_LIMIT, corner_angles
from section_loft import Cage, add_cap, bends_of, distance_along, ease, monotone, nearby, slopes_of, spline
from soundness import crossings
from surface_parts import unit

CELLS = {"neck": 8, "chin": 2, "mouth": 4, "nose": 7, "eye": 6, "top": 7, "middle": 4, "lids": 8, "sides": 14}
RINGS = {"eye": 4, "mouth": 5, "ear": 2, "ear_side": 3, "ear_face": 6}


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def even(line, count, closed=False):
    line = np.vstack([line, line[:1]]) if closed else np.asarray(line, float)
    s = distance_along(line)
    at = np.linspace(0, s[-1], count + 1)[:-1] if closed else np.linspace(0, s[-1], count)
    return np.stack([np.interp(at, s, line[:, i]) for i in range(line.shape[1])], axis=1)


def rounded(line, count, closed=False):
    p = np.asarray(line, float)
    if closed:
        p = p[:-1] if np.allclose(p[0], p[-1]) else p
        p = np.vstack([p[-4:], p, p[:5]])
    s = distance_along(p)
    if (np.diff(s) <= 0).any():
        raise ValueError("A head outline repeats a point")
    low, high = (s[4], s[-5]) if closed else (0, s[-1])
    return even(spline(s, p, np.linspace(low, high, 1200)), count + 1 if closed else count)[: count if closed else None]


def graded(u):
    return u * (0.45 + 0.55 * u)


class Skull:
    def __init__(self, rows, ahead=17, behind=12):
        columns = ahead + behind + 1
        grid = []
        for row in rows:
            half = len(row) // 2
            pieces = []
            for part, at in ((row[: half + 1], graded(np.linspace(0, 1, ahead + 1))), (row[half:], np.linspace(0, 1, behind + 1)[1:])):
                run = distance_along(part)
                pieces.append(np.stack([np.interp(at * run[-1], run, part[:, i]) for i in range(3)], axis=1))
            grid.append(np.vstack(pieces))
        grid = np.array(grid)
        self.side_at = ahead / (ahead + behind)
        across = np.linspace(0, 1, columns)
        grid[:, [0, -1], 0] = 0
        flip = np.array([-1, 1, 1])
        along = np.array([distance_along(grid[:, k]) for k in range(columns)]).mean(axis=0)
        self.v, self.length = along / along[-1], float(along[-1])
        self.end = float(self.v[-2])
        self.u = np.concatenate([-across[3:0:-1], across, 2 - across[-2:-5:-1]])
        self.grid = np.concatenate([grid[:, 3:0:-1] * flip, grid, grid[:, -2:-5:-1] * flip], axis=1)
        self.basis_u = np.eye(len(self.u))
        self.bend_u, self.slope_v = bends_of(self.u, self.basis_u), slopes_of(self.v)
        self.ridge = None
        self.bumps = []

    def bare(self, q):
        q = np.asarray(q, float)
        flat = q.reshape(-1, 2)
        a = spline(self.u, self.basis_u, flat[:, 0], self.bend_u)
        b = nearby(self.v, self.slope_v, flat[:, 1])
        rows = (b @ self.grid.reshape(len(self.v), -1)).reshape(len(flat), -1, 3)
        return (rows * a[:, :, None]).sum(axis=1).reshape(*q.shape[:-1], 3)

    def __call__(self, q):
        q = np.asarray(q, float)
        p = self.bare(q)
        front = q[..., 0] < self.side_at
        x, z = np.abs(p[..., 0]), p[..., 2]
        push = np.zeros(x.shape)
        if self.ridge is not None:
            heights, height, width = self.ridge
            zs = np.clip(z, heights[0], heights[-1]).ravel()
            above = smooth(self.chin, self.chin + 0.004 / self.length, q[..., 1])
            push += above * (monotone(heights, height, zs) * np.exp(-0.5 * (x.ravel() / monotone(heights, width, zs)) ** 2)).reshape(x.shape)
        for (cx, cz), (wx, wz), depth in self.bumps:
            push += depth * np.exp(-0.5 * (((x - cx) / wx) ** 2 + ((z - cz) / wz) ** 2))
        p[..., 1] -= push * front
        return p

    def normal(self, q, h=1e-4):
        q = np.asarray(q, float)
        way = unit(np.cross(self(q + [h, 0]) - self(q - [h, 0]), self(q + [0, h]) - self(q - [0, h])))
        return way * np.sign((way * (self(q) - self.bare([0.5, 0.5]) * [0, 1, 1])).sum())

    def lean(self):
        u = np.linspace(0, 1, 60)
        a, b = (self.bare(np.stack([u, np.full_like(u, v)], axis=1)) for v in (self.end, self.end - 0.005))
        middle = a.mean(axis=0) * [0, 1, 1]
        wide = [np.linalg.norm((p - middle)[:, :2], axis=1).mean() for p in (a, b)]
        return float((a[:, 2] - b[:, 2]).mean() / max(wide[1] - wide[0], 1e-9))

    def solve(self, spots, axes, limits, featured=True, frontal=True):
        surface = self if featured else self.bare
        spots = np.asarray(spots, float)
        a, b = np.meshgrid(np.linspace(*limits[0], 90), np.linspace(*limits[1], 140))
        q = np.stack([a.ravel(), b.ravel()], axis=1)
        seen = surface(q)
        if frontal:
            keep = seen[:, 1] < seen[:, 1].min() + 0.6 * np.ptp(seen[:, 1])
            q, seen = q[keep], seen[keep]
        found = q[np.argmin(((seen[None][:, :, axes] - spots[:, None]) ** 2).sum(axis=2), axis=1)]
        return self.approach(found, spots, axes, surface)

    def approach(self, found, spots, axes, surface):
        for _ in range(20):
            miss = surface(found)[:, axes] - spots
            if np.abs(miss).max() < 1e-7:
                break
            h = 1e-4
            du = (surface(found + [h, 0]) - surface(found - [h, 0]))[:, axes] / (2 * h)
            dv = (surface(found + [0, h]) - surface(found - [0, h]))[:, axes] / (2 * h)
            det = du[:, 0] * dv[:, 1] - du[:, 1] * dv[:, 0]
            det = np.where(np.abs(det) < 1e-9, 1e-9, det)
            step = np.stack([dv[:, 1] * miss[:, 0] - dv[:, 0] * miss[:, 1], du[:, 0] * miss[:, 1] - du[:, 1] * miss[:, 0]], axis=1)
            found = found - np.clip(step / det[:, None], -0.03, 0.03)
        return found

    def beside(self, q, away):
        q = np.asarray(q, float)
        goal = self(q)
        ring = unit(np.roll(goal, -1, axis=0) - goal) + unit(goal - np.roll(goal, 1, axis=0))
        h = 1e-4
        for turn in range(5):
            here = self(q)
            du = (self(q + [h, 0]) - self(q - [h, 0])) / (2 * h)
            dv = (self(q + [0, h]) - self(q - [0, h])) / (2 * h)
            if not turn:
                out = unit(np.cross(unit(np.cross(du, dv)), ring))
                out *= np.sign((out * (goal - goal.mean(axis=0))).sum())
                step = unit(np.roll(goal, -1, axis=0) - goal)
                corner = np.sqrt(np.clip((1 + (step * np.roll(step, 1, axis=0)).sum(axis=1)) / 2, 0.1, 1))
                goal = goal + out * (away * corner)[:, None]
            slope = np.stack([du, dv], axis=2)
            q = q + np.array([np.linalg.lstsq(a, b, rcond=None)[0] for a, b in zip(slope, goal - here)])
        return q

    def slide(self, q, rail=()):
        rail = set(rail)

        h = 1e-4
        start, across, along = (self(q + np.array(move)) for move in ([0, 0], [h, 0], [0, h]))
        slopes = np.stack([across - start, along - start], axis=2) / h
        slopes[list(rail), :, 1] = 0
        turned = np.linalg.pinv(slopes)

        def onto(number, spots):
            if number >= len(q):
                return spots
            step = (spots - start[number]) @ turned[number].T
            return self(q[number] + np.clip(step, -0.05, 0.05))

        return onto

    def front(self, spots):
        return self.solve(spots, [0, 2], ((0, self.side_at + 0.08), (0.15, 1)))

    def side(self, spots):
        return self.solve(spots, [1, 2], ((self.side_at - 0.3, self.side_at + 0.3), (0.1, 1)), featured=False, frontal=False)

    def along_skin(self, q, reach):
        across = np.linspace(q[0], 1, 400)
        run = distance_along(self(np.stack([across, np.full_like(across, q[1])], axis=1)))
        return float(np.interp(reach, run, across))

    def along_profile(self, low, high, count):
        t = np.linspace(low, high, 600)
        p = self(np.stack([np.zeros_like(t), t], axis=1))[:, 1:]
        run = distance_along(p)
        way = np.unwrap(np.arctan2(*np.gradient(p, run, axis=0).T))
        width = run[-1] / count
        share = np.exp(-0.5 * ((run[:, None] - run) / (0.35 * width)) ** 2)
        bend = (share * np.abs(np.gradient(way, run))).sum(axis=1) / share.sum(axis=1)
        s = distance_along(np.column_stack([np.cumsum((1 / width + 0.55 * bend) * np.gradient(run))]))
        rows = np.interp(np.linspace(0, s[-1], count + 1), s, t)
        tip = t[np.argmin(p[:, 0])]
        if not rows[1] / 2 + low / 2 < tip < rows[-2] / 2 + high / 2:
            return rows
        nearest = 1 + int(np.argmin(np.abs(rows[1:-1] - tip)))
        shift = np.interp(np.arange(count + 1), [0, nearest, count], [0, tip - rows[nearest], 0])
        return rows + shift

    def height_rows(self, heights, low):
        t = np.linspace(low, 1, 1500)
        z = self.bare(np.stack([np.zeros_like(t), t], axis=1))[:, 2]
        return np.interp(heights, np.maximum.accumulate(z) + np.arange(len(z)) * 1e-12, t)


class Net:
    def __init__(self):
        self.q, self.free_u, self.free_v, self.faces = [], [], [], []

    def add(self, q, free_u=True, free_v=True):
        self.q.append([float(q[0]), float(q[1])])
        self.free_u.append(free_u)
        self.free_v.append(free_v)
        return len(self.q) - 1

    def ring(self, outer, target, count, ease, closed):
        layers = [list(outer)]
        start = np.array([self.q[i] for i in outer])
        n = len(outer)
        for r in range(1, count + 1):
            t = 1 - (1 - r / count) ** ease
            q = start * (1 - t) + target * t
            last = r == count
            row = []
            for k in range(n):
                edge = not closed and k in (0, n - 1)
                row.append(self.add((0.0, q[k, 1]) if edge else q[k], not last and not edge, not last))
            for k in range(n if closed else n - 1):
                m = (k + 1) % n
                self.faces.append((layers[-1][k], layers[-1][m], row[m], row[k]))
            layers.append(row)
        return layers

    def pin(self, row, q):
        for i, spot in zip(row, q):
            self.q[i] = [float(spot[0]), float(spot[1])]
            self.free_u[i] = self.free_v[i] = False

    def bending(self, middle, membrane):
        n = len(self.q)
        corners = np.array(self.faces)
        edges = np.sort(np.concatenate([corners[:, [i, (i + 1) % 4]] for i in range(4)]), axis=1)
        edges, uses = np.unique(edges, axis=0, return_counts=True)
        a, b = edges.T
        border = np.zeros(n, dtype=bool)
        border[edges[(uses == 1) & ~(middle[a] & middle[b])]] = True
        join = np.zeros((n, n))
        join[a, b] = join[b, a] = 1
        join[np.ix_(border, ~border)] = 0
        join[np.ix_(middle, ~middle)] *= 2
        total = join.sum(axis=1)
        plate = np.eye(n) - join / np.maximum(total, 1)[:, None]
        held = border & ~np.array(self.free_u)
        plate[held | (total < 2)] = 0
        flat = np.zeros((n, n))
        flat[a, b] = flat[b, a] = -membrane
        flat[np.arange(n), np.arange(n)] = -flat.sum(axis=1)
        side, whole = flat.copy(), flat
        for row in range(n):
            near = np.flatnonzero(plate[row])
            square = np.outer(plate[row, near], plate[row, near])
            whole[np.ix_(near, near)] += square
            if not middle[row]:
                side[np.ix_(near, near)] += square
        return side, whole

    def settle(self, surface, rounds=8, membrane=0.02):
        q = np.array(self.q)
        n = len(q)
        middle = np.isclose(q[:, 0], 0) | np.isclose(q[:, 0], 1)
        free = np.concatenate([self.free_u, self.free_v])
        across, along = self.bending(middle, membrane)
        h = 1e-4
        for _ in range(rounds):
            p = surface(q)
            su, sv = np.where(q[:, 0] > 0.5, -h, h), np.where(q[:, 1] > 0.5, -h, h)
            du = (surface(q + np.stack([su, 0 * su], axis=1)) - p) / su[:, None]
            dv = (surface(q + np.stack([0 * sv, sv], axis=1)) - p) / sv[:, None]
            pull = np.column_stack([across @ p[:, 0], along @ p[:, 1], along @ p[:, 2]])
            slope = np.concatenate([(du * pull).sum(axis=1), (dv * pull).sum(axis=1)])
            curve = np.empty((2 * n, 2 * n))
            for i, first in enumerate((du, dv)):
                for j, second in enumerate((du, dv)[: i + 1]):
                    block = across * np.outer(first[:, 0], second[:, 0]) + along * (first[:, 1:] @ second[:, 1:].T)
                    curve[i * n : (i + 1) * n, j * n : (j + 1) * n] = block
                    curve[j * n : (j + 1) * n, i * n : (i + 1) * n] = block.T
            curve = curve[np.ix_(free, free)]
            curve[np.arange(len(curve)), np.arange(len(curve))] *= 1.02
            step = np.zeros(2 * n)
            step[free] = -np.linalg.solve(curve, slope[free])
            step = step.reshape(2, n).T
            q = np.clip(q + np.clip(step, -0.03, 0.03), 0, [1, surface.end])
            if np.abs(step).max() < 1e-4:
                break
        return q


def block(i0, i1, j0, j1):
    out = [(i0, j) for j in range(j0, j1)] + [(i, j1) for i in range(i0, i1)]
    return out + [(i1, j) for j in range(j1, j0, -1)] + [(i, j0) for i in range(i1, i0, -1)]


def eye_ring(outline, across, down):
    line = rounded(outline, 1440, closed=True)
    inner, outer = int(np.argmin(line[:, 0])), int(np.argmax(line[:, 0]))
    line = np.roll(line, -inner, axis=0)
    outer = (outer - inner) % len(line)
    first, second = line[: outer + 1], np.vstack([line[outer:], line[:1]])
    if first[len(first) // 2, 1] > second[len(second) // 2, 1]:
        first, second = second[::-1], first[::-1]
    n = across + down
    ring = np.vstack([even(first, n + 1)[:-1], even(second, n + 1)[:-1]])
    return np.roll(ring, -(down // 2), axis=0)


def lip_ring(half, height, level, count_up, count_side):
    count = 2 * count_side + count_up + 1
    turns = np.radians([-60, 0, 60] if count % 2 else [-36, 36])
    tip = np.stack([half - height + height * np.cos(turns), height * np.sin(turns)], axis=1)
    flat = (count - len(tip)) // 2
    x = tip[0, 0] * (1 - (1 - np.arange(flat) / flat) ** 1.5)
    bottom = np.stack([x, np.full(flat, -height)], axis=1)
    line = np.vstack([bottom, tip, bottom[::-1] * [1, -1]])
    return np.stack([line[:, 0], level(np.minimum(line[:, 0], half)) + line[:, 1]], axis=1)


def widened(skull, q, least=52.0):
    q = np.array(q, float)
    for _ in range(60):
        p = skull(q)
        ways = [unit(np.roll(p, k, axis=0) - p) for k in (-1, 1)]
        sharp = np.degrees(np.arccos(np.clip((ways[0] * ways[1]).sum(axis=1), -1, 1))) < least
        if not sharp.any():
            break
        q[sharp] += 0.05 * ((np.roll(q, -1, axis=0) + np.roll(q, 1, axis=0)) / 2 - q)[sharp]
    return q


def smiling(skull, q, half, level, drop, room):
    p = skull(q)
    across, up = np.abs(p[:, 0]) / half, np.abs(p[:, 2] - level)
    past = np.maximum(across - 1, 0)
    lift = np.where(across < 1, across**2, 1.2 - 0.2 * np.exp(-10 * past)) * (1 - smooth(0, 1.6, past))
    lift = lift * drop * (1 - smooth(0, room, up)) * smooth(0.2, 0.5, -skull.normal(q)[:, 1]) * (p[:, 1] < p[:, 1].min() + 3 * half)
    moved = np.abs(lift) > 0.0005 * half
    if not moved.any():
        return q
    q = q.copy()
    q[moved] = skull.approach(q[moved], np.stack([p[moved, 0], p[moved, 2] + lift[moved]], axis=1), [0, 2], skull)
    return q


def match_angles(inner, outer, middle, ring):
    n = len(ring)
    g = np.linspace(-np.pi, np.pi, 2881)

    def spokes(line):
        d = line - middle
        a, r = np.arctan2(d[:, 1], d[:, 0]), np.linalg.norm(d, axis=1)
        order = np.argsort(a)
        r = np.interp(g, np.concatenate([a[order] - 2 * np.pi, a[order], a[order] + 2 * np.pi]), np.tile(r[order], 3))
        return middle + np.stack([np.cos(g), np.sin(g)], axis=1) * r[:, None]

    a, b = spokes(inner), spokes(outer)
    step = np.sqrt(np.linalg.norm(np.diff(a, axis=0), axis=1) * np.linalg.norm(np.diff(b, axis=0), axis=1))
    s = np.concatenate([[0], np.cumsum(step)])
    s /= s[-1]

    def pick(line, phase, way):
        t = np.mod(phase + way * np.arange(n) / n, 1)
        return np.stack([np.interp(t, s, line[:, i]) for i in range(2)], axis=1)

    def normal(x):
        x = x - x.mean(axis=0)
        return x / x.std(axis=0)

    want = normal(np.asarray(ring, float))
    after = np.roll(want, -1, axis=0)
    way = 1 if (want[:, 0] * after[:, 1] - want[:, 1] * after[:, 0]).sum() > 0 else -1
    phases = np.arange(n * 40) / (n * 40)
    best = phases[int(np.argmin([((normal(pick(a, k, way)) - want) ** 2).sum() for k in phases]))]
    return pick(a, best, way), pick(b, best, way)


class Ear:
    def __init__(self, outline, frontal, skull):
        self.line = rounded(outline, 480, closed=True)
        low, high = self.line.min(axis=0), self.line.max(axis=0)
        self.size = high - low
        self.middle = low + self.size * [0.42, 0.52]
        near = float(skull.bare(skull.side(self.middle[None] - [[0.42 * self.size[0], 0]]))[0, 0]) + 0.05 * self.size[1]
        far = near + 0.4 * self.size[0] if frontal is None else float(np.abs(np.asarray(frontal, float)[:, 0]).max())
        far = min(max(far, near + 0.2 * self.size[0]), near + 0.9 * self.size[0])
        self.near, self.rise = near, (far - near) / self.size[0]
        self.levels, self.scale = np.array([low[1], high[1]]), np.ones(2)
        d = self.line - self.middle
        a = np.arctan2(d[:, 1], d[:, 0])
        order = np.argsort(a)
        self.angles = np.concatenate([a[order] - 2 * np.pi, a[order], a[order] + 2 * np.pi])
        self.radii = np.tile(np.linalg.norm(d, axis=1)[order], 3)
        self.lifted = None
        if frontal is not None:
            self.follow(np.abs(np.asarray(frontal, float)) * [1, 1])
        self.clear_skin(skull)

    def follow(self, frontal):
        levels = self.line[:, 1].min() + np.linspace(0.04, 0.96, 24) * self.size[1]
        drawn = (levels > frontal[:, 1].min()) & (levels < frontal[:, 1].max())
        if drawn.sum() < 5:
            return
        self.levels = levels[drawn]
        run = distance_along(frontal)
        fine = np.stack([np.interp(np.linspace(0, run[-1], 600), run, frontal[:, i]) for i in range(2)], axis=1)
        wide = np.array([fine[np.abs(fine[:, 1] - z) < 0.03 * self.size[1], 0].max() for z in self.levels])
        a, r = np.meshgrid(np.linspace(-np.pi, np.pi, 181), np.linspace(0.42, 0.97, 24))
        spots = self.middle + np.stack([np.cos(a), np.sin(a)], axis=-1).reshape(-1, 2) * (self.radius(a) * r).reshape(-1, 1)
        gap = np.abs(spots[:, 1:] - self.levels)
        row = np.where(gap.min(axis=1) < 0.03 * self.size[1], gap.argmin(axis=1), -1)
        scale = np.ones(len(self.levels))
        for _ in range(6):
            self.scale = scale
            seen = np.full(len(scale), -np.inf)
            np.maximum.at(seen, row[row >= 0], self.face(spots[row >= 0])[1])
            scale = np.clip(scale * np.maximum(wide - self.near, 0) / np.maximum(seen - self.near, 0.05 * self.size[0]), 0.3, 2.5)
            scale[1:-1] = (scale[:-2] + 2 * scale[1:-1] + scale[2:]) / 4
        self.scale = scale

    def clear_skin(self, skull, room=0.05):
        a = np.linspace(-np.pi, np.pi, 181)
        rim = self.middle + np.stack([np.cos(a), np.sin(a)], axis=1) * self.radius(a)[:, None]
        short = np.maximum(skull.bare(skull.side(rim))[:, 0] + room * self.size[1] - self.plane(rim), 0)[:-1]
        if not short.any():
            return
        short = np.max([np.roll(short, k) for k in range(-6, 7)], axis=0)
        for _ in range(24):
            short = (np.roll(short, 1) + 2 * short + np.roll(short, -1)) / 4
        self.lifted = a, np.append(short, short[0])

    def plane(self, spots):
        flat = self.near + self.rise * (spots[:, 0] - self.line[:, 0].min()) * np.interp(spots[:, 1], self.levels, self.scale)
        if self.lifted is None:
            return flat
        away = spots - self.middle
        a = np.arctan2(away[:, 1], away[:, 0])
        return flat + np.interp(a, *self.lifted) * np.minimum(np.hypot(*away.T) / self.radius(a), 1.1) ** 2

    def radius(self, a):
        return np.interp(np.mod(a + np.pi, 2 * np.pi) - np.pi, self.angles, self.radii)

    def face(self, spots):
        y, z = spots[:, 0], spots[:, 1]
        dy, dz = y - self.middle[0], z - self.middle[1]
        a = np.arctan2(dz, dy)
        r = np.hypot(dy, dz) / self.radius(a)
        k = self.size[1] / 31.6
        bowl = np.exp(-0.5 * (((np.cos(a) * r + 0.10) / 0.34) ** 2 + ((np.sin(a) * r + 0.10) / 0.36) ** 2))
        open_side = smooth(-0.95, 0.15, np.cos(a - np.radians(28)))
        rim = np.exp(-0.5 * ((r - 0.905) / 0.075) ** 2) * (0.25 + 0.75 * open_side)
        groove = np.exp(-0.5 * ((r - 0.73) / 0.065) ** 2) * open_side
        fold = np.exp(-0.5 * ((r - 0.54) / 0.085) ** 2) * open_side
        flap = np.exp(-0.5 * (((dy / self.size[0] + 0.35) / 0.085) ** 2 + ((dz / self.size[1] + 0.063) / 0.076) ** 2))
        lobe = smooth(0.22, 0.38, -dz / self.size[1])
        h = (1.7 * rim - 1.5 * groove + 0.9 * fold) * (1 - lobe) - 3.0 * bowl + 1.5 * flap + 0.9 * lobe * (1 - r**4)
        flat = self.plane(spots)
        return flat, flat + h * k


def fill_ring(points, ring, rows, columns, onto=None):
    ids = -np.ones((rows + 1, columns + 1), int)
    path = [(0, j) for j in range(columns)] + [(i, columns) for i in range(rows)]
    path += [(rows, j) for j in range(columns, 0, -1)] + [(i, 0) for i in range(rows, 0, -1)]
    grid = np.zeros((rows + 1, columns + 1, points.shape[1]))
    for (i, j), k in zip(path, ring):
        ids[i, j], grid[i, j] = k, points[k]
    s, t = np.meshgrid(np.linspace(0, 1, columns + 1), np.linspace(0, 1, rows + 1))
    s, t = s[..., None], t[..., None]
    blend = (1 - s) * grid[:, :1] + s * grid[:, -1:] + (1 - t) * grid[:1] + t * grid[-1:]
    blend -= (1 - s) * (1 - t) * grid[0, 0] + s * (1 - t) * grid[0, -1] + (1 - s) * t * grid[-1, 0] + s * t * grid[-1, -1]
    inner = ids < 0
    grid[inner] = blend[inner]
    for _ in range(60):
        mean = grid.copy()
        mean[1:-1, 1:-1] = 0.25 * (grid[:-2, 1:-1] + grid[2:, 1:-1] + grid[1:-1, :-2] + grid[1:-1, 2:])
        grid[inner] = mean[inner]
    new = grid[inner]
    if onto is not None and len(new):
        new = onto(new)
    ids[inner] = len(points) + np.arange(len(new))
    faces = [
        (int(ids[i, j]), int(ids[i, j + 1]), int(ids[i + 1, j + 1]), int(ids[i + 1, j]))
        for i in range(rows)
        for j in range(columns)
    ]
    return new, faces


class Growth:
    def __init__(self, points, uv, faces):
        self.points, self.uv = points, uv
        self.faces, self.kinds = list(faces), [0] * len(faces)
        self.lining = {}

    def add(self, points, uv):
        ids = np.arange(len(self.points), len(self.points) + len(points))
        self.points, self.uv = np.vstack([self.points, points]), np.vstack([self.uv, uv])
        return ids

    def join(self, a, b, kind=0, closed=True):
        n = len(a)
        for k in range(n if closed else n - 1):
            m = (k + 1) % n
            self.faces.append((int(a[k]), int(a[m]), int(b[m]), int(b[k])))
            self.kinds.append(kind)


def skull_of(face, socket=0.0035, lips=(0.0004, 0.0007), bumps=()):
    skull = Skull(face.rows)
    low, high = face.eye.min(axis=0), face.eye.max(axis=0)
    skull.bumps.append((tuple((low + high) / 2), tuple((high - low) * [0.5, 0.6]), -float(socket)))
    half = face.mouth_half
    for level, tall, thick in ((0.32, 0.18, lips[0]), (-0.32, 0.20, lips[1])):
        skull.bumps.append(((0.0, face.mouth_level + level * half), (0.6 * half, tall * half), float(thick)))
    for at, size, height in bumps:
        skull.bumps.append((tuple(at), tuple(size), float(height)))
    skull.chin = float(skull.v[face.chin_row])
    v = np.linspace(skull.chin, skull.end, 1200)
    middle = skull(np.stack([np.zeros_like(v), v], axis=1))
    skull.ridge = face.ridge(middle[:, 2], middle[:, 1])
    return skull


def fitted(face, rounds=5, **look):
    tries = []
    for turn in range(rounds + 1):
        skull = skull_of(face, **look)
        off = face.off(lambda spots: skull(skull.front(spots)))
        tries.append((max((np.abs(gap).max() for gap in off.values()), default=0.0), off, face.miss))
        if turn < rounds:
            face.correct(off)
    _, off, miss = min(tries, key=lambda found: found[0])
    face.settle(off, miss)
    return face


def dense_head(face, columns=60, rows=110, **look):
    skull = skull_of(face, **look)
    grid = skull(np.stack(np.meshgrid(np.linspace(0, 1, columns), np.linspace(0, skull.end, rows)), axis=-1))
    grid[:, [0, -1], 0] = 0
    full = np.concatenate([grid[:, ::-1] * [-1, 1, 1], grid[:, 1:]], axis=1)
    ids = np.arange(full.shape[0] * full.shape[1]).reshape(full.shape[:2])
    faces = np.stack([ids[:-1, :-1], ids[:-1, 1:], ids[1:, 1:], ids[1:, :-1]], axis=-1).reshape(-1, 4)
    cage = Cage(full.reshape(-1, 3), [tuple(int(i) for i in f) for f in faces], [np.zeros((4, 2))] * len(faces), [])
    close_top(cage, ids[-1, :-1], face.top, skull.lean())
    return cage


def border(rows):
    rows = np.asarray(rows, float)
    if rows.ndim != 2 or rows.shape[1] != 2 or len(rows) < 2 or not np.isfinite(rows).all():
        raise ValueError("hairline takes rows [y, z] from the forehead to the nape")
    ways = np.sign(np.diff(rows[:, 0]))
    if abs(ways.sum()) == len(ways):
        rows = rows[np.argsort(rows[:, 0])]
        return lambda y: monotone(rows[:, 0], rows[:, 1], y)
    fine = np.concatenate([np.linspace(p, q, 40) for p, q in zip(rows[:-1], rows[1:])])
    at = np.linspace(rows[:, 0].min(), rows[:, 0].max(), 200)
    near = 0.75 * (at[1] - at[0]) + np.abs(np.diff(fine[:, 0])).max()
    top = np.array([fine[np.abs(fine[:, 0] - y) <= near, 1].max() for y in at])
    return lambda y: np.interp(y, at, top)


def scalp(face, gap=0.002, thickness=0.0015, hairline=None, columns=16, rows=12):
    skull = Skull(face.rows)
    low, high = face.ear.min(axis=0), face.ear.max(axis=0)
    tall, chin, front = face.tall, face.chin[1], face.front_brow
    line = [
        [front, chin + 0.80 * tall],
        [front + 0.24 * tall, chin + 0.70 * tall],
        [low[0] - 0.02 * tall, high[1] + 0.015 * tall],
        [high[0] + 0.01 * tall, high[1] + 0.005 * tall],
        [high[0] + 0.07 * tall, low[1] + 0.02 * tall],
        [face.back, face.lobe[2] - 0.02 * tall],
    ]
    line = border(line if hairline is None else hairline)
    across = np.linspace(0, 1, 2 * columns + 1)
    v = np.linspace(0, 1, 400)
    start = []
    for u in across:
        p = skull.bare(np.stack([np.full_like(v, u), v], axis=1))
        above = p[:, 2] - line(p[:, 1])
        start.append(v[min(int(np.argmax((above > 0) & (v > skull.v[face.chin_row]))), len(v) - 2)])
    share = np.linspace(0, 1, rows + 1)[:, None]

    def laid(start):
        q = np.stack([np.broadcast_to(across, (rows + 1, len(across))), start + (skull.end - start) * share], axis=-1)
        h = 1e-3
        p = skull.bare(q)
        normal = np.cross(skull.bare(q + [h, 0]) - skull.bare(q - [h, 0]), skull.bare(q + [0, h]) - skull.bare(q - [0, h]))
        normal = unit(normal) * np.sign((normal * (p - [0, face.ear_axis, face.brow])).sum())
        half = p + normal * gap
        half[:, [0, -1], 0] = 0
        return half

    drawn = np.array(start)
    start = drawn
    for turn in range(40):
        near = np.pad(start, 1, mode="edge")
        start = np.maximum((near[:-2] + 2 * start + near[2:]) / 4, drawn)
        half = laid(start)
        angles = corner_angles(np.stack([half[:-1, :-1], half[:-1, 1:], half[1:, 1:], half[1:, :-1]], axis=2).reshape(-1, 4, 3))[0]
        if turn and np.abs(angles - 90).max() < 65:
            break
    grid = np.concatenate([half[:, ::-1] * [-1, 1, 1], half[:, 1:-1]], axis=1)
    count = grid.shape[1]
    ids = np.arange(grid.shape[0] * count).reshape(grid.shape[:2])
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.vstack([grid[0], grid[:1, 0]]), axis=0), axis=1))])
    up = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(grid, axis=0), axis=2).mean(axis=1))])
    cage = Cage(grid.reshape(-1, 3), [], [])
    for i in range(rows):
        for j in range(count):
            k = (j + 1) % count
            cage.faces.append((int(ids[i, j]), int(ids[i, k]), int(ids[i + 1, k]), int(ids[i + 1, j])))
            cage.uvs.append(np.array([[run[j], up[i]], [run[j + 1], up[i]], [run[j + 1], up[i + 1]], [run[j], up[i + 1]]]))
    corners = cage.points[np.array(cage.faces)]
    flat = np.cross(corners[:, 2] - corners[:, 0], corners[:, 3] - corners[:, 1])
    if (flat * (corners.mean(axis=1) - [0, face.ear_axis, face.brow])).sum() < 0:
        cage.faces, cage.uvs = [f[::-1] for f in cage.faces], [uv[::-1] for uv in cage.uvs]
    cage.islands.append(range(len(cage.faces)))
    ring = ids[-1] if spin(cage.points[ids[-1]]) > 0 else ids[-1][::-1]
    close_top(cage, ring, face.top + gap, skull.lean())
    return cage


def close_top(cage, ring, top, lean):
    rim = cage.points[ring]
    height = float(top) - rim[:, 2].mean()
    if height <= 0:
        raise ValueError("The crown lies below the last row of the head")
    middle = (rim.max(axis=0) + rim.min(axis=0)) / 2
    half = np.ptp(rim[:, :2], axis=0) / 2
    curve = float(np.clip(lean * half.mean() / height, 1.8, 3.2))
    shell = Cage(cage.points, [], [])
    inner = add_cap(shell, ring, False, (np.array([1.0, 0, 0]), np.array([0, 1.0, 0])))
    way, spot = (p[:, :2] - middle[:2] for p in (rim, shell.points[inner]))
    a = np.arctan2(way[:, 1], way[:, 0])
    order = np.argsort(a)
    a = np.concatenate([a[order] - 2 * np.pi, a[order], a[order] + 2 * np.pi])
    reach = np.interp(np.arctan2(spot[:, 1], spot[:, 0]), a, np.tile(np.linalg.norm(way, axis=1)[order], 3))
    share = (np.linalg.norm(spot, axis=1) / reach).clip(0, 1)
    shell.points[inner, 2] = rim[:, 2].mean() + height * (1 - share**curve)
    cage.points = shell.points
    start = len(cage.faces)
    cage.faces += shell.faces
    cage.uvs += shell.uvs
    cage.islands.append(range(start, len(cage.faces)))


def head(face, cells=None, rings=None, **look):
    cells, rings = CELLS | (cells or {}), RINGS | (rings or {})
    skull = skull_of(face, **look)
    eye = face.eye
    low, high = eye.min(axis=0), eye.max(axis=0)
    size = high - low
    half, level = face.mouth_half, face.mouth_level
    drop = face.mouth_corner - level
    line = lambda x: np.full(np.shape(x), level)
    below, above = min(0.95 * half, 0.5 * (level - face.chin[1])), min(0.95 * half, 0.4 * (low[1] - level))
    lines = np.array([level - below, level + above, low[1] - 0.45 * size[1], high[1] + 0.5 * size[1]])
    if (np.diff(lines) <= 0).any():
        raise ValueError("The eye outline has to sit above the mouth")
    chin = skull.chin
    v0, v1, v2, v3 = skull.height_rows(lines, chin)
    if not chin < v0:
        raise ValueError("The mouth sits too close to the chin")
    spans = [(0, chin, "neck"), (chin, v0, "chin"), (v0, v1, "mouth"), (v1, v2, "nose"), (v2, v3, "eye"), (v3, skull.end, "top")]
    v = np.concatenate([[0]] + [np.linspace(a, b, cells[n] + 1)[1:] for a, b, n in spans])
    count = np.cumsum([0] + [cells[n] for _, _, n in spans])
    a0, a1, b0, b1 = count[2], count[3], count[4], count[5]
    tip = float(skull.height_rows(face.nose_tip[1:], chin)[0])
    bridge = next((i for i in range(b0, b1) if v[i] - tip > 0.3 * (v[i] - v[i - 1])), b1)
    v[a1 : b0 + 1] = skull.along_profile(v1, v2, cells["nose"])
    centre_v = v.copy()
    centre_v[a1 : bridge + 1] = skull.along_profile(v1, v[bridge], bridge - a1)
    c0, c1 = cells["middle"], cells["middle"] + cells["lids"]
    centre = (low + high) / 2
    near, far, corner = skull.front([[low[0] - 0.24 * size[0], centre[1]], [high[0] + 0.26 * size[0], centre[1]], [high[0], centre[1]]])
    ui, uo = near[0], min(far[0], skull.along_skin(corner, 0.65 * size[0]))
    um = max(ui, float(skull.front([[1.9 * half, level]])[0, 0]))
    share = smooth(v1, v2, v)
    inner = um + (ui - um) * share
    outer = np.maximum(uo, inner + 0.5 * (uo - ui))
    u = np.array([
        np.concatenate([np.linspace(0, a, c0 + 1), np.linspace(a, b, cells["lids"] + 1)[1:], np.linspace(b, 1, cells["sides"] + 1)[1:]])
        for a, b in zip(inner, outer)
    ])
    rows, columns = len(v) - 1, u.shape[1] - 1
    holes = [(b0, b1, c0, c1), (a0, a1, -1, c0)]
    shape = Ear(face.ear, face.ear_front, skull)
    root = shape.middle + (even(shape.line, 24, True) - shape.middle) * [0.42, 0.62] - shape.size * [0.12, 0.03]
    box = skull.side(root)
    room = 0.6 * np.diff(v).mean()
    e0 = max(int(np.searchsorted(v, box[:, 1].min() - room, side="right")) - 1, count[1] + 1)
    e1 = min(int(np.searchsorted(v, box[:, 1].max() + room)), rows - 1)
    level_u = u[(e0 + e1) // 2]
    room = 0.6 * np.diff(level_u)[c1:].mean()
    f0 = max(int(np.searchsorted(level_u, box[:, 0].min() - room, side="right")) - 1, c1 + 1)
    f1 = min(max(int(np.searchsorted(level_u, box[:, 0].max() + room)), f0 + 2), columns - 1)
    if e1 - e0 < 2 or f1 - f0 < 2:
        raise ValueError("The ear root covers less than two cells. Raise the cells of the head")
    holes.append((e0, e1, f0, f1))

    def hidden(i, j, inset):
        return any(p + inset <= i < q and r + inset <= j < s for p, q, r, s in holes)

    lid = widened(skull, skull.front(eye_ring(eye, cells["lids"], cells["eye"])))
    room = min(max(0.9 * half, 3.2 * abs(drop)), 0.9 * (low[1] - level))
    slit = lambda wide, tall: lip_ring(half * wide, half * tall, line, cells["mouth"], c0)

    def on_face(spots):
        q = skull.front(spots)
        q[[0, -1], 0] = 0
        return q

    def laid(jaw_end):
        net = Net()
        ids = -np.ones((rows + 1, columns + 1), int)
        for i in range(rows + 1):
            for j in range(columns + 1):
                if hidden(i, j, 1):
                    continue
                middle = j in (0, columns)
                fixed = i in (0, rows) or (i == count[1] and j < jaw_end) or (j == 0 and a1 <= i <= max(b0 + 1, bridge))
                ids[i, j] = net.add((u[i, j], centre_v[i] if j == 0 else v[i]), not middle and (i >= count[1] or j > c1), not fixed)
        for i in range(rows):
            for j in range(columns):
                if not hidden(i, j, 0):
                    net.faces.append((int(ids[i, j]), int(ids[i, j + 1]), int(ids[i + 1, j + 1]), int(ids[i + 1, j])))
        border = [ids[i, j] for i, j in block(b0, b1, c0, c1)]
        lids = net.ring(border, lid, rings["eye"], 1.35, True)
        if rings["eye"] > 2:
            net.pin(lids[-2], skull.beside(lid, 0.055 * size[0]))
        border = [ids[a0, j] for j in range(c0 + 1)] + [ids[i, c0] for i in range(a0 + 1, a1 + 1)]
        border += [ids[a1, j] for j in range(c0 - 1, -1, -1)]
        lips = net.ring(border, on_face(slit(1, 0.04)), rings["mouth"], 1.3, False)
        if rings["mouth"] > 2:
            net.pin(lips[-2], on_face(slit(1.1, 0.13)))
        border = [ids[i, j] for i, j in block(e0, e1, f0, f1)]
        around = skull.bare(np.array([net.q[i] for i in border]))[:, 1:]
        base, rim = match_angles(rounded(root, 1440, True), shape.line, root.mean(axis=0), around)
        roots = net.ring(border, skull.side(base), rings["ear"], 1.0, True)
        q = smiling(skull, net.settle(skull), half, level, drop, room)
        points = skull(q)
        points[np.isclose(q[:, 0], 0) | np.isclose(q[:, 0], 1), 0] = 0
        grown = Growth(points, q.copy(), net.faces)
        grow_ear(grown, skull, shape, np.array(roots[-1]), q[roots[-1]], rim, rings, (e1 - e0, f1 - f0))
        before = len(grown.points)
        tuck_lids(grown, np.array(lids[-1]), size, skull.normal(q[lids[-1]]))
        tuck_mouth(grown, np.array(lips[-1]), half, cells["mouth"], c0)
        corner = [i for i in lips[-2] if abs(grown.points[i][0]) > 0.6 * half]
        bare = [i for layer in (*lids[-2:], lips[-1], corner) for i in layer] + list(range(before, len(grown.points)))
        middle = np.flatnonzero(np.abs(grown.points[:, 0]) < 1e-9)
        edge = ids[count[1], :jaw_end].tolist()
        onto, fixed = skull.slide(q, edge), [*middle, *lids[-1], *lips[-1]]
        loose = {i for layer in (*lids[:-2], *lips[:-2], *roots[:-1]) for i in layer} - {*middle, *edge}
        grown.points = eased(relaxed(grown.points, grown.faces, sorted(loose), onto), grown.faces, fixed, onto)
        rims = {"eye": lids[-1], "mouth": lips[-1], "ear": roots[-1]}
        return faults(grown.points, grown.faces), (grown, ids[rows], face.top, skull.lean(), bare, rims, edge)

    best, before = None, None
    ends = [max(f0, int(np.searchsorted(u[count[1]], skull.side_at))), *range(f0, max(f0 - 4, c0), -1)]
    for jaw_end in dict.fromkeys(ends):
        found = laid(jaw_end)
        best = found if best is None or found[0] < best[0] else best
        if not best[0] or found[0] == before:
            break
        before = found[0]
    cage = finish(*best[1])
    cage.marks = face.marks()
    return cage


def grow_ear(grown, skull, shape, ring, q, rim, rings, shape_cells):
    base = grown.points[ring]
    h = 1e-4
    normal = unit(np.cross(skull.bare(q + [h, 0]) - skull.bare(q - [h, 0]), skull.bare(q + [0, h]) - skull.bare(q - [0, h])))
    normal *= np.sign(normal[:, :1].mean())
    plane = shape.plane(rim)
    edge = np.column_stack([plane - 0.028 * shape.size[1], rim])
    gap = edge[:, 0] - skull.bare(skull.side(rim))[:, 0]
    w = smooth(0.025, 0.125, gap / shape.size[1])[:, None]
    low = shape.middle + (rim - shape.middle) * 0.88
    under = np.column_stack([shape.plane(low) - 0.075 * shape.size[1], low])
    first = (1 - w) * (base + (edge - base) * 0.35) + w * (base + normal * np.minimum(0.3 * gap, 0.07 * shape.size[1])[:, None])
    second = (1 - w) * (edge + (base - edge) * 0.35) + w * under
    centre = q.mean(axis=0)
    layers = [ring]
    total = rings["ear_side"] + rings["ear_face"] + 1

    def put(points):
        layers.append(grown.add(points, centre + (q - centre) * (1 - 0.8 * len(layers) / total)))
        grown.join(layers[-2], layers[-1])

    for t in np.linspace(0, 1, rings["ear_side"] + 1)[1:]:
        row = (1 - t) ** 3 * base + 3 * t * (1 - t) ** 2 * first + 3 * t**2 * (1 - t) * second + t**3 * edge
        skin = skull.bare(skull.side(row[:, 1:]))[:, 0]
        row[:, 0] = np.maximum(row[:, 0], skin + 0.03 * shape.size[1] * min(1.0, 2 * t))
        put(row)
    lift = lambda spots: np.column_stack([shape.face(spots)[1], spots])
    for r in np.interp(np.linspace(0, 1, rings["ear_face"]), [0, 0.2, 0.4, 0.6, 0.8, 1], [0.95, 0.87, 0.77, 0.66, 0.54, 0.42]):
        put(lift(shape.middle + (rim - shape.middle) * r))
    new, faces = fill_ring(grown.points, layers[-1], *shape_cells, onto=lambda p: lift(p[:, 1:]))
    grown.add(new, np.repeat(centre[None], len(new), axis=0) + (new[:, 1:] - shape.middle) * 0.05)
    grown.faces += faces
    grown.kinds += [0] * len(faces)


def tuck_lids(grown, ring, size, outward):
    rim, uv = grown.points[ring], grown.uv[ring]
    centre, middle = rim.mean(axis=0), uv.mean(axis=0)
    last, way = ring, unit([0, 1, 0] - outward)
    for back, close, s in ((0.07, 0.985, 0.95), (0.2, 0.97, 0.9)):
        points = centre + (rim - centre) * [close, 1, close]
        points = points + way * back * size[0]
        row = grown.add(points, middle + (uv - middle) * s)
        grown.join(last, row)
        last = row


def tuck_mouth(grown, ring, half, up, side):
    rim = grown.points[ring]
    lower = rim[: len(ring) // 2 + 1]
    curve = lower[:, 0], (lower[:, 2] + rim[::-1][: len(lower), 2]) / 2
    turn = np.linspace(0, np.pi, len(ring))
    last = ring
    inside = np.array([0.5, 0.02])
    around = np.stack([np.sin(turn), -np.cos(turn)], axis=1) * 0.012
    grown.lining = {int(i): inside + spot for i, spot in zip(ring, around)}
    for back, wide, tall, s in ((0.09, 0.97, 0.012, 0.9), (0.3, 0.92, 0.03, 0.7), (0.8, 0.85, 0.4, 0.5), (1.5, 0.6, 0.35, 0.3)):
        even_out = min(1.0, back)
        depth = rim[:, 1] * (1 - even_out) + rim[:, 1].max() * even_out
        x = rim[:, 0] * wide
        points = np.stack([x, depth + back * half, np.interp(x, *curve) - half * tall * np.cos(turn)], axis=1)
        points[[0, -1], 0] = 0
        row = grown.add(points, inside + around * s)
        grown.join(last, row, 1, closed=False)
        last = row
    n = len(last)
    rows = up
    columns = (n - 1 - rows) // 2
    ids = -np.ones((rows + 1, columns + 1), int)
    ids[0] = last[: columns + 1]
    ids[:, columns] = last[columns : columns + rows + 1]
    ids[rows] = last[columns + rows :][::-1]
    for i in range(1, rows):
        t = i / rows
        inner = [grown.points[ids[0, j]] * (1 - t) + grown.points[ids[rows, j]] * t for j in range(columns)]
        inner[0][0] = 0
        ids[i, :columns] = grown.add(np.array(inner), np.repeat(inside[None], columns, axis=0))
    for i in range(rows):
        for j in range(columns):
            grown.faces.append((int(ids[i, j]), int(ids[i, j + 1]), int(ids[i + 1, j + 1]), int(ids[i + 1, j])))
            grown.kinds.append(1)


def crossed(points, corners):
    triangles = np.concatenate([corners[:, cut] for cut in ([0, 1, 2], [0, 2, 3], [0, 1, 3], [1, 2, 3])])
    return crossings(points, triangles, np.tile(np.arange(len(corners)), 4), float(np.ptp(points, axis=0).max()) * 1e-5)


def faults(points, faces, spare=1.0):
    corners = np.array(faces)
    angles, length = corner_angles(points[corners])
    pairs = length[:, :2] + length[:, 2:]
    bad = ((angles < CORNER_LIMITS[0] + spare) | (angles > CORNER_LIMITS[1] - spare)).any(axis=1)
    bad |= pairs.max(axis=1) > (STRETCH_LIMIT - spare) * pairs.min(axis=1)
    return int(bad.sum()) + len(crossed(points, corners))


def relaxed(points, faces, loose, onto, rounds=6, fair=50.0):
    corners, points = np.array(faces), points.copy()
    edges = np.unique(np.sort(np.concatenate([corners[:, [i, (i + 1) % 4]] for i in range(4)]), axis=1), axis=0)
    count = np.bincount(edges.ravel(), minlength=len(points))[:, None]
    around = {i: corners[(corners == i).any(axis=1)] for i in loose}
    bent = lambda i: float(np.abs(corner_angles(points[around[i]])[0] - 90).max())
    for _ in range(rounds):
        total = np.zeros_like(points)
        for a, b in (edges.T, edges.T[::-1]):
            np.add.at(total, a, points[b])
        goal = (points + total / count) / 2
        for i in loose:
            before, start = bent(i), points[i].copy()
            points[i] = onto(i, goal[i][None])[0]
            if bent(i) > max(before, fair):
                points[i] = start
    return points


def eased(points, faces, held, onto, rounds=8):
    corners, held = np.array(faces), {int(i) for i in held}
    best, start = (faults(points, faces), points), points
    for _ in range(rounds):
        moved = ease(start, faces, held, onto=onto, slim=8.0)
        for share in (0.6, 0.3, 0.0):
            cut = crossed(moved, corners)
            if not len(cut):
                break
            loose = np.unique(corners[cut])
            moved[loose] = start[loose] + share * (moved[loose] - start[loose])
        count = faults(moved, faces)
        best = (count, moved) if count < best[0] else best
        if not count or np.allclose(moved, start):
            break
        start = moved
    return best[1]


def finish(grown, top_row, top, lean, bare=(), rims=None, firm=()):
    points = grown.points
    middle = np.abs(points[:, 0]) < 1e-9
    n = len(points)
    twin = np.arange(n)
    twin[~middle] = n + np.arange(int((~middle).sum()))
    cage = Cage(np.vstack([points, points[~middle] * [-1, 1, 1]]), [], [])
    corners = points[np.array(grown.faces)]
    normal = np.cross(corners[:, 2] - corners[:, 0], corners[:, 3] - corners[:, 1])
    outer = np.array(grown.kinds) == 0
    away = corners.mean(axis=1) - [0, corners[..., 1].mean(), corners[..., 2].mean()]
    turned = (normal * away).sum(axis=1)[outer].sum() < 0
    faces = [f[::-1] if turned else f for f in grown.faces]

    def spread(face, kind):
        return np.array([grown.lining.get(int(i), grown.uv[i]) if kind else grown.uv[i] for i in face]) * [0.5, 1.0]

    for f, kind in zip(faces, grown.kinds):
        cage.faces.append(tuple(f))
        cage.uvs.append(spread(f, kind))
    for f, kind in zip(faces, grown.kinds):
        g = f[::-1]
        cage.faces.append(tuple(int(twin[i]) for i in g))
        cage.uvs.append(spread(g, kind))
    kinds = np.array(grown.kinds * 2)
    cage.islands += [np.flatnonzero(kinds == kind).tolist() for kind in np.unique(kinds)]
    row = np.asarray(top_row)
    ring = np.concatenate([row, twin[row[-2:0:-1]]])
    order = ring if spin(cage.points[ring]) > 0 else ring[::-1]
    close_top(cage, order.astype(int), top, lean)
    cage.bare = sorted({int(i) for i in bare} | {int(twin[i]) for i in bare})
    held = np.clip((len(firm) - np.arange(len(firm))) / 5, 0, 1)
    cage.firm = {int(i): float(share) for row in (firm, twin[list(firm)]) for i, share in zip(row, held)}
    for name, rim in (rims or {}).items():
        half = [int(i) for i in rim]
        cage.rims[name] = half + [int(twin[i]) for i in half[-2:0:-1]] if middle[half[0]] else half
    return cage


def spin(ring):
    x, y = ring[:, 0] - ring[:, 0].mean(), ring[:, 1] - ring[:, 1].mean()
    return (x * np.roll(y, -1) - y * np.roll(x, -1)).sum()
