import json
from contextlib import contextmanager

import bpy
import numpy as np
from mathutils import Vector

from line_art import color_edges, contours, draw, enlarged, even, labelled, length
from sheet_view import pixels, reach_of, save_picture, tree_of
from toon_materials import Graph, plug

RED, BLUE = (0.9, 0.05, 0.05), (0.05, 0.3, 0.9)
CREASE = np.cos(np.radians(50))
ACCEPTED = 3


@contextmanager
def without_ink(objects):
    shells = [m for obj in objects for m in obj.modifiers if m.name == "Outline" and m.show_viewport]
    for shell in shells:
        shell.show_viewport = False
    bpy.context.view_layer.update()
    try:
        yield bpy.context.evaluated_depsgraph_get()
    finally:
        for shell in shells:
            shell.show_viewport = True
        bpy.context.view_layer.update()


def flat(view, points):
    across = points @ np.array(view.right)
    return np.stack([across / view.unit + view.sheet["axis_x"], view.sheet["ground_y"] - points[:, 2] / view.unit], axis=1)


class Shape:
    def __init__(self, obj, deps):
        ev = obj.evaluated_get(deps)
        mesh = ev.to_mesh()
        points = np.empty(3 * len(mesh.vertices))
        mesh.vertices.foreach_get("co", points)
        matrix = np.array(ev.matrix_world)
        self.points = points.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]
        self.edges = np.empty(2 * len(mesh.edges), int)
        mesh.edges.foreach_get("vertices", self.edges)
        self.edges = self.edges.reshape(-1, 2)
        size, owner_edge = np.empty(len(mesh.polygons), int), np.empty(len(mesh.loops), int)
        mesh.polygons.foreach_get("loop_total", size)
        mesh.loops.foreach_get("edge_index", owner_edge)
        normals = np.empty(3 * len(mesh.polygons))
        mesh.polygons.foreach_get("normal", normals)
        normals = normals.reshape(-1, 3) @ np.linalg.inv(matrix[:3, :3])
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
        face = np.repeat(np.arange(len(size)), size)
        order = np.argsort(owner_edge, kind="stable")
        lone, first, count = np.unique(owner_edge[order], return_index=True, return_counts=True)
        a = np.zeros((len(self.edges), 3))
        b = a.copy()
        self.open = np.ones(len(self.edges), dtype=bool)
        a[lone] = normals[face[order[first]]]
        pair = count == 2
        b[lone[pair]] = normals[face[order[first[pair] + 1]]]
        self.open[lone[pair]] = False
        self.a, self.b = a, b
        self.crease = self.open | ((a * b).sum(axis=1) < CREASE)
        ev.to_mesh_clear()

    def rim(self, view):
        toward = np.array(view.toward)
        keep = self.crease | ((self.a @ toward) * (self.b @ toward) <= 0)
        p = flat(view, self.points)
        a, b = p[self.edges[keep, 0]], p[self.edges[keep, 1]]
        size = np.maximum(np.ceil(np.linalg.norm(b - a, axis=1) / 0.4).astype(int), 1)
        row = np.repeat(np.arange(len(size)), size + 1)
        step = np.arange(len(row)) - np.repeat(np.cumsum(size + 1) - size - 1, size + 1)
        t = (step / size[row])[:, None]
        return a[row] * (1 - t) + b[row] * t


def write(data, path):
    with path.open("x", encoding="utf-8") as fp:
        json.dump(data, fp, indent=1, allow_nan=False, ensure_ascii=False)
        fp.write("\n")


def limit_of(spots, limit_px, own):
    if not own or np.linalg.norm(spots[0] - spots[-1]) > 0.1:
        return limit_px
    return min(limit_px, max(0.5, 0.1 * float(np.ptp(spots, axis=0).min())))


