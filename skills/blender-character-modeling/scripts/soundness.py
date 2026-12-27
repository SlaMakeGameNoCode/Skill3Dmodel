import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

DIRECTIONS = 32
SAMPLES = 240
INSIDE_OUT = 90.0
ONE_SIDED = 2.0
BARE = 0.5
EXAMPLES = 12


def shells(count, edges):
    label = np.arange(count)
    while True:
        low = np.minimum(label[edges[:, 0]], label[edges[:, 1]])
        merged = label.copy()
        np.minimum.at(merged, edges[:, 0], low)
        np.minimum.at(merged, edges[:, 1], low)
        merged = merged[merged]
        if (merged == label).all():
            return np.unique(label, return_inverse=True)[1]
        label = merged


def crossings(points, triangles, polygon, slack):
    tree = BVHTree.FromPolygons(points.tolist(), triangles.tolist(), all_triangles=True)
    pairs = np.array(tree.overlap(tree), dtype=int).reshape(-1, 2)
    pairs = np.unique(np.sort(pairs[pairs[:, 0] != pairs[:, 1]], axis=1), axis=0)
    pairs = pairs[polygon[pairs[:, 0]] != polygon[pairs[:, 1]]]
    if not len(pairs):
        return np.empty((0, 2), int)
    through = np.zeros(len(pairs), dtype=bool)
    for first, second in ((0, 1), (1, 0)):
        edge_ids, plane_ids = triangles[pairs[:, first]], triangles[pairs[:, second]]
        a, b = points[edge_ids], points[plane_ids]
        normal = np.cross(b[:, 1] - b[:, 0], b[:, 2] - b[:, 0])
        size = np.linalg.norm(normal, axis=1)
        normal /= np.maximum(size, 1e-18)[:, None]
        height = np.einsum("nkd,nd->nk", a - b[:, :1], normal)
        for i in range(3):
            j = (i + 1) % 3
            free = ~((edge_ids[:, i, None] == plane_ids) | (edge_ids[:, j, None] == plane_ids)).any(axis=1)
            opposite = height[:, i] * height[:, j] < 0
            deep = np.minimum(np.abs(height[:, i]), np.abs(height[:, j])) > slack
            t = height[:, i] / np.where(opposite, height[:, i] - height[:, j], 1)
            hit = a[:, i] + (a[:, j] - a[:, i]) * t[:, None]
            inside = np.ones(len(pairs), dtype=bool)
            for k in range(3):
                side = b[:, (k + 1) % 3] - b[:, k]
                length = np.maximum(np.linalg.norm(side, axis=1), 1e-18)
                inside &= np.einsum("nd,nd->n", np.cross(side, hit - b[:, k]), normal) / length > slack
            through |= free & opposite & deep & inside & (size > 1e-18)
    return np.unique(np.sort(polygon[pairs[through]], axis=1), axis=0)


def sphere(count):
    k = np.arange(count) + 0.5
    z = 1 - 2 * k / count
    angle = np.pi * (1 + 5**0.5) * k
    ring = np.sqrt(1 - z * z)
    return np.stack([np.cos(angle) * ring, np.sin(angle) * ring, z], axis=1)


def facing(tree, centers, normals, areas, shell, offset):
    around = sphere(DIRECTIONS * 2)
    cast = tree.ray_cast
    behind, seen, sent = np.zeros((3, shell.max() + 1))
    for s in range(len(seen)):
        faces = np.flatnonzero(shell == s)
        faces = faces[np.linspace(0, len(faces) - 1, min(SAMPLES, len(faces))).astype(int)]
        for f in np.unique(faces):
            if areas[f] <= 0:
                continue
            for direction in around:
                lean = float(direction @ normals[f])
                if abs(lean) < 0.05:
                    continue
                sent[s] += areas[f] * abs(lean)
                start = centers[f] + normals[f] * (offset if lean > 0 else -offset)
                if cast(Vector(start), Vector(direction))[0] is None:
                    seen[s] += areas[f] * abs(lean)
                    if lean < 0:
                        behind[s] += areas[f] * abs(lean)
    return 100 * behind / np.maximum(seen, 1e-18), 100 * behind / np.maximum(sent, 1e-18), seen > 0


