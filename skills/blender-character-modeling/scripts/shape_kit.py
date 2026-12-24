import json
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

import soundness
from blender_review import array
from drawn_curves import Drawing
from face_lines import Face
from head_cage import dense_head, fitted, head, scalp
from head_check import MOVED, base_mesh, moved, on_face
from section_loft import Cage, add_cap, ball, distance_along, fit_limit, grid_normals, lay_out, loft, mirrored, pack, slab, surface
from steps import require
from surface_parts import Heights, Host, band, disc, edge_line, expanded, fill, plate, spots_of, strip, two_views, unit
from toon_materials import draw_outline, ink, toon

ROWS = {
    "x": "[x, low z, high z, front y, back y]",
    "y": "[y, x0, x1, low z, high z]",
    "z": "[z, half width, front y, back y], [z, x0, x1, y0, y1]",
}


def section(row, axis="z"):
    row = np.asarray(row, float)
    if row.shape == (4, 3):
        return row
    if row.shape == (4,) and axis == "z":
        z, half, front, back = row
        row = np.array([z, -half, half, front, back])
    if row.shape != (5,):
        raise ValueError(f"A section along {axis} is {ROWS[axis]} or four points: outer, front, inner, back")
    at, a0, a1, b0, b1 = row
    a, b = (a0 + a1) / 2, (b0 + b1) / 2
    spots = np.array([[at, a1, b], [at, a, b0], [at, a0, b], [at, a, b1]])
    return spots[:, {"x": [0, 2, 1], "y": [1, 0, 2], "z": [1, 2, 0]}[axis]]


def ring(row, around, power=2.0, axis="z"):
    outer, front, inner, back = section(row, axis)
    a = np.asarray(around, float) if np.ndim(around) else np.arange(around) / around * 2 * np.pi
    c, s = np.cos(a), np.sin(a)
    c, s = np.sign(c) * np.abs(c) ** (2 / power), np.sign(s) * np.abs(s) ** (2 / power)
    middle, wide, deep = (outer + inner) / 2, (outer - inner) / 2, (front - back) / 2
    return middle + wide * c[:, None] + deep * s[:, None] + ((front + back) / 2 - middle) * (s**2)[:, None]


def smooth_rows(grid, count):
    closed = np.concatenate([grid, grid[:, :1]], axis=1)
    return surface(closed, count, closed.shape[1])[:, :-1]


def tube(rows, around=24, along=16, power=2.0, thickness=0.0, start=False, end=False, axis="z"):
    if axis not in ROWS:
        raise ValueError(f"axis is one of {sorted(ROWS)}")
    powers = np.broadcast_to(np.asarray(power, float), len(rows))
    grid = np.stack([ring(row, around, p, axis) for row, p in zip(rows, powers)])
    grid = (smooth_rows(grid, along) if along else grid).transpose(1, 0, 2)
    normal = np.cross(np.roll(grid, -1, axis=0) - np.roll(grid, 1, axis=0), np.gradient(grid, axis=1))
    run = grid
    if (normal * (grid - grid.mean(axis=0, keepdims=True))).sum() < 0:
        grid, normal, start, end = grid[:, ::-1], -normal[:, ::-1], end, start
    normal /= np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-12)
    cage = slab(grid, grid - normal * thickness if thickness else None, closed=True)
    cage.grid, cage.closed = run, True
    ids = np.arange(grid.shape[0] * grid.shape[1]).reshape(grid.shape[:2])
    for wanted, row, near in ((start, 0, 1), (end, -1, -2)):
        if wanted:
            close_end(cage, ids[:, row], grid[:, row].mean(axis=0) - grid[:, near].mean(axis=0))
    return cage


def close_end(cage, rim, out):
    p = cage.points[rim] - cage.points[rim].mean(axis=0)
    first, out = p[0] / np.linalg.norm(p[0]), out / np.linalg.norm(out)
    turn = np.cross(p, np.roll(p, -1, axis=0)).sum(axis=0) @ out
    add_cap(cage, rim if turn > 0 else rim[::-1], False, (first, np.cross(out, first)))


