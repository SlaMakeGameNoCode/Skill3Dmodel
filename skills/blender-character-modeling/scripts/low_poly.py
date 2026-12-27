"""Optional small-mesh checks for blender_review. Work on disposable BMesh copies."""

import csv
import math

import bmesh


def balanced_ring_scale(sides):
    """Equalize the radial errors at vertices and edge midpoints of a circular LOW ring."""
    if type(sides) is not int or sides<3:
        raise ValueError("Use an integer of at least three sides")
    return 2.0/(1.0+math.cos(math.pi/sides))


def islands(mesh):
    """Count UV components connected across a mesh edge with both endpoints equal."""
    layer = next((uv for uv in mesh.uv_layers if uv.active_render), None)
    if layer is None:
        return None
    parents = list(range(len(mesh.polygons)))

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    owner = {}
    for face in mesh.polygons:
        indices = face.loop_indices
        prev = indices[-1]
        for i in indices:
            a, b = mesh.loops[prev], mesh.loops[i]
            u, v = tuple(layer.uv[prev].vector), tuple(layer.uv[i].vector)
            key = (a.edge_index, u, v) if a.vertex_index < b.vertex_index else (a.edge_index, v, u)
            neighbor = owner.setdefault(key, face.index)
            parents[root(face.index)] = root(neighbor)
            prev = i
    return len({root(i) for i in range(len(parents))})


def inspect(base, evaluated):
    bm = bmesh.new()
    try:
        bm.from_mesh(evaluated)
        return {
            "base_quads": sum(p.loop_total == 4 for p in base.polygons),
            "base_uv_islands": islands(base),
            "evaluated_tri_faces": sum(len(f.verts) == 3 for f in bm.faces),
            "evaluated_quads": sum(len(f.verts) == 4 for f in bm.faces),
            "evaluated_ngons": sum(len(f.verts) > 4 for f in bm.faces),
            "non_manifold_vertices": sum(not v.is_manifold for v in bm.verts),
            "non_manifold_edges": sum(not e.is_manifold for e in bm.edges),
            "inconsistent_edges": sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
            "loose_vertices": sum(not v.link_faces for v in bm.verts),
        }
    finally:
        bm.free()


def summarize(rows, target):
    detail = [row["low_poly"] for row in rows]
    sums = {key: sum(d[key] or 0 for d in detail) for key in detail[0]}
    total = sum(r["evaluated_triangles"] for r in rows)
    return {
        "totals": sums,
        "target_triangles": target,
        "delta_triangles": total - target if target is not None else None,
        "objects_without_base_uv": [r["name"] for r in rows if r["low_poly"]["base_uv_islands"] is None],
    }


def write_parts(path, rows):
    columns = ["name", "base_vertices", "base_polygons", "base_triangles", "evaluated_triangles"]
    columns.extend(rows[0]["low_poly"])
    columns.extend(["zero_area_triangles", "boundary_edges", "loose_edges"])
    with path.open("x", encoding="utf-8-sig", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, **row["low_poly"]})