def geometry(evaluated, array):
    mesh = evaluated.data
    mesh.calc_loop_triangles()
    matrix = np.array(evaluated.matrix_world, dtype=np.float64)
    points = array(mesh.vertices, "co", 3, np.float32) @ matrix[:3, :3].T + matrix[:3, 3]
    triangles = array(mesh.loop_triangles, "vertices", 3, np.int32)
    if np.linalg.det(matrix[:3, :3]) < 0:
        triangles = triangles[:, ::-1]
    polygon = array(mesh.loop_triangles, "polygon_index", 1, np.int32).ravel()
    return points, triangles, polygon, array(mesh.edges, "vertices", 2, np.int32)


def volumes(points, triangles, shell):
    a, b, c = points[triangles].transpose(1, 0, 2)
    middle = np.stack([np.bincount(shell, a[:, i]) for i in range(3)], axis=1) / np.bincount(shell)[:, None]
    a, b, c = (p - middle[shell] for p in (a, b, c))
    size = np.bincount(shell, (np.cross(a, b) * c).sum(axis=1) / 6)
    edges = np.sort(np.concatenate([triangles[:, [i, (i + 1) % 3]] for i in range(3)]), axis=1)
    _, back, uses = np.unique(edges, axis=0, return_inverse=True, return_counts=True)
    loose = np.bincount(np.tile(shell, 3), uses[back.ravel()] != 2) > 0
    return size, ~loose


def inspect(shapes, around=()):
    solid = [*shapes, *around]
    counts = np.cumsum([0] + [len(points) for points, *_ in solid])
    everything = np.concatenate([points for points, *_ in solid])
    joined = np.concatenate([triangles + n for (_, triangles, *_), n in zip(solid, counts)])
    size = float(np.ptp(everything, axis=0).max())
    tree = BVHTree.FromPolygons(everything.tolist(), joined.tolist(), all_triangles=True)
    rows = []
    for points, triangles, polygon, edges in shapes:
        a, b, c = points[triangles].transpose(1, 0, 2)
        cross = np.cross(b - a, c - a)
        double = np.linalg.norm(cross, axis=1)
        centers = (a + b + c) / 3
        shell = shells(len(points), edges)[triangles[:, 0]]
        shell = np.unique(shell, return_inverse=True)[1]
        owner = np.zeros(polygon.max() + 1, int)
        owner[polygon] = shell
        spot = np.zeros((len(owner), 3))
        spot[polygon] = centers
        pairs = crossings(points, triangles, polygon, size * 1e-5)
        same = owner[pairs[:, 0]] == owner[pairs[:, 1]]
        percent, bare, seen = facing(tree, centers, cross / np.maximum(double, 1e-18)[:, None], double / 2, shell, size * 2e-5)
        middle = np.stack([np.bincount(shell, centers[:, i]) for i in range(3)], axis=1) / np.bincount(shell)[:, None]

        def parts(chosen):
            order = np.flatnonzero(chosen)
            order = order[np.argsort(-percent[order], kind="stable")][:EXAMPLES]
            return [{"shell": int(i), "behind_percent": round(float(percent[i]), 1), "world": middle[i].round(4).tolist()} for i in order]

        volume, closed = volumes(points, triangles, shell)
        inside_out = np.where(closed, volume < 0, seen & (percent > INSIDE_OUT))
        one_sided = seen & (percent > ONE_SIDED) & (bare > BARE) & ~inside_out & ~closed
        rows.append(
            {
                "shells": len(percent),
                "crossing_pairs": int(same.sum()),
                "crossing_shells": len({tuple(sorted(p)) for p in owner[pairs[~same]].tolist()}),
                "inside_out_shells": int(inside_out.sum()),
                "one_sided_shells": int(one_sided.sum()),
                "examples": {
                    "crossing_pairs": [{"faces": p.tolist(), "world": spot[p[0]].round(4).tolist()} for p in pairs[same][:EXAMPLES]],
                    "inside_out_shells": parts(inside_out),
                    "one_sided_shells": parts(one_sided),
                },
            }
        )
    return rows