def hoop(line, radius, around=8):
    line = np.asarray(line, float)
    line = line[:-1] if np.allclose(line[0], line[-1]) else line
    if len(line) < 3:
        raise ValueError("A hoop needs at least three points of its closed center line")
    way = unit(np.roll(line, -1, axis=0) - np.roll(line, 1, axis=0))
    out = unit(np.cross(way, np.cross(line - line.mean(axis=0), way).sum(axis=0)))
    up = np.cross(out, way)
    wide = np.broadcast_to(np.asarray(radius, float), len(line))
    a = np.arange(around) / around * 2 * np.pi
    points = line[:, None] + wide[:, None, None] * (np.cos(a)[:, None] * out[:, None] + np.sin(a)[:, None] * up[:, None])
    u = distance_along(np.vstack([line, line[:1]]))
    v = np.linspace(0, 2 * np.pi * wide.mean(), around + 1)
    ids = np.arange(len(line) * around).reshape(len(line), around)
    cage = Cage(points.reshape(-1, 3), [], [])
    for i in range(len(line)):
        k = (i + 1) % len(line)
        for j in range(around):
            m = (j + 1) % around
            cage.faces.append((int(ids[i, j]), int(ids[k, j]), int(ids[k, m]), int(ids[i, m])))
            cage.uvs.append(np.array([[u[i], v[j]], [u[i + 1], v[j]], [u[i + 1], v[j + 1]], [u[i], v[j + 1]]]))
    cage.islands.append(range(len(cage.faces)))
    return cage


def cloth(controls, rows=24, columns=12, thickness=0.0, flip=False):
    grid = surface(np.asarray(controls, float), rows, columns)
    turned = grid[:, ::-1] if flip else grid
    cage = slab(turned, turned - grid_normals(turned) * thickness if thickness else None)
    cage.grid = grid
    return cage


def edge_of(cage, edge, inset=0.0, start=0.0, stop=1.0):
    if cage.grid is None:
        raise ValueError("edge_of takes a cloth, a tube or a loft")
    if not cage.closed:
        return edge_line(cage.grid, edge, inset, start, stop)
    first, last = cage.grid[:, [0, -1], 2].mean(axis=0)
    rims = {"start": "left", "end": "right", "top": "right" if last > first else "left", "bottom": "left" if last > first else "right"}
    if edge not in rims:
        raise ValueError(f"The rims of a tube are {sorted(rims)}")
    return edge_line(np.concatenate([cage.grid, cage.grid[:1]]), rims[edge], inset, start, stop)


def raw(points, faces, sharp=()):
    points = np.asarray(points, float)
    faces, uvs = [tuple(int(i) for i in f) for f in faces], []
    for face in faces:
        p = points[list(face)]
        x = (p[1] - p[0]) / max(np.linalg.norm(p[1] - p[0]), 1e-12)
        n = np.cross(p[2] - p[0], p[3] - p[1])
        y = np.cross(n / max(np.linalg.norm(n), 1e-12), x)
        uvs.append(np.stack([(p - p[0]) @ x, (p - p[0]) @ y], axis=1))
    return Cage(points, faces, uvs, [range(k, k + 1) for k in range(len(faces))], list(sharp))


def swollen(cage, amount):
    corners = np.asarray(cage.faces)
    p, total = cage.points[corners], np.zeros_like(cage.points)
    for k in range(4):
        np.add.at(total, corners[:, k], np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1]))
    out = total / np.maximum(np.linalg.norm(total, axis=1, keepdims=True), 1e-12)
    return Cage(cage.points + out * amount, list(cage.faces), list(cage.uvs), list(cage.islands), list(cage.sharp))


def host(*cages):
    return Host([(cage.points, cage.faces) for cage in cages])


def to_object(name, cage, collection, surface, subdivide=1, pen=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(cage.points.tolist(), [], cage.faces)
    mesh.uv_layers.new(name="UV").uv.foreach_set("vector", np.concatenate(cage.uvs).astype(np.float32).ravel())
    mesh.materials.append(surface)
    mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), dtype=bool))
    mesh.update()
    if mesh.validate():
        raise ValueError(f"{name}: Blender rejected part of the mesh")
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    if cage.sharp:
        wanted = {tuple(sorted(edge)) for edge in cage.sharp}
        hard = np.array([tuple(sorted(edge.vertices)) in wanted for edge in mesh.edges])
        mesh.attributes.new("sharp_edge", "BOOLEAN", "EDGE").data.foreach_set("value", hard)
        if subdivide:
            mesh.attributes.new("crease_edge", "FLOAT", "EDGE").data.foreach_set("value", hard.astype(np.float32))
    if subdivide:
        smooth = obj.modifiers.new("Subdivision", "SUBSURF")
        smooth.levels = smooth.render_levels = subdivide
        smooth.boundary_smooth = "PRESERVE_CORNERS"
    if pen:
        draw_outline(obj, *pen)
        if min(cage.ink, default=1) < 1:
            group = obj.vertex_groups.new(name="Ink")
            for amount in sorted(set(cage.ink)):
                group.add([i for i, value in enumerate(cage.ink) if value == amount], amount, "REPLACE")
            obj.modifiers["Outline"].vertex_group = "Ink"
        if cage.bare:
            values = np.zeros(len(mesh.vertices), dtype=np.float32)
            values[list(cage.bare)] = 1
            mesh.attributes.new("bare", "FLOAT", "POINT").data.foreach_set("value", values)
    return obj