def check_lines(made, claims, accepted, views, path, limit_px, group):
    by_name = {view.name: view for view in views}
    groups = {}
    for part, obj in made:
        groups.setdefault(part, []).append(obj)
    rows = []
    with without_ink([obj for _, obj in made]) as deps:
        for part, objects in groups.items():
            wanted = claims.get(part, [])
            if not wanted:
                continue
            shapes = [Shape(obj, deps) for obj in objects]
            trees = {}
            for name, line, points, slack, own in wanted:
                view = by_name[name]
                if name not in trees:
                    trees[name] = tree_of(np.concatenate([shape.rim(view) for shape in shapes]))
                spots = even(np.array([view.to_pixel(*p) for p in points]), 0.5)
                gap = np.maximum(reach_of(spots, trees[name])[0] - slack / view.unit, 0)
                worst = int(np.argmax(gap))
                reason = accepted.get(part, {}).get(f"{name}/{line}")
                rows.append({
                    "part": part,
                    "line": f"{name}/{line}",
                    "limit_px": round(ACCEPTED * limit_px if reason else limit_of(spots, limit_px, own), 2),
                    **({"accepted": reason} if reason else {}),
                    "p90_px": round(float(np.percentile(gap, 90)), 2),
                    "worst_px": round(float(gap[worst]), 2),
                    "worst_at": view.to_world(*spots[worst]),
                    "unit": round(view.unit, 6),
                })
    write({"limit_px": limit_px, "lines": rows}, path)
    rows.sort(key=lambda r: -r["p90_px"] / r["limit_px"])
    off = [r for r in rows if r["p90_px"] > r["limit_px"]]
    if rows:
        print(f"{group}: {len(rows) - len(off)} of {len(rows)} drawn lines matched within {limit_px:.2g} px. Loosest: " + ", ".join(f'{r["part"]} {r["line"]} {r["p90_px"]} of {r["limit_px"]}' for r in rows[:6]))
    return [f'{r["part"]} leaves {r["line"]}: p90 {r["p90_px"]} px of the {r["limit_px"]} allowed, worst {r["worst_px"]} px at {r["worst_at"]}' for r in off]


def tracer_material():
    material = bpy.data.materials.new("Part numbers")
    graph = Graph(material)
    number = plug(graph.node("ShaderNodeObjectInfo").outputs, "Object Index")
    depth = plug(graph.node("ShaderNodeCameraData").outputs, "View Z Depth")
    graph.finish(graph.node("ShaderNodeCombineXYZ", (0, number), (1, depth)).outputs[0])
    return material


class Stage:
    def __init__(self, objects, numbered=False):
        self.names = [obj.name for obj in objects]
        self.corners = []
        self.numbered = numbered
        if numbered:
            with without_ink(objects) as deps:
                self.scene = self.copy(objects, deps, tracer_material())
        else:
            bpy.context.view_layer.update()
            self.scene = self.copy(objects, bpy.context.evaluated_depsgraph_get(), None)

    def copy(self, objects, deps, surface):
        scene = bpy.data.scenes.new("Outline")
        for number, obj in enumerate(objects, 1):
            ev = obj.evaluated_get(deps)
            mesh = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=surface is None, depsgraph=deps)
            mesh.transform(ev.matrix_world)
            if ev.matrix_world.determinant() < 0:
                mesh.flip_normals()
            if surface is not None:
                mesh.materials.clear()
                mesh.materials.append(surface)
            twin = bpy.data.objects.new("Outline", mesh)
            twin.pass_index = number
            scene.collection.objects.link(twin)
            self.corners += [ev.matrix_world @ Vector(c) for c in ev.bound_box]
        camera = bpy.data.objects.new("Outline", bpy.data.cameras.new("Outline"))
        scene.collection.objects.link(camera)
        scene.camera = camera
        camera.data.type = "ORTHO"
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.max_bounces = 0
        scene.cycles.transparent_max_bounces = 16
        scene.cycles.pixel_filter_type = "BOX"
        scene.cycles.use_denoising = False
        scene.view_settings.view_transform = "Standard"
        scene.render.film_transparent = True
        scene.render.resolution_percentage = 100
        image = scene.render.image_settings
        image.color_mode = "RGBA"
        if surface is None:
            scene.cycles.samples = 9
            image.file_format = "PNG"
        else:
            scene.cycles.samples = 1
            scene.cycles.filter_width = 0.01
            image.file_format, image.color_depth = "OPEN_EXR", "32"
        return scene

    def shoot(self, view, box, zoom, path):
        scene = self.scene
        x0, y0, x1, y1 = box
        size = x1 - x0, y1 - y0
        scale = max(size) * view.unit
        across, up = view.place((x0 + x1) / 2, (y0 + y1) / 2)
        depth = [c.dot(view.toward) for c in self.corners]
        room = max(max(depth) - min(depth), scale)
        camera = scene.camera
        camera.data.ortho_scale = scale
        camera.data.clip_start, camera.data.clip_end = room * 0.01, room * 4
        camera.location = view.right * across + Vector((0, 0, up)) + view.toward * (max(depth) + room)
        camera.rotation_euler = (-view.toward).to_track_quat("-Z", "Y").to_euler()
        scene.render.resolution_x, scene.render.resolution_y = (n * zoom for n in size)
        scene.render.filepath = str(path.absolute())
        if "FINISHED" not in bpy.ops.render.render(scene=scene.name, write_still=True):
            raise RuntimeError("Outline render failed")
        found = pixels(path)
        path.unlink()
        if not self.numbered:
            return found
        numbers = np.where(found[..., 3] > 0.5, np.rint(found[..., 0]), 0).astype(int)
        return numbers, np.where(numbers > 0, found[..., 1], np.inf)


