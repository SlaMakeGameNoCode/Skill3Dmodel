import json

import numpy as np

from inventory import TWIN, Inventory
from line_art import even, filtered, flowing, nearest, simplified
from sheet_view import open_study

SNAPS = ("ink", "edge", "light", "outline", "none")


def read_rough(path, sides):
    with path.open(encoding="utf-8") as fp:
        data = json.load(fp)
    out = {}
    for view, curves in data.items():
        if view not in sides:
            raise ValueError(f"{path.name}: no view is named {view!r}. Views: {sorted(sides)}")
        for name, curve in curves.items():
            curve = {"points": curve} if isinstance(curve, list) else dict(curve)
            points = np.asarray(curve.get("points"), float)
            extra = set(curve) - {"points", "closed", "snap", "sharp", "mirror"}
            snap = curve.get("snap", "edge" if curve.get("closed") else "ink")
            if points.ndim != 2 or points.shape[1] != 2 or len(points) < 2 or extra or snap not in SNAPS or "/" in name:
                raise ValueError(f"{view}/{name}: give at least two [across, z] points, a name without a slash and snap as one of {SNAPS}")
            curve = {**curve, "points": points, "snap": snap}
            out.setdefault(view, {})[name] = curve
            if curve.pop("mirror", False):
                if sides[view].axis != "x":
                    raise ValueError(f"{view}/{name}: only a front or back view shows both sides of the figure, so mirror belongs there")
                out[view][name + TWIN] = {**curve, "points": points * [-1, 1]}
    return out


class Lines:
    def __init__(self, picture, sigma=0.8):
        gray = picture[..., :3].astype(float) @ np.array([0.3, 0.59, 0.11])
        slope = [[filtered(picture[..., c], sigma, *order) for c in range(3)] for order in ((0, 1), (1, 0))]
        self.edge = np.sqrt((np.array(slope) ** 2).sum(axis=(0, 1)))
        self.xx, self.xy, self.yy = (filtered(gray, sigma, *order) for order in ((0, 2), (1, 1), (2, 0)))

    def sample(self, field, spots):
        height, width = field.shape
        x, y = np.clip(spots[..., 0] - 0.5, 0, width - 1.001), np.clip(spots[..., 1] - 0.5, 0, height - 1.001)
        j, i = x.astype(int), y.astype(int)
        u, v = x - j, y - i
        return (field[i, j] * (1 - u) + field[i, j + 1] * u) * (1 - v) + (field[i + 1, j] * (1 - u) + field[i + 1, j + 1] * u) * v

    def strength(self, kind, spots, normal):
        if kind == "edge":
            return self.sample(self.edge, spots) * 0.6
        nx, ny = normal[..., 0], normal[..., 1]
        bend = self.sample(self.xx, spots) * nx**2 + 2 * self.sample(self.xy, spots) * nx * ny + self.sample(self.yy, spots) * ny**2
        return np.maximum(bend if kind == "ink" else -bend, 0)


def calm(values, closed, sigma=5.0):
    reach = min(int(3 * sigma), len(values) - 1)
    if reach < 1:
        return values
    at = np.arange(-reach, reach + 1)
    weight = np.exp(-0.5 * (at / sigma) ** 2)
    wide = np.pad(values, reach, mode="wrap" if closed else "edge")
    return np.convolve(wide, weight / weight.sum(), mode="valid")


def snapped(lines, points, kind, closed, corners, reach=2.5):
    if kind == "none":
        return points, np.zeros(len(points)), np.ones(len(points), dtype=bool)
    way = np.gradient(points, axis=0)
    normal = np.stack([-way[:, 1], way[:, 0]], axis=1)
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
    offsets = np.arange(-reach, reach + 1e-9, 0.125)
    spots = points[:, None] + offsets[None, :, None] * normal[:, None]
    strong = lines.strength(kind, spots, normal[:, None])
    top = np.maximum(strong.max(axis=1, keepdims=True), 0.02)
    cost = -strong / top - 6 * np.minimum(strong, 0.12) + 0.15 * (offsets / reach) ** 2
    step = 3.0 * (offsets[:, None] - offsets[None]) ** 2 / 0.125**2 * 0.02
    total, back = cost[0].copy(), []
    for row in cost[1:]:
        options = total[None] + step
        back.append(options.argmin(axis=1))
        total = row + options.min(axis=1)
    pick = [int(total.argmin())]
    for choice in back[::-1]:
        pick.append(int(choice[pick[-1]]))
    pick = np.array(pick[::-1])
    found = strong[np.arange(len(points)), pick] > 0.012
    moved = calm(offsets[pick], closed)
    out = points + moved[:, None] * normal
    if closed:
        out[-1] = out[0] = (out[0] + out[-1]) / 2
    return out, moved, found


def along_outline(view, rough, reach=6.0):
    best = None
    fine = even(rough, 0.5)
    for kind, line in view.drawing():
        if kind != "outline":
            continue
        ring = even(line, 0.25)[:-1]
        ends = [np.linalg.norm(ring - p, axis=1) for p in rough[[0, -1]]]
        if max(e.min() for e in ends) > reach:
            continue
        a, b = (int(e.argmin()) for e in ends)
        for way in (1, -1):
            count = (way * (b - a)) % len(ring)
            arc = ring[(a + way * np.arange(count + 1)) % len(ring)]
            if len(arc) < 2:
                continue
            gap = nearest(even(arc, 1.0), fine)
            cost = float(np.percentile(gap, 90)) + float(nearest(fine, arc).mean())
            if best is None or cost < best[0]:
                best = cost, arc
    if best is None:
        raise ValueError("the first and the last point of an outline curve lie on the outer contour")
    return best[1], nearest(fine, best[1])


