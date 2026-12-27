import json
from pathlib import Path

import numpy as np

from line_art import even, filtered, flowing, nearest, simplified
from sheet_view import open_study

SNAPS = ("ink", "edge", "light", "outline", "none")
TWIN = " mirrored"


def read_rough(path, sides):
    with path.open(encoding="utf-8") as fp:
        data = json.load(fp)
    out = {}
    for view, curves in data.items():
        if view not in sides:
            raise ValueError(f"{path.name}: no view is named {view!r}. Views: {sorted(sides)}")
        for name, curve in curves.items():
            curve = {"points": curve} if isinstance(curve, list) else dict(curve)
            if "detected" in curve:
                if set(curve) != {"detected"}:
                    raise ValueError(f"{view}/{name}: use detected alone")
                out.setdefault(view, {})[name] = curve
                continue
            points = np.asarray(curve.get("points"), float)
            extra = set(curve) - {"points", "closed", "snap", "sharp", "mirror"}
            snap = curve.get("snap", "edge" if curve.get("closed") else "ink")
            if points.ndim != 2 or points.shape[1] != 2 or len(points) < 2 or not np.isfinite(points).all() or extra or snap not in SNAPS or "/" in name:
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


def snapped(lines, points, kind, closed, reach=2.5):
    if kind == "none":
        return points, np.zeros(len(points)), np.zeros(len(points), dtype=bool)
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
    return best and (best[1], nearest(fine, best[1]))


def draw_over(view, curves):
    lines = Lines(view.picture)
    x0, y0 = view.box[:2]
    out = {}
    for name, curve in curves.items():
        if "detected" in curve:
            from contour_check import selected
            out[name] = selected(view, curve["detected"])
            continue
        rough = np.stack([np.array(view.to_pixel(*p)) - (x0, y0) for p in curve["points"]])
        if (rough < -4).any() or (rough > (np.array(view.mask.shape[::-1])+4)).any():
            raise ValueError(f"{view.name}/{name}: points outside the crop")
        closed = bool(curve.get("closed"))
        contour = along_outline(view, rough) if curve["snap"] == "outline" else None
        if contour:
            points, moved = contour
            found = np.ones(len(points), dtype=bool)
        else:
            points = flowing(rough, closed, curve.get("sharp"), 0.5)[0]
            points, moved, found = snapped(lines, points, "edge" if curve["snap"] == "outline" else curve["snap"], closed)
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


class Drawing:
    def __init__(self, path):
        self.path = Path(path)
        with self.path.open(encoding="utf-8") as fp:
            data = json.load(fp)
        self.height, self.views, self.study = (data[k] for k in ("height", "views", "study"))
        if any("axis_x" in row for row in self.views.values()):
            # Pixel paths are authoritative on a horizontal recalibration. Keep the old receipt intact.
            for v in self.sheets():
                row=self.views[v.name]
                if row.get("axis_x")!=v.sheet["axis_x"]:
                    for curve in row["curves"].values():
                        curve["points"]=[list(v.exact(*p)) for p in curve["pixels"]]

    def sheets(self):
        return open_study(self.path.parent / self.study)[0]

    def curve(self, view, name):
        curves = self.views.get(view, {}).get("curves", {})
        if name not in curves:
            raise ValueError(f"No curve {name!r} in the view {view!r}. Views: {sorted(self.views)}. Curves: {sorted(curves)}")
        return curves[name]

    def line(self, view, name):
        return np.array(self.curve(view, name)["points"], float)

    def at(self, view, name, z, pick=0):
        points = self.line(view, name)
        if self.curve(view, name)["closed"]:
            points = np.vstack([points, points[:1]])
        a, b = points[:-1], points[1:]
        cross = (np.minimum(a[:, 1], b[:, 1]) <= z) & (np.maximum(a[:, 1], b[:, 1]) >= z) & (a[:, 1] != b[:, 1])
        if not cross.any():
            raise ValueError(f"{view}/{name} does not reach the height {z}. It runs from {points[:, 1].min():.4f} to {points[:, 1].max():.4f}")
        a, b = a[cross], b[cross]
        found = np.sort(a[:, 0] + (z - a[:, 1]) / (b[:, 1] - a[:, 1]) * (b[:, 0] - a[:, 0]))
        return float(found[pick])

    def rows(self, heights, front, side):
        out = []
        for z in heights:
            x = sorted(self.at(*edge, z) for edge in front)
            y = sorted(self.at(*edge, z) for edge in side)
            out.append([float(z), *x, *y])
        return out