def islands(corners, uvs):
    count = len(corners)
    after, ahead = np.roll(corners, -1, axis=1), np.roll(uvs, -1, axis=1)
    swap = (corners > after)[..., None]
    pair = np.where(swap, np.stack([after, corners], axis=2), np.stack([corners, after], axis=2)).reshape(-1, 2)
    spots = np.where(swap, np.concatenate([ahead, uvs], axis=2), np.concatenate([uvs, ahead], axis=2)).reshape(-1, 4)
    keys = np.unique(np.column_stack([pair, np.rint(spots * 1e5)]), axis=0, return_inverse=True)[1].ravel()
    face = np.repeat(np.arange(count), corners.shape[1])
    order = np.argsort(keys, kind="stable")
    same = keys[order[1:]] == keys[order[:-1]]
    joined = np.stack([face[order[:-1]][same], face[order[1:]][same]], axis=1)
    return soundness.shells(count, joined) if len(joined) else np.arange(count)


def seated(points, faces, seat, turn):
    corners = np.array(faces)
    edges = np.sort(np.stack([corners, np.roll(corners, -1, axis=1)], axis=2).reshape(-1, 2), axis=1)
    edges, uses = np.unique(edges, axis=0, return_counts=True)
    rim = np.unique(edges[uses == 1])
    if not len(rim):
        raise ValueError("seat needs a mesh with one open end, such as the wrist of a hand")
    start = points[rim].mean(axis=0)
    way = Vector(points[np.argmax(np.linalg.norm(points - start, axis=1))] - start)
    root, tip = (Vector(p) for p in seat)
    wanted = tip - root
    spin = Matrix.Rotation(np.radians(turn), 3, wanted) @ way.rotation_difference(wanted).to_matrix()
    return (points - start) @ np.array(spin).T * (wanted.length / way.length) + np.array(root)


def bring(path, object, seat=None, turn=0.0):
    with bpy.data.libraries.load(str(path.resolve()), link=False) as (source, target):
        if object not in source.objects:
            raise ValueError(f"{path.name} holds no object {object!r}. It has {sorted(source.objects)}")
        target.objects = [object]
    obj = target.objects[0]
    if obj.type != "MESH" or obj.modifiers or obj.parent:
        raise ValueError(f"{object}: apply its modifiers and clear its parent, so that the mesh stands as it is seen")
    mesh = obj.data
    if len(mesh.polygons) * 4 != len(mesh.loops) or (array(mesh.polygons, "loop_total", 1, np.int32) != 4).any():
        raise ValueError(f"{object}: every face needs four sides. Retopologize it first")
    if not mesh.uv_layers:
        raise ValueError(f"{object}: give it a UV layer")
    matrix = np.array(obj.matrix_basis)
    points = array(mesh.vertices, "co", 3, np.float32).astype(float) @ matrix[:3, :3].T + matrix[:3, 3]
    corners = array(mesh.loops, "vertex_index", 1, np.int32).reshape(-1, 4)
    layer = next((uv for uv in mesh.uv_layers if uv.active_render), mesh.uv_layers[0])
    uvs = array(layer.uv, "vector", 2, np.float32).astype(float).reshape(-1, 4, 2)
    faces = [tuple(int(i) for i in f) for f in corners]
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(mesh)
    if seat:
        points = seated(points, faces, seat, turn)
    label = islands(corners, uvs)
    p = points[corners]
    real = np.linalg.norm(np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1]), axis=1) / 2
    a, b = uvs[:, 2] - uvs[:, 0], uvs[:, 3] - uvs[:, 1]
    flat = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2
    groups = []
    for island in range(label.max() + 1):
        own = np.flatnonzero(label == island)
        uvs[own] *= np.sqrt(real[own].sum() / max(flat[own].sum(), 1e-12))
        groups.append(own.tolist())
    return Cage(points, faces, list(uvs), groups)