def surrounded(own, rest, room):
    low, high = own.min(axis=0) - room, own.max(axis=0) + room
    close = [corners[((corners.min(axis=1) < high) & (corners.max(axis=1) > low)).all(axis=1)] for corners in rest]
    corners = np.concatenate(close)
    if not len(corners):
        return False
    tree = BVHTree.FromPolygons(corners.reshape(-1, 3).tolist(), np.arange(3 * len(corners)).reshape(-1, 3).tolist(), all_triangles=True)
    ways = sphere(DIRECTIONS * 4)
    few = [Vector(spot) for spot in own[:: max(1, len(own) // SAMPLES)]]
    stopped = np.array([any(tree.ray_cast(spot, Vector(way), room)[0] for spot in few) for way in ways])
    return any(stopped[np.abs(ways @ axis) < 0.3].all() for axis in ways[: len(ways) // 2])


def adrift(shapes, reach):
    points = [found[0] for found in shapes]
    trees = [BVHTree.FromPolygons(own.tolist(), triangles.tolist(), all_triangles=True) for own, triangles, *_ in shapes]
    low, high = (np.array([side(own, axis=0) for own in points]) for side in (np.min, np.max))
    size = [np.linalg.norm(np.cross(own[t[:, 1]] - own[t[:, 0]], own[t[:, 2]] - own[t[:, 0]]), axis=1).sum() for own, t, *_ in shapes]
    group = np.arange(len(shapes))

    # Wide coplanar panels can touch without a single corner lying on the other panel.
    samples=[np.vstack([pts, pts[tri].mean(axis=1)]) for pts,tri,*_ in shapes]

    def around(a, b, room):
        return samples[a][((samples[a] > low[b] - room) & (samples[a] < high[b] + room)).all(axis=1)].tolist()

    def joined(a, b):
        apart = np.maximum(low[a] - high[b], low[b] - high[a]).max() > reach
        return not apart and (trees[a].overlap(trees[b]) or any(trees[j].find_nearest(spot, reach)[0] for i, j in ((a, b), (b, a)) for spot in around(i, j, reach)))

    def gap(a, b, room, spots):
        for spot in spots:
            distance = trees[b].find_nearest(spot, room)[3]
            room = min(room, distance) if distance is not None else room
        return room

    def nearest(own, rest):
        best = np.inf, own[0], own[0]
        for a in own:
            few = points[a][:: max(1, len(points[a]) // SAMPLES)].tolist()
            for b in rest:
                if np.linalg.norm(np.maximum(np.maximum(low[a] - high[b], low[b] - high[a]), 0)) < best[0]:
                    room = gap(a, b, best[0], few)
                    best = min(best, (gap(a, b, room, around(a, b, room)), a, b))
        return best

    for a in range(len(shapes)):
        for b in range(a):
            if group[a] != group[b] and joined(a, b):
                group[group == group[b]] = group[a]
    names = np.unique(group)
    parts = {name: np.flatnonzero(group == name).tolist() for name in names}
    body = max(names, key=lambda name: sum(size[i] for i in parts[name]))
    free = []
    for name in names[names != body]:
        rest = np.flatnonzero(group != name).tolist()
        room = max(4 * nearest(parts[name], rest)[0], 20 * reach)
        if not surrounded(np.concatenate([points[i] for i in parts[name]]), [points[i][shapes[i][1]] for i in rest], room):
            free.append(name)
    held = [i for name in names if name not in free for i in parts[name]]
    return [(parts[name], own, other, float(distance)) for name in free for distance, own, other in [nearest(parts[name], held)]]


def summarize(rows):
    keys = ("crossing_pairs", "crossing_shells", "inside_out_shells", "one_sided_shells")
    return {key: sum(row["soundness"][key] for row in rows) for key in keys}