def draw_over(view, curves):
    lines = Lines(view.picture)
    x0, y0 = view.box[:2]
    out = {}
    for name, curve in curves.items():
        rough = np.stack([np.array(view.to_pixel(*p)) - (x0, y0) for p in curve["points"]])
        closed = bool(curve.get("closed"))
        if curve["snap"] == "outline":
            try:
                points, moved = along_outline(view, rough)
            except ValueError as error:
                raise ValueError(f"{view.name}/{name}: {error}") from error
            found = np.ones(len(points), dtype=bool)
        else:
            points, corners = flowing(rough, closed, curve.get("sharp"), 0.5)
            points, moved, found = snapped(lines, points, curve["snap"], closed, corners)
        slim = simplified(points, float(np.clip(0.004 * np.ptp(points, axis=0).max(), 0.015, 0.08)))
        world = [[round(v, 5) for v in view.exact(u + x0, w + y0)] for u, w in slim]
        out[name] = {
            "points": world,
            "closed": closed,
            "snap": curve["snap"],
            "on_a_line": round(float(found.mean()), 3),
            "moved_px": [round(float(np.median(np.abs(moved))), 2), round(float(np.abs(moved).max()), 2)],
        }
    return out


def named(value):
    return isinstance(value, str) or (isinstance(value, list) and bool(value) and all(isinstance(v, str) for v in value))


class Drawing:
    def __init__(self, path):
        self.path = path
        with path.open(encoding="utf-8") as fp:
            data = json.load(fp)
        if "inventory" not in data:
            raise ValueError(f"{path} was drawn without an inventory. Run trace_sheet.py again")
        self.height, self.views, self.study, self.colors = (data[k] for k in ("height", "views", "study", "colors"))
        self.inventory = Inventory(data["inventory"], {name: view["view"] for name, view in self.views.items()})
        self.inventory.adopt(f"{name}/{curve}" for name, view in self.views.items() for curve in view["curves"])
        if not data["ready"]:
            left = [f"{len(data[k])} {word}: {', '.join(data[k][:12])}" for k, word in (("missing", "outlines missing"), ("loose", "curves off the drawing")) if data[k]]
            raise ValueError("Outline the whole character before you build. " + ("; ".join(left) or "Lines between two colors still have no curve") + ". Run trace_sheet.py until it says the drawing is complete")

    def sheets(self):
        return open_study(self.path.parent / self.study)[0]

    def side(self, reference):
        return self.views[self.entry(reference)[0]]["view"]

    def entry(self, reference):
        plain = reference.lstrip("-")
        view, _, name = plain.partition("/")
        curves = self.views.get(view, {}).get("curves", {})
        if name not in curves:
            raise ValueError(f"No drawn curve is named {plain!r}. In {view}: {sorted(curves)}")
        return view, name, curves[name]

    def twin(self, reference):
        view, name, _ = self.entry(reference)
        return f"{view}/{name}{TWIN}" if name + TWIN in self.views[view]["curves"] else None

    def points(self, reference):
        points = np.array(self.entry(reference)[2]["points"], float)
        return points * [-1, 1] if reference.startswith("-") else points

    def reach(self, reference, heights, side):
        points = self.points(reference)
        a, b = points[:-1], points[1:]
        out = []
        for z in heights:
            cross = (np.minimum(a[:, 1], b[:, 1]) <= z) & (np.maximum(a[:, 1], b[:, 1]) >= z)
            if not cross.any():
                raise ValueError(f"{reference}: the curve does not reach height {z:.4f}")
            p, q = a[cross], b[cross]
            rise = q[:, 1] - p[:, 1]
            flat = np.abs(rise) < 1e-9
            t = np.where(flat, 0, (z - p[:, 1]) / np.where(flat, 1, rise))
            values = p[:, 0] + np.clip(t, 0, 1) * (q[:, 0] - p[:, 0])
            out.append(values.min() if side < 0 else values.max())
        return np.array(out)

    def table(self, pair, span=None, count=24):
        if len(pair) != 2 or len({self.side(r) for r in pair}) > 1:
            raise ValueError(f"{pair}: name the two edges of the part in one view")
        first, second = (self.points(r)[:, 1] for r in pair)
        low, high = max(first.min(), second.min()), min(first.max(), second.max())
        if span:
            low, high = max(low, span[0]), min(high, span[1])
        if high <= low:
            raise ValueError(f"{pair}: the two curves share no height")
        heights = np.linspace(low + 1e-6, high - 1e-6, count)
        a, b = self.reach(pair[0], heights, -1), self.reach(pair[1], heights, 1)
        if np.median(b - a) < 0:
            a, b = self.reach(pair[1], heights, -1), self.reach(pair[0], heights, 1)
        return np.stack([heights, a, np.maximum(b, a + 1e-5)], axis=1)

    def limb(self, front, side, count=24):
        x, y = self.table(front, count=count), self.table(side, count=count)
        span = max(x[0, 0], y[0, 0]), min(x[-1, 0], y[-1, 0])
        x, y = self.table(front, span, count)[::-1], self.table(side, span, count)[::-1]
        path = np.stack([x[:, 1:].mean(axis=1), y[:, 1:].mean(axis=1), x[:, 0]], axis=1)
        run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
        way = np.gradient(path, run, axis=0)
        tables = []
        for table, axis in ((x, 0), (y, 1)):
            lean = np.abs(way[:, 2]) / np.maximum(np.hypot(way[:, axis], way[:, 2]), 1e-9)
            half = (table[:, 2] - table[:, 1]) / 2 * lean
            tables.append(np.stack([run, -half, half], axis=1))
        return path, tables[0], tables[1]