class Figure:
    def __init__(self, looks, drawing=None, pen=("#1c1a22", 0.0012), name="HIGH"):
        if not bpy.app.background or bpy.data.filepath:
            raise RuntimeError("Build in a fresh background Blender process")
        if not isinstance(drawing, Drawing):
            raise ValueError('Figure(looks, drawing) takes the curves of the face as well: drawing = Drawing("face-01/curves.json"), written by trace_sheet.py')
        self.steps = require(drawing.path.parent / drawing.study)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.collection = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(self.collection)
        self.looks, self.pen = looks, pen and (ink(pen[0]), pen[1])
        self.objects, self.cages, self.groups = [], {}, {}

    def material(self, look):
        return bpy.data.materials.get(look) or toon(look, self.looks[look])

    def add(self, name, cage, look, mirror=False, outline=True, subdivide=1):
        if name in self.cages:
            raise ValueError(f"Two parts are named {name!r}")
        self.cages[name] = cage
        shown = fit_limit(cage) if subdivide else cage
        pairs = ((f"{name}.L", shown), (f"{name}.R", mirrored(shown))) if mirror else ((name, shown),)
        made = [to_object(label, one, self.collection, self.material(look), subdivide, self.pen if outline else None) for label, one in pairs]
        if cage.marks:
            made[0]["head"] = json.dumps(cage.marks)
        self.groups.setdefault(look, []).append((cage, made))
        self.objects += made
        return cage

    def borrow(self, path, include=None):
        with bpy.data.libraries.load(str(Path(path).resolve()), link=False) as (found, wanted):
            wanted.objects = [name for name in found.objects if include is None or name in include]
        for obj in wanted.objects:
            if obj.type == "MESH":
                self.collection.objects.link(obj)
                self.objects.append(obj)

    def lay_out_uvs(self):
        for group in self.groups.values():
            layout = pack([cage for cage, _ in group])
            for number, (cage, made) in enumerate(group):
                copy = Cage(cage.points, cage.faces, list(cage.uvs), cage.islands)
                lay_out(copy, number, layout)
                for obj, one in zip(made, (copy, mirrored(copy))):
                    obj.data.uv_layers["UV"].uv.foreach_set("vector", np.concatenate(one.uvs).astype(np.float32).ravel())

    def beyond_the_head(self):
        bald = next((obj for obj in self.objects if "head" in obj), None)
        if self.steps is None:
            return [], []
        reasons = self.steps.before_parts()
        if bald is None:
            return reasons, []
        points, checks = base_mesh(bald)[0], self.steps.notes("head")
        far = moved(points, checks[-1]["head"]) if checks and not reasons else 0
        if far > MOVED:
            reasons = [f"Step 7, bald head: it changed by {far:.1%} of the way from chin to eye since it was checked, so look at it again"]
        marks = json.loads(bald["head"])
        return reasons, [obj for obj in self.objects if obj is not bald and not on_face(base_mesh(obj)[0], marks)]

    def save(self, path):
        path = Path(path).resolve()
        bpy.context.view_layer.update()
        reasons, later = self.beyond_the_head()
        unmarked = bool(reasons) and not any("head" in obj for obj in self.objects)
        if unmarked:
            path = path.with_name(f"{path.stem}-unchecked.blend")
        if reasons and later:
            names = sorted({obj.name.removesuffix(".L").removesuffix(".R") for obj in later})
            path = path.with_name(f"{path.stem}-head.blend")
            kept = [[(cage, [obj for obj in made if obj not in later]) for cage, made in group] for group in self.groups.values()]
            self.groups = {look: [(cage, made) for cage, made in group if made] for look, group in zip(self.groups, kept)}
            self.groups = {look: group for look, group in self.groups.items() if group}
            self.objects = [obj for obj in self.objects if obj not in later]
            for obj in later:
                bpy.data.objects.remove(obj)
        if path.exists():
            raise ValueError(f"{path.name} exists. Save every attempt under its own name")
        self.lay_out_uvs()
        bpy.ops.wm.save_as_mainfile(filepath=str(path))
        print(f"{path.name}: {len(self.objects)} meshes, {sum(len(obj.data.polygons) for obj in self.objects)} quads")
        if unmarked:
            run = self.steps.on_model("head_check", "--head", "NAME", "--levels", "CHIN,MOUTH,NOSE,EYE,BROW", "--out", path.parent / f"{path.stem}-check", model=path)
            print(
                f"Not yet, so this build is called {path.name}. {reasons[0].partition(' Run on the file')[0]}\nNo head built by head(face) is in it. Build it that way, or check the one you built: {run}\n"
                f"A character without a human face takes the line `- none: ` and why, under Bald head in {self.steps.items}. The user reads it",
                flush=True,
            )
            raise SystemExit(1)
        if reasons:
            run = self.steps.on_model("head_check", "--out", path.parent / f"{path.stem}-check", model=path)
            note = f"Not yet. The hair and everything after it wait for the step named below, so {path.name} holds the head and what lies on the face. {len(names)} parts are left out, first {', '.join(names[:4])}.\n" if later else ""
            fresh = "copy the code" in reasons[0] or "Still empty" in reasons[0]
            print(note + reasons[0].partition(" Run on the file")[0] + ("" if fresh else f"\nCheck this file: {run}"), flush=True)
            if later:
                raise SystemExit(1)
        elif self.steps:
            print(self.steps.closing())
