"""Positive-area UV triangle intersections within one caller-defined texture domain."""

import numpy as np


def candidate_batches(low, high):
    """Partition AABBs. Each pair belongs to the cell containing its intersection minimum."""
    centers = (low + high) * 0.5
    pending = [(np.arange(len(low)), np.full(2, -np.inf), np.full(2, np.inf))]
    block = 128
    while pending:
        ids, lower, upper = pending.pop()
        n = len(ids)
        if n > block:
            axis = np.ptp(centers[ids], axis=0).argmax()
            mid = np.median(centers[ids, axis])
            left = ids[low[ids, axis] < mid]
            right = ids[high[ids, axis] > mid]
            if lower[axis] < mid < upper[axis] and max(len(left), len(right)) < 0.95 * n:
                end, start = upper.copy(), lower.copy()
                end[axis] = start[axis] = mid
                pending.extend(((left, lower, end), (right, start, upper)))
                continue
        # Tile dense or coincident islands so that the temporary arrays stay bounded.
        for i in range(0, n, block):
            a = ids[i : i + block]
            for j in range(i, n, block):
                b = ids[j : j + block]
                x = np.maximum(low[a, None, 0], low[b, 0])
                y = np.maximum(low[a, None, 1], low[b, 1])
                ok = x < np.minimum(high[a, None, 0], high[b, 0])
                ok &= y < np.minimum(high[a, None, 1], high[b, 1])
                ok &= (lower[0] <= x) & (x < upper[0]) & (lower[1] <= y) & (y < upper[1])
                if i == j:
                    ok = np.triu(ok, k=1)
                first, second = np.nonzero(ok)
                if len(first):
                    yield a[first], b[second]


def intersections(triangles, tolerance=1e-10):
    """Test all six edge normals. Shared vertices and edges alone are not overlaps."""
    tri = np.asarray(triangles, dtype=np.float64)
    finite = np.isfinite(tri).all(axis=(1, 2))
    source = np.flatnonzero(finite)
    tri = tri[source]
    ab, ac = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    area = (ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]) * 0.5
    valid = np.abs(area) > 1e-12
    tri = tri[valid]
    source = source[valid]
    edges = np.roll(tri, -1, axis=1) - tri
    normals = np.stack((-edges[:, :, 1], edges[:, :, 0]), axis=-1)
    normals *= np.sign(area[valid])[:, None, None]
    normals /= np.linalg.norm(normals, axis=2, keepdims=True)

    def inside(a, b):
        # Each edge of A must have at least one B vertex strictly on its interior side.
        delta = tri[b, None, :, :] - tri[a, :, None, :]
        projection = np.einsum("nevi,nei->nev", delta, normals[a])
        return (projection.max(axis=2) > tolerance).all(axis=1)

    count, candidates, examples = 0, 0, []
    for a, b in candidate_batches(tri.min(axis=1), tri.max(axis=1)):
        candidates += len(a)
        if candidates > 10_000_000:
            raise ValueError("Too many UV candidates. Inspect a smaller texture domain or mesh subset.")
        matches = inside(a, b) & inside(b, a)
        count += int(matches.sum())
        for k in np.flatnonzero(matches)[: 12 - len(examples)]:
            examples.append((int(source[a[k]]), int(source[b[k]])))
    return {
        "triangles": len(triangles),
        "tested_triangles": len(tri),
        "skipped_nonfinite": int((~finite).sum()),
        "skipped_collapsed": int((~valid).sum()),
        "positive_area_pairs": count,
        "examples": examples,
    }


def bake_coverage(parts, names, mask):
    """Compare a margin-free hit mask with UV pixel centers, bottom row first."""
    height, width = mask.shape
    expected = np.zeros_like(mask, dtype=bool)
    objects = []
    for name, triangles in zip(names, parts):
        if not np.isfinite(triangles).all() or triangles.min() < 0 or triangles.max() > 1:
            raise ValueError(f"Bake coverage requires finite UVs in a single 0–1 tile on {name}")
        points = triangles * [width, height]
        lo = np.floor(points.min(axis=1)).astype(int)
        hi = np.ceil(points.max(axis=1)).astype(int)
        x0, y0 = lo.min(axis=0)
        x1, y1 = hi.max(axis=0)
        local = np.zeros((y1 - y0, x1 - x0), dtype=bool)
        for (a, b, c), (left, bottom), (right, top) in zip(points, lo, hi):
            u, v = b - a, c - a
            det = u[0] * v[1] - u[1] * v[0]
            if abs(det) <= 2e-12 * width * height:
                continue
            dx = np.arange(left, right) + 0.5 - a[0]
            # Bound scratch space even for triangles spanning the whole atlas.
            for r in range(bottom, top, 128):
                end = min(top, r + 128)
                dy = np.arange(r, end)[:, None] + 0.5 - a[1]
                s = (dx * v[1] - dy * v[0]) / det
                t = (dy * u[0] - dx * u[1]) / det
                inside = (s >= 0) & (t >= 0) & (s + t <= 1)
                local[r - y0 : end - y0, left - x0 : right - x0] |= inside
        expected[y0:y1, x0:x1] |= local
        missing = local & ~mask[y0:y1, x0:x1]
        objects.append({
            "name": name,
            "expected_texels": int(local.sum()),
            "missed_texels": int(missing.sum()),
        })
    misses = expected & ~mask
    return {
        "resolution": [width, height],
        "expected_texels": int(expected.sum()),
        "hit_texels": int((expected & mask).sum()),
        "missed_texels": int(misses.sum()),
        "hits_outside_uv": int((mask & ~expected).sum()),
        "objects": objects,
    }


def check_domain(objects, material_pattern, layer_name, array, mask=None):
    """Combine base polygon corners across selected meshes in the same paint domain."""
    parts, faces, ends, names = [], [], [], []
    end = 0
    for obj in objects:
        mesh = obj.data
        slots = [
            i
            for i, slot in enumerate(obj.material_slots)
            if material_pattern.search(slot.material.name if slot.material else "")
        ]
        if not obj.material_slots and material_pattern.search(""):
            slots = [0]
        if not slots:
            continue
        mesh.calc_loop_triangles()
        polygons = array(mesh.loop_triangles, "polygon_index", 1, np.int32).ravel()
        materials = array(mesh.polygons, "material_index", 1, np.int32).ravel()
        use = np.isin(materials[polygons], slots)
        if not use.any():
            continue
        layer = (
            mesh.uv_layers.get(layer_name)
            if layer_name
            else next((uv for uv in mesh.uv_layers if uv.active_render), None)
        )
        if layer is None:
            raise ValueError(f"No requested UV layer on {obj.name} in this domain")
        coords = array(layer.uv, "vector", 2, np.float32)
        corners = array(mesh.loop_triangles, "loops", 3, np.int32)[use]
        parts.append(coords[corners])
        faces.append(polygons[use])
        end += len(corners)
        ends.append(end)
        names.append(obj.name)
    if not parts:
        raise ValueError("No base triangles in the requested material domain")
    result = intersections(np.concatenate(parts))

    def address(k):
        i = int(np.searchsorted(ends, k, side="right"))
        offset = ends[i - 1] if i else 0
        return {"object": names[i], "polygon": int(faces[i][k - offset])}

    result["examples"] = [[address(a), address(b)] for a, b in result["examples"]]
    result["material_regex"] = material_pattern.pattern
    result["layer"] = layer_name or "active render UV per mesh"
    if mask is not None:
        result["bake_coverage"] = bake_coverage(parts, names, mask)
    return result
