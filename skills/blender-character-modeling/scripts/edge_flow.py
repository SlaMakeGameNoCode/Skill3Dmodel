import numpy as np

CORNER_LIMITS = (20.0, 160.0)
STRETCH_LIMIT = 12.0
CROWD_LIMIT = 10.0
HIGH_POLE = 6
EXAMPLES = 12


def corner_angles(points):
    after = np.roll(points, -1, axis=1) - points
    before = np.roll(points, 1, axis=1) - points
    length = np.linalg.norm(after, axis=2)
    size = length * np.roll(length, 1, axis=1)
    cosine = np.divide((after * before).sum(axis=2), size, out=np.ones_like(size), where=size > 0)
    angles = np.degrees(np.arccos(np.clip(cosine, -1, 1)))
    normal = np.cross(points[:, 2] - points[:, 0], points[:, 3] - points[:, 1])
    hollow = np.einsum("nkd,nd->nk", np.cross(after, before), normal) < 0
    return np.where(hollow, 360 - angles, angles), length


def worst(score, chosen, positions, value):
    order = np.flatnonzero(chosen)
    order = order[np.argsort(-score[order], kind="stable")][:EXAMPLES]
    return [{"index": int(i), value: round(float(score[i]), 1), "world": positions[i].round(4).tolist()} for i in order]


class Flow:
    def __init__(self, mesh, matrix, array):
        self.points = array(mesh.vertices, "co", 3, np.float32) @ matrix[:3, :3].T + matrix[:3, 3]
        self.edges = array(mesh.edges, "vertices", 2, np.int32)
        sides = array(mesh.polygons, "loop_total", 1, np.int32).ravel()
        starts = array(mesh.polygons, "loop_start", 1, np.int32).ravel()
        corners = array(mesh.loops, "vertex_index", 1, np.int32).ravel()
        around = array(mesh.loops, "edge_index", 1, np.int32).ravel()
        uses = np.bincount(around, minlength=len(self.edges))
        self.valence = np.bincount(self.edges.ravel(), minlength=len(self.points))
        self.inner = self.valence > 0
        self.inner[self.edges[uses != 2]] = False
        self.open = self.edges[uses == 1]
        self.other = sides != 4
        self.quads = np.flatnonzero(~self.other)
        self.corners = corners[starts[self.quads][:, None] + np.arange(4)]
        shape = self.points[self.corners]
        self.angles, length = corner_angles(shape)
        pairs = np.stack([length[:, 0] + length[:, 2], length[:, 1] + length[:, 3]], axis=1)
        self.area = np.linalg.norm(np.cross(shape[:, 2] - shape[:, 0], shape[:, 3] - shape[:, 1]), axis=1) / 2
        typical = np.median(self.area) if len(self.area) else 0
        marks = mesh.attributes.get("sharp_edge")
        hard = array(marks.data, "value", 1, bool).ravel() if marks else np.zeros(len(self.edges), dtype=bool)
        hard = hard[around[starts[self.quads][:, None] + np.arange(4)]]
        self.wall = self.spread(np.where(pairs[:, 0] > pairs[:, 1], hard[:, 0] & hard[:, 2], hard[:, 1] & hard[:, 3])) > 0
        self.stretch = self.spread(pairs.max(axis=1, initial=0) / np.maximum(pairs.min(axis=1, initial=np.inf), 1e-12))
        self.skew = self.spread(np.abs(self.angles - 90).max(axis=1, initial=0))
        self.crowd = self.spread(typical / np.maximum(self.area, 1e-18))
        self.skewed = self.spread(((self.angles < CORNER_LIMITS[0]) | (self.angles > CORNER_LIMITS[1])).any(axis=1)) > 0
        self.stretched, self.crowded = (self.stretch > STRETCH_LIMIT) & ~self.wall, self.crowd > CROWD_LIMIT
        self.high = self.inner & (self.valence >= HIGH_POLE)
        self.centers = np.full((len(sides), 3), np.nan)
        self.centers[self.quads] = shape.mean(axis=1)
        self.beside = None

    def spread(self, values):
        out = np.zeros(len(self.other))
        out[self.quads] = values
        return out

    def across(self, a, b, came):
        if self.beside is None:
            self.beside = {}
            for number, face in enumerate(self.corners.tolist()):
                for i in range(4):
                    self.beside.setdefault(frozenset((face[i], face[i - 1])), []).append(number)
        for number in self.beside.get(frozenset((a, b)), ()):
            if number not in came:
                face = self.corners[number].tolist()
                i = face.index(a)
                turned = face[i - 1] == b
                yield number, face[(i + 1) % 4 if turned else i - 1], face[face.index(b) - 1 if turned else (face.index(b) + 1) % 4]

    def ring(self, row, first, came):
        number, start, end = first
        used, out = {number}, [start]
        for a, b in zip(row[1:], row[2:] + row[:1]):
            step = next((s for s in self.across(a, b, came | used) if s[1] == end), None)
            if step is None:
                return None
            used.add(step[0])
            out.append(end)
            end = step[2]
        return (out, used) if end == start and len(set(out)) == len(out) else None

    def rings(self, rim, most=16):
        found = []
        for first in self.across(rim[0], rim[1], set()):
            row, came, count = list(rim), set(), 0
            while count < most:
                step = first if not count else next(self.across(row[0], row[1], came), None)
                grown = step and self.ring(row, step, came)
                if not grown:
                    break
                row, came = grown
                count += 1
            found.append(count)
        return max(found, default=0)

    def openings(self):
        follow = {}
        for a, b in self.open.tolist():
            follow.setdefault(a, []).append(b)
            follow.setdefault(b, []).append(a)
        seen, found = set(), []
        for start in follow:
            if start in seen:
                continue
            row = [start]
            seen.add(start)
            while True:
                step = next((n for n in follow[row[-1]] if n not in seen), None)
                if step is None:
                    break
                seen.add(step)
                row.append(step)
            if len(row) > 3 and all(len(follow[n]) == 2 for n in row) and row[0] in follow[row[-1]]:
                found.append(row)
        return found