def panels(view, stage, box, path, limit_px=None):
    x0, y0, x1, y1 = box
    zoom = int(np.clip(round(1000 / max(x1 - x0, y1 - y0)), 1, 16))
    painted = stage.shoot(view, box, zoom, path.with_name(f"{path.stem}-model.png"))
    a, b = x0 - view.box[0], y0 - view.box[1]
    drawn = np.clip(enlarged(view.picture[b : b + y1 - y0, a : a + x1 - x0, :3], zoom), 0, 1)
    alpha = painted[..., 3:]
    plain = painted[..., :3] * alpha + (1 - alpha)
    lined = (painted[..., :3] * 0.75 + 0.25) * alpha + (1 - alpha)
    thick = max(1, round(zoom / 4))
    for kind, points in view.drawing():
        draw(lined, (points - (a, b)) * zoom, RED if kind == "outline" else BLUE, thick + (kind == "outline"))
    gap = np.full((len(drawn), max(6, zoom), 3), 0.6)
    save_picture(np.concatenate([drawn, gap, plain, gap, lined], axis=1), path)


def show(objects, views, folder, closes, limit_px, margin=8):
    stage = Stage(objects)
    corners = np.array([list(c) for c in stage.corners])
    for view in views:
        spots = flat(view, corners)
        low = np.maximum(np.floor(spots.min(axis=0)).astype(int) - margin, view.box[:2])
        high = np.minimum(np.ceil(spots.max(axis=0)).astype(int) + margin, view.box[2:])
        if (high - low > 4).all():
            panels(view, stage, (*low.tolist(), *high.tolist()), folder / f"{view.name}.png")
    by_name = {view.name: view for view in views}
    for number, (name, a0, a1, z0, z1) in enumerate(closes, 1):
        view = by_name[name]
        spots = np.array([view.to_pixel(a, z) for a in (a0, a1) for z in (z0, z1)])
        low = np.maximum(np.floor(spots.min(axis=0)).astype(int), view.box[:2])
        high = np.minimum(np.ceil(spots.max(axis=0)).astype(int), view.box[2:])
        panels(view, stage, (*low.tolist(), *high.tolist()), folder / f"close-{number}-{name}.png")


def edges_of(numbers, depth, zoom, jump):
    spots, owners = [], []
    for axis in (0, 1):
        a, b = (np.take(numbers, range(k, numbers.shape[axis] - 1 + k), axis=axis) for k in (0, 1))
        p, q = (np.take(depth, range(k, numbers.shape[axis] - 1 + k), axis=axis) for k in (0, 1))
        with np.errstate(invalid="ignore"):
            step = np.nan_to_num(np.abs(p - q), nan=np.inf)
        wide = np.moveaxis(np.pad(step, [(1, 1) if k == axis else (0, 0) for k in (0, 1)], constant_values=np.inf), axis, 0)
        slope = np.moveaxis(np.minimum(wide[:-2], wide[2:]), 0, axis)
        cut = (a != b) | ((step > jump) & (step / 3 > np.where(np.isfinite(slope), slope, 0)))
        y, x = np.nonzero(cut)
        owner = np.where(p[y, x] <= q[y, x], a[y, x], b[y, x])
        spot = np.stack([x + (1.0 if axis else 0.5), y + (0.5 if axis else 1.0)], axis=1)
        keep = owner > 0
        spots.append(spot[keep] / zoom)
        owners.append(owner[keep])
    return np.concatenate(spots), np.concatenate(owners)


