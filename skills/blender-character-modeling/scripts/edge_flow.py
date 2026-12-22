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
    return np.degrees(np.arccos(np.clip(cosine, -1, 1))), length


def worst(score, chosen, positions, value):
    order = np.flatnonzero(chosen)
    order = order[np.argsort(-score[order], kind="stable")][:EXAMPLES]
    return [{"index": int(i), value: round(float(score[i]), 1), "world": positions[i].round(4).tolist()} for i in order]


def inspect(mesh, matrix, array):
    points = array(mesh.vertices, "co", 3, np.float32) @ matrix[:3, :3].T + matrix[:3, 3]
    edges = array(mesh.edges, "vertices", 2, np.int32)
    sides = array(mesh.polygons, "loop_total", 1, np.int32).ravel()
    starts = array(mesh.polygons, "loop_start", 1, np.int32).ravel()
    corners = array(mesh.loops, "vertex_index", 1, np.int32).ravel()
    uses = np.bincount(array(mesh.loops, "edge_index", 1, np.int32).ravel(), minlength=len(edges))
    valence = np.bincount(edges.ravel(), minlength=len(points))
    inner = valence > 0
    inner[edges[uses != 2]] = False
    quads = np.flatnonzero(sides == 4)
    shape = points[corners[starts[quads][:, None] + np.arange(4)]]
    angles, length = corner_angles(shape)
    pairs = np.stack([length[:, 0] + length[:, 2], length[:, 1] + length[:, 3]], axis=1)
    stretch = pairs.max(axis=1, initial=0) / np.maximum(pairs.min(axis=1, initial=np.inf), 1e-12)
    skew = np.abs(angles - 90).max(axis=1, initial=0)
    skewed = ((angles < CORNER_LIMITS[0]) | (angles > CORNER_LIMITS[1])).any(axis=1)
    stretched = stretch > STRETCH_LIMIT
    area = np.linalg.norm(np.cross(shape[:, 2] - shape[:, 0], shape[:, 3] - shape[:, 1]), axis=1) / 2
    crowd = np.median(area) / np.maximum(area, 1e-18) if len(area) else area
    crowded = crowd > CROWD_LIMIT
    high = inner & (valence >= HIGH_POLE)
    centers = np.full((len(sides), 3), np.nan)
    centers[quads] = shape.mean(axis=1)

    def spread(values):
        out = np.zeros(len(sides))
        out[quads] = values
        return out

    return {
        "quads": len(quads),
        "other_faces": int(len(sides) - len(quads)),
        "poles": {str(n): int(((valence == n) & inner).sum()) for n in np.unique(valence[inner]) if n != 4},
        "high_poles": int(high.sum()),
        "skewed_quads": int(skewed.sum()),
        "stretched_quads": int(stretched.sum()),
        "crowded_quads": int(crowded.sum()),
        "crowded_area_percent": round(float(100 * area[crowded].sum() / area.sum()), 2) if area.any() else 0.0,
        "corner_degrees": [round(float(angles.min()), 1), round(float(angles.max()), 1)] if len(quads) else None,
        "examples": {
            "high_poles": worst(valence.astype(float), high, points, "edges"),
            "skewed_quads": worst(spread(skew), spread(skewed) > 0, centers, "degrees_from_square"),
            "stretched_quads": worst(spread(stretch), spread(stretched) > 0, centers, "ratio"),
            "crowded_quads": worst(spread(crowd), spread(crowded) > 0, centers, "times_smaller"),
        },
    }


def summarize(rows):
    keys = ("quads", "other_faces", "high_poles", "skewed_quads", "stretched_quads", "crowded_quads")
    return {"flow_" + key: sum(row["edge_flow"][key] for row in rows) for key in keys}