def inspect(mesh, matrix, array):
    flow = Flow(mesh, matrix, array)
    area, crowded = flow.area, flow.crowded[flow.quads]
    openings = [{"points": len(rim), "rings": flow.rings(rim), "world": flow.points[rim].mean(axis=0).round(4).tolist()} for rim in flow.openings()]
    return {
        "quads": len(flow.quads),
        "other_faces": int(flow.other.sum()),
        "poles": {str(n): int(((flow.valence == n) & flow.inner).sum()) for n in np.unique(flow.valence[flow.inner]) if n != 4},
        "high_poles": int(flow.high.sum()),
        "skewed_quads": int(flow.skewed.sum()),
        "stretched_quads": int(flow.stretched.sum()),
        "crowded_quads": int(flow.crowded.sum()),
        "crowded_area_percent": round(float(100 * area[crowded].sum() / area.sum()), 2) if area.any() else 0.0,
        "corner_degrees": [round(float(flow.angles.min()), 1), round(float(flow.angles.max()), 1)] if len(flow.quads) else None,
        "openings": sorted(openings, key=lambda o: o["rings"])[:EXAMPLES],
        "examples": {
            "high_poles": worst(flow.valence.astype(float), flow.high, flow.points, "edges"),
            "skewed_quads": worst(flow.skew, flow.skewed, flow.centers, "degrees_from_square"),
            "stretched_quads": worst(flow.stretch, flow.stretched, flow.centers, "ratio"),
            "crowded_quads": worst(flow.crowd, flow.crowded, flow.centers, "times_smaller"),
        },
    }


def summarize(rows):
    keys = ("quads", "other_faces", "high_poles", "skewed_quads", "stretched_quads", "crowded_quads")
    return {"flow_" + key: sum(row["edge_flow"][key] for row in rows) for key in keys}