def inside_frame(view, points):
    height, width = view.mask.shape
    x, y = points.T
    return (x > 1) & (y > 1) & (x < width - 1) & (y < height - 1) & view.kept(points)


def worn(mask, reach):
    for axis in (0, 1):
        run = np.cumsum(np.pad(mask.astype(int), [(reach + 1, reach) if k == axis else (0, 0) for k in (0, 1)]), axis=axis)
        ahead, behind = (np.take(run, range(k, mask.shape[axis] + k), axis=axis) for k in (2 * reach + 1, 0))
        mask = ahead - behind == 2 * reach + 1
    return mask


def patches_off(view, numbers, zoom, limit_px):
    drawn, made = enlarged(view.field, zoom) >= 0.5, numbers > 0
    skipped = np.repeat(np.repeat(view.ignored, zoom, axis=0), zoom, axis=1)
    reach, found = int(np.ceil(limit_px * zoom)), []
    for word, mask in (("missing", drawn & ~made), ("extra", made & ~drawn)):
        names = labelled(worn(mask & ~skipped, reach))
        for name in np.unique(names[names >= 0]):
            y, x = np.nonzero(names == name)
            size = (np.array([np.ptp(x), np.ptp(y)]) + 1 + 2 * reach) / zoom
            k = len(x) // 2
            found.append({"kind": word, "size_px": size.round(1).tolist(), **view.to_world(x[k] / zoom + view.box[0], y[k] / zoom + view.box[1])})
    return sorted(found, key=lambda r: -r["size_px"][0] * r["size_px"][1])


def missing_lines(view, picture, zoom, limit_px):
    edges = color_edges(picture, 0.55 * zoom, 0.02 / zoom, 0.05 / zoom, 3 * zoom)
    if not edges:
        return []
    tree = tree_of(np.concatenate([even(p, 1.0) for p in edges]) / zoom)
    found = []
    for kind, line in view.drawing():
        if kind == "outline" or length(line) < 8:
            continue
        gap = reach_of(even(line, 0.5), tree)[0]
        near = float((gap <= 1.5 * limit_px).mean())
        if near < 0.5:
            u, v = line[len(line) // 2] + view.box[:2]
            found.append({"length_px": round(length(line), 1), "reached": round(near, 2), **view.to_world(u, v)})
    return sorted(found, key=lambda r: -r["length_px"] * (1 - r["reached"]))[:15]


def covered(claims, view, shown, drawn, limit_px):
    shown, drawn, found = tree_of(shown), tree_of(drawn), []
    for part, wanted in claims.items():
        for name, line, points, slack, _ in wanted:
            if name != view.name:
                continue
            run = even(np.array([view.to_pixel(*p) for p in points]), 0.5) - view.box[:2]
            run = run[inside_frame(view, run)]
            if not len(run):
                continue
            lost = (reach_of(run, shown)[0] > 2 * limit_px + slack / view.unit) & (reach_of(run, drawn)[0] <= limit_px)
            turns = np.flatnonzero(np.diff(np.concatenate([[0], lost, [0]]).astype(int)))
            if not len(turns):
                continue
            k = int(np.argmax(turns[1::2] - turns[::2]))
            first, last = turns[2 * k], turns[2 * k + 1]
            if (last - first) * 0.5 > 4 * limit_px:
                found.append((part, line, (last - first) * 0.5, view.to_world(*(run[(first + last) // 2] + view.box[:2]))))
    return found


def compare(made, views, folder, limit_px, accepted, figure, claims):
    objects, owner = [obj for _, obj in made], {obj.name: part for part, obj in made}
    painted, numbered = Stage(objects), Stage(objects, True)
    reports, wrong, seen, allowed = {}, [], set(), {}

    def judge(text, key, part=None):
        reason = (figure if part is None else accepted.get(part, {})).get(key)
        if reason:
            allowed.setdefault((part, key), f"{text}. Reason: {reason}")
        else:
            wrong.append(text + f' ["{key}"]')

    for view in views:
        room = 2 if view.entry.get("check_only") else 1
        zoom = int(np.clip(round(1500 / max(view.mask.shape)), 2, 6))
        picture = painted.shoot(view, view.box, zoom, folder / f"{view.name}-painted.png")
        numbers, depth = numbered.shoot(view, view.box, zoom, folder / f"{view.name}.exr")
        lines = view.drawing()
        outer = np.concatenate([even(p, 0.5) for kind, p in lines if kind == "outline"])
        drawn = np.concatenate([even(p, 0.5) for _, p in lines])
        outer = outer[inside_frame(view, outer)]
        model = [(p - 1) / zoom for p in contours(np.pad((numbers > 0).astype(float), 1))]
        rim = np.concatenate([even(p, 0.5) for p in model])
        rim = rim[inside_frame(view, rim)]
        spots, owners = edges_of(numbers, depth, zoom, 0.004 * view.height)
        keep = inside_frame(view, spots)
        spots, owners = spots[keep], owners[keep]
        gap = reach_of(spots, tree_of(drawn))[0]
        rim_gap, out_gap = reach_of(rim, tree_of(outer))[0], reach_of(outer, tree_of(rim))[0]
        parts = {}
        for number in np.unique(owners):
            own = owners == number
            total, where = gap[own], spots[own]
            if len(total) < 4 * zoom:
                continue
            worst = int(np.argmax(total))
            row = {"p90_px": round(float(np.percentile(total, 90)), 2), "worst_px": round(float(total[worst]), 2)}
            row["worst_at"] = view.to_world(*(where[worst] + view.box[:2]))
            parts[painted.names[number - 1]] = row
            if row["p90_px"] > 2 * room * limit_px:
                name = painted.names[number - 1]
                judge(f'{name} shows an edge the {view.name} view does not have: p90 {row["p90_px"]} px, worst {row["worst_px"]} px at {row["worst_at"]}', f"edges in {view.name}", owner[name])
        for part, line, size, place in covered(claims, view, spots, drawn, room * limit_px):
            judge(f"{part} is covered where the {view.name} view shows it: {size:.0f} px of {view.name}/{line} have no visible edge near {place}", f"covered {view.name}/{line}", part)
        far = int(np.argmax(out_gap))
        outline = {
            "p90_px": round(float(np.percentile(rim_gap, 90)), 2),
            "reached": round(float((out_gap <= room * limit_px).mean()), 4),
            "farthest_px": round(float(out_gap[far]), 2),
            "farthest_at": view.to_world(*(outer[far] + view.box[:2])),
        }
        if outline["reached"] < 0.95 or outline["p90_px"] > room * limit_px:
            judge(f"the figure leaves the outline of the {view.name} view: {outline}", f"outline in {view.name}")
        patches = patches_off(view, numbers, zoom, room * limit_px)
        if patches:
            judge(f"the figure and the {view.name} view cover different areas, largest first: {json.dumps(patches[:6])}", f"areas in {view.name}")
        seen |= {painted.names[n - 1] for n, c in zip(*np.unique(numbers[numbers > 0], return_counts=True)) if c > 2 * zoom}
        alpha = picture[..., 3:]
        missing = missing_lines(view, picture[..., :3] * alpha + 1 - alpha, zoom, limit_px)
        reports[view.name] = {"outline": outline, "areas": patches, "parts": parts, "drawn_but_missing": missing}
        print(json.dumps({"view": view.name, "outline": outline, "longest_missing_lines": missing[:5]}))
    unseen = [name for name in painted.names if name not in seen]
    write({"limit_px": limit_px, "views": reports, "accepted": list(allowed.values()), "never_seen": unseen}, folder / "report.json")
    if unseen:
        print("No view shows: " + ", ".join(unseen))
    return wrong, list(allowed.values())
