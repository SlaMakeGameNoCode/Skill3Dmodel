import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from drawn_curves import Drawing, named
from face_lines import Face
from head_cage import dense_head, fitted, head, scalp
from inventory import GROUPS
from mesh_check import FLOW, SOUND, bring, check_mesh, show_mesh, topology
from outline_match import check_lines, compare, show
from section_loft import ball, fit_limit, lay_out, loft, mirrored, pack, sheet
from surface_parts import Host, band, disc, edge_line, expanded, plate, spots_of, strip, two_views
from toon_materials import draw_outline, ink, linear, toon

COMMON = {
    "name", "item", "mirror", "material", "subdivide", "high", "low", "guide", "outline", "assumed", "like", "grow", "follows", "accept",
}
KINDS = {
    "loft": {
        "front", "side", "path", "depth", "power", "around", "rings", "joints", "at", "span",
        "start", "end", "round_start", "round_end", "twist", "opening", "opening_side", "thickness", "lower", "upper", "extend",
    },
    "sheet": {"sheet", "rows", "columns", "thickness", "flip"},
    "ball": {"ball", "radius", "divisions"},
    "head": {"head", "under", "gap", "human", "socket", "lips", "bumps", "cells", "rings"},
    "scalp": {"scalp", "gap", "thickness", "hairline", "columns", "rows"},
    "band": {
        "band", "on", "thickness", "lift", "root", "layer", "crown", "taper", "across", "segments", "corners", "flip", "bulge",
        "sweep", "tilt", "extend", "depth",
    },
    "strip": {
        "strip", "on", "view", "width", "thickness", "segments", "across", "lift", "sink",
        "crown", "shift", "corners", "closed", "follow",
    },
    "plate": {"plate", "on", "view", "thickness", "spacing", "offset", "sink", "crown", "corners"},
    "mesh": {"mesh", "object", "seat", "turn"},
}
FACE_EDGES = ("profile", "throat", "nape", "jaw", "neck", "eye", "mouth", "mouth_side", "ear", "ear_front")
BUILT_BY_HEAD = {"profile", "throat", "nape", "jawline", "jaw", "neck", "eye_side", "mouth", "mouth_side", "ear", "ear_front"}


def close_up(text):
    name, *numbers = text.split(",")
    if len(numbers) != 4:
        raise argparse.ArgumentTypeError("Expected VIEW,ACROSS0,ACROSS1,Z0,Z1")
    return name, *map(float, numbers)


def parse_args():
    p = argparse.ArgumentParser(description="Build quad parts from the lines drawn over a sheet, then hold them against those lines.")
    p.add_argument("--parts", type=Path, required=True, help="JSON with the drawing and one entry per part")
    p.add_argument("--out", type=Path, required=True, help="New .blend. The comparison goes into a new directory beside it")
    p.add_argument("--level", choices=("high", "low", "both"), default="high")
    p.add_argument("--final", action="store_true", help="Hold every visible edge and the whole outline against the drawing")
    p.add_argument("--close", type=close_up, action="append", default=[], metavar="VIEW,A0,A1,Z0,Z1", help="Show one more area enlarged")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    if not bpy.app.background or bpy.data.filepath:
        p.error("Run in a fresh background Blender process without opening a .blend")
    args.check = args.out.with_name(f"{args.out.stem}-check")
    for path in (args.out, args.check):
        if path.exists() or path.is_symlink():
            p.error(f"{path.name} exists. Name a new .blend")
    if args.out.suffix != ".blend":
        p.error("--out must be a new .blend path")
    return args


def sides(name):
    stem = name[:-2] if name.endswith((".L", ".R")) else name
    first = name[-2:] if name.endswith((".L", ".R")) else ".L"
    return [stem + first, stem + (".R" if first == ".L" else ".L")]


def kind_of(part):
    return next((kind for kind in KINDS if kind in part and kind != "loft"), "loft")


def lines_of(part):
    kind = kind_of(part)
    found = list(part.get("follows", []))
    if part.get("like"):
        return found
    if kind == "head":
        return found + list(part["head"].values())
    if kind in ("scalp", "mesh"):
        return found
    values = [part.get(k) for k in ("front", "side", "opening", "lower", "upper")] if kind == "loft" else [part[kind]]
    for value in values:
        if named(value):
            found += [value] if isinstance(value, str) else value
    return found


def read_parts(path):
    with path.open(encoding="utf-8") as fp:
        spec = json.load(fp)
    parts = spec.get("parts")
    if not isinstance(parts, list) or not parts:
        raise ValueError('Expected {"drawing": "...", "parts": [...]} with at least one part')
    if "drawing" not in spec:
        raise ValueError('Trace the sheet with trace_sheet.py first, then name its curves.json as "drawing"')
    by_name = {part.get("name"): part for part in parts}
    names, ready = set(), []
    for part in parts:
        name = part.get("name")
        if not isinstance(name, str) or not name:
            raise ValueError(f"Every part needs its own name, check {name!r}")
        if part.get("like"):
            if part["like"] not in by_name:
                raise ValueError(f"{name}: no part is named {part['like']!r}")
            part = {**{k: v for k, v in by_name[part["like"]].items() if k not in ("guide", "assumed", "low", "high")}, **part}
        if part.get("mirror", False) not in (False, True, "unique"):
            raise ValueError(f'{name}: mirror takes true for two sides on one UV, or "unique" for a UV of their own')
        for side in sides(name) if part.get("mirror") else (name,):
            if side in names:
                raise ValueError(f"Two parts are named {side!r}")
            names.add(side)
        allowed = COMMON | KINDS[kind_of(part)]
        low = part.get("low", {})
        extra = (set(part) - allowed) | (set(low or {}) - (allowed - {"name", "mirror", "high", "low"}))
        if extra:
            raise ValueError(f"{name}: unknown keys {sorted(extra)}. Allowed: {sorted(allowed)}")
        if part.get("high", True) is not True and (part["high"] is not False or low is False):
            raise ValueError(f"{name}: high only takes false, for a part of the light version alone")
        if kind_of(part) == "loft" and not {"front", "side"} <= set(part):
            raise ValueError(f"{name}: give a front and a side")
        if not lines_of(part) and kind_of(part) != "scalp" and not part.get("assumed"):
            raise ValueError(f'{name}: name the drawn lines this part follows, or say in "assumed" why the drawing cannot show its shape')
        if not isinstance(part.get("accept", {}), dict) or not all(isinstance(v, str) and v for v in part.get("accept", {}).values()):
            raise ValueError(f'{name}: accept gives a reason for each mesh fault or drawn line it allows, such as {{"high_poles": "covered by the collar"}}')
        ready.append(part)
    return {**spec, "parts": ready}


def refined(part):
    kind = kind_of(part)
    if kind == "loft":
        part = {k: v for k, v in part.items() if k not in ("joints", "at", "thickness")}
        return {**part, "around": 96, "rings": 96}
    if kind == "sheet":
        return {**part, "rows": 72, "columns": 72, "thickness": 0}
    if kind == "band":
        return {**part, "across": 12, "segments": 60, "thickness": 0.0001}
    return {**part, "divisions": 24} if kind == "ball" else part


def longer(rows, ends):
    rows = np.asarray(rows, float)
    for end, size in zip((0, -1), ends):
        if not size:
            continue
        order = rows if end else rows[::-1]
        last = order[-1]
        slope = (last - order[-min(4, len(order))])[1:] / (last[0] - order[-min(4, len(order))][0])
        far = last[0] + (size if end else -size)
        edge = last[1:] + slope * (far - last[0])
        if edge[1] - edge[0] < 0.3 * (last[2] - last[1]):
            edge = last[1:]
        rows = np.vstack([rows, [far, *edge]]) if end else np.vstack([[far, *edge], rows])
    return rows


def swollen(cage, amount):
    corners = [cage.points[list(f)] for f in cage.faces]
    total = np.zeros_like(cage.points)
    for f, c in zip(cage.faces, corners):
        total[list(f)] += np.cross(c[2] - c[0], c[-1] - c[1])
    cage.points = cage.points + total / np.maximum(np.linalg.norm(total, axis=1, keepdims=True), 1e-12) * amount
    return cage


class Builder:
    def __init__(self, spec, folder):
        self.drawing = Drawing(folder / spec["drawing"])
        self.parts = {}
        for part in spec["parts"]:
            for n, name in enumerate(sides(part["name"]) if part.get("mirror") else [part["name"]]):
                self.parts[name] = part, bool(n)
        self.shells, self.faces, self.open, self.folder = {}, {}, [], folder
        self.stages = {}
        used, claimed = set(), set()
        self.items = {}
        for part in spec["parts"]:
            plain = {*FLOW, *SOUND, "color", *(f"edges in {view}" for view in self.drawing.views)}
            for key in set(part.get("accept", {})) - plain:
                if "/" not in key:
                    raise ValueError(f"{part['name']}: accept takes one of {sorted(plain)}, a drawn line or \"covered <line>\", not {key!r}")
                self.drawing.entry(key.removeprefix("covered "))
            lines = [line.lstrip("-") for line in lines_of(part)]
            for line in lines:
                try:
                    self.drawing.entry(line)
                except ValueError as error:
                    raise ValueError(f"{part['name']}: {error}") from error
            if kind_of(part) == "head" and not part.get("like"):
                lines = [line.lstrip("-") for line in (*part.get("follows", []), *(line for key, line in part["head"].items() if key in BUILT_BY_HEAD))]
            used |= set() if part.get("guide") else set(lines)
            given = part.get("item", [])
            given = [given] if isinstance(given, str) else list(given)
            unknown = set(given) - set(self.drawing.inventory.items)
            if unknown:
                raise ValueError(f"{part['name']}: the inventory has no item {sorted(unknown)}")
            claimed |= set() if part.get("guide") else set(given)
            owners = given or [owner for line in lines for owner in self.drawing.inventory.owners.get(line, [])]
            if part.get("guide"):
                continue
            if not owners:
                raise ValueError(f'{part["name"]}: say in "item" which item of the inventory it builds')
            self.items[part["name"]] = list(dict.fromkeys(owners))
            self.stages.setdefault(max(self.drawing.inventory.group_of[owner] for owner in owners), []).append(part)
        whole = {f"{word} in {view}" for word in ("outline", "areas") for view in self.drawing.views}
        if set(spec.get("accept", {})) - whole:
            raise ValueError(f"accept of the whole figure takes one of {sorted(whole)}, not {sorted(set(spec['accept']) - whole)}")
        self.left = {k: [] for k in range(len(GROUPS))}
        for name in self.drawing.inventory.solid():
            item = self.drawing.inventory.items[name]
            lines = [f"{view}/{curve}" for view, curves in item.get("outlines", {}).items() for curve in curves]
            lost = [line for line in lines if line not in used]
            if lost or (name not in claimed and not lines):
                self.left[self.drawing.inventory.group_of[name]].append(name + (f" ({', '.join(lost)})" if lost else ""))

    def names(self, name):
        found = [n for n in (name, f"{name}.L", f"{name}.R") if n in self.parts]
        if not found:
            raise ValueError(f"No part is named {name!r}")
        return found[:1] if found[0] == name else found

    def shell(self, name):
        if name not in self.shells:
            if name in self.open:
                raise ValueError(f"{name} sits on itself: {' > '.join([*self.open, name])}")
            self.open.append(name)
            part, turned = self.parts[name]
            if kind_of(part) == "head":
                cage = dense_head(self.face(part), **{k: part[k] for k in ("socket", "lips", "bumps") if k in part})
            else:
                cage = self.cage(refined(part))
            self.shells[name] = mirrored(cage) if turned else cage
            self.open.pop()
        return self.shells[name]

    def face(self, part):
        if part["name"] not in self.faces:
            hair = self.host({"on": part["under"]})[0] if part.get("under") else None
            lines = {key: self.drawing.points(value) for key, value in part["head"].items()}
            face = Face(lines, hair, part.get("gap", 0.01), **part.get("human", {}))
            self.faces[part["name"]] = fitted(face, **{k: part[k] for k in ("socket", "lips", "bumps") if k in part})
        return self.faces[part["name"]]

    def host(self, part):
        on = part.get("on")
        if not on:
            raise ValueError("Name the part this one sits on")
        names = [n for name in ([on] if isinstance(on, str) else on) for n in self.names(name)]
        key = tuple(names)
        if key not in self.shells:
            self.shells[key] = Host([(self.shell(n).points, self.shell(n).faces) for n in names])
        return self.shells[key], names

    def border(self, name, edge):
        part, _ = self.parts[name]
        if kind_of(part) != "sheet" and "opening" not in part:
            raise ValueError(f"{name}: only a sheet or a loft with an opening has an edge to follow")
        points = self.shell(name).points
        columns = 72 if kind_of(part) == "sheet" else 97
        return edge_line(points.reshape(-1, columns, 3), edge["edge"], edge.get("inset", 0.0), edge.get("from", 0.0), edge.get("to", 1.0))

    def loft(self, options):
        span, extend = options.pop("span", None), options.pop("extend", None)
        front, side = options.pop("front"), options.pop("side")
        if extend is not None and (len(extend) != 2 or min(extend) < 0 or not (named(front) and named(side))):
            raise ValueError("extend takes [start, end] lengths for a part whose edges are drawn")
        if options.get("path") == "drawn":
            if not named(front) or not named(side):
                raise ValueError("A drawn path needs two edges in the front view and two in the side view")
            path, front, side = self.drawing.limb(front, side)
            path = np.vstack([path[:1], path[1:-1:3], path[-1:]])
            if extend:
                front, side = (longer(table, extend) + [extend[0], 0, 0] for table in (front, side))
                ends = [path[k] + (path[k] - path[j]) / np.linalg.norm(path[k] - path[j]) * size for k, j, size in ((0, 1, extend[0]), (-1, -2, extend[1]))]
                path = np.vstack([ends[:1] if extend[0] else path[:0], path, ends[1:] if extend[1] else path[:0]])
            options["path"] = path.tolist()
        front = self.drawing.table(front, span) if named(front) else front
        side = self.drawing.table(side, span) if named(side) else side
        if extend and "path" not in options:
            front, side = longer(front, extend), longer(side, extend)
        if named(options.get("opening")):
            options["opening"] = self.drawing.table(options["opening"], span)
        for key in ("lower", "upper"):
            if isinstance(options.get(key), str):
                view = self.drawing.side(options[key])
                options[key] = int(view.startswith("side")), self.drawing.points(options[key])
            elif isinstance(options.get(key), dict):
                (view, line), = options[key].items()
                options[key] = int(view.startswith("side")), line
        return loft(front, side, **options)

    def band(self, options):
        lines = options.pop("band")
        lines = [lines] if isinstance(lines, str) else lines
        on = options.pop("on", None)
        by_side = {}
        for line in lines:
            by_side.setdefault(self.drawing.side(line), []).append(self.drawing.points(line))
        if len(by_side) == 1:
            if on is None and "depth" not in options:
                raise ValueError("A band drawn in one view needs the part it lies on, or a depth. Draw it in two views to place it freely")
            view, drawn = next(iter(by_side.items()))
            return band(drawn, self.host({"on": on})[0] if on else None, view, **options)
        front = next((v for k, v in by_side.items() if k in ("front", "back")), None)
        side = next((v for k, v in by_side.items() if k.startswith("side")), None)
        if front is None or side is None or len(front) != len(side) or len(by_side) != 2:
            raise ValueError("Draw the same edges of the band in a front or back view and in a side view")
        return band([two_views(a, b) for a, b in zip(front, side)], **options)

    def cage(self, part):
        options = {k: v for k, v in part.items() if k not in COMMON}
        kind = kind_of(part)
        if kind == "loft":
            cage = self.loft({**options, "faceted": 0.0 if part.get("subdivide") != 0 else 0.0025 * self.drawing.height})
        elif kind == "ball":
            cage = ball(options.pop("ball"), options.pop("radius"), **options)
        elif kind == "head":
            for key in ("head", "under", "gap", "human"):
                options.pop(key, None)
            cage = head(self.face(part), **options)
        elif kind == "scalp":
            cage = scalp(self.face(self.parts[options.pop("scalp")][0]), **options)
        elif kind == "sheet":
            flip = options.pop("flip", False)
            controls = np.asarray(options.pop("sheet"), float)
            cage = sheet(controls[:, ::-1] if flip else controls, **options)
        elif kind == "band":
            cage = self.band(options)
        elif kind == "mesh":
            cage = bring(self.folder / options.pop("mesh"), **options)
        else:
            host, names = self.host(options)
            options.pop("on")
            view = options.pop("view", None)
            shape = options.pop(kind)
            if isinstance(shape, str):
                view, shape = self.drawing.side(shape), self.drawing.points(shape)
            if kind == "plate":
                if isinstance(shape, dict):
                    shape = disc(shape["center"], shape["radius"], 48)
                    options["corners"] = None
                if view is None:
                    raise ValueError("Name the view the outline was traced in")
                return plate(host, expanded(shape, float(part.get("grow", 0))), view, **options)
            else:
                style = options.get("closed", False), options.get("corners")
                line = self.border(names[0], shape) if isinstance(shape, dict) else spots_of(shape, view, host, *style)
                cage = strip(host, line, **options)
        return swollen(cage, float(part["grow"])) if part.get("grow") else cage

    def build(self, part):
        try:
            return self.cage(part)
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"{part['name']}: {error}") from error

    def claims(self, part):
        if part.get("guide"):
            return []
        beside = part.get("follows", [])
        if kind_of(part) == "head":
            wanted = [part["head"][k] for k in FACE_EDGES if k in part["head"]]
        else:
            wanted = [] if part.get("grow") else [line for line in lines_of(part) if line not in beside]
        both = part.get("mirror") or kind_of(part) == "head"
        lines = {}
        for line in [*wanted, *beside]:
            twin = self.drawing.twin(line)
            for one in [twin] if twin and line.startswith("-") else [line, twin] if twin and both else [line]:
                lines.setdefault(one, line in wanted)
        wide = np.asarray(part.get("width", 0.0), float)
        slack = float((wide[:, -1] if wide.ndim == 2 else wide).max()) / 2 if kind_of(part) == "strip" else 0.0
        found = []
        for line, own in lines.items():
            view, name, curve = self.drawing.entry(line)
            points = np.array(curve["points"], float)
            if own and kind_of(part) == "loft" and part.get("span"):
                points = points[(points[:, 1] >= part["span"][0]) & (points[:, 1] <= part["span"][1])]
            found.append((view, name, points, slack, own))
        return found


def material(name, looks):
    found = bpy.data.materials.get(name)
    if found is None and name in looks:
        found = toon(name, looks[name])
    if found is None:
        found = bpy.data.materials.new(name)
        found.diffuse_color = (0.6, 0.62, 0.66, 1)
    return found


def to_object(name, cage, collection, surface, subdivide, outline):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(cage.points.tolist(), [], cage.faces)
    layer = mesh.uv_layers.new(name="UV")
    layer.uv.foreach_set("vector", np.concatenate(cage.uvs).astype(np.float32).ravel())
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
    if outline:
        draw_outline(obj, *outline)
        if cage.bare:
            values = np.zeros(len(mesh.vertices), dtype=np.float32)
            values[list(cage.bare)] = 1
            mesh.attributes.new("bare", "FLOAT", "POINT").data.foreach_set("value", values)
    return obj


def level_part(part, level):
    if level == "low":
        return None if part.get("low") is False else {**part, **(part.get("low") or {}), "subdivide": 0}
    return None if part.get("high") is False else part


def place(part, spec, level, builder, collection, pen):
    cage = builder.build(part)
    names = sides(part["name"]) if part.get("mirror") else [part["name"]]
    if part.get("mirror") == "unique":
        entries = [(names[:1], cage), (names[1:], mirrored(cage, own_uvs=True))]
    else:
        entries = [(names, cage)]
    subdivide = int(part.get("subdivide", spec.get("subdivide", 1)))
    prefix = "LOW " if level == "low" else ""
    made, rows = [], []
    for names, cage in entries:
        shown = fit_limit(cage) if subdivide else cage
        for name, half in zip(names, (shown, mirrored(shown))):
            surface = material(part.get("material", "Character"), spec.get("materials", {}))
            obj = to_object(prefix + name, half, collection, surface, subdivide, pen if part.get("outline", True) else None)
            box = np.stack([half.points.min(axis=0), half.points.max(axis=0)]).round(4).tolist()
            rows.append({"name": obj.name, "quads": len(half.faces), "bounds": box})
            made.append((part["name"], obj, names[0], cage, name != names[0]))
    return made, rows


def share_uvs(made, spec, layouts):
    groups = {}
    for _, obj, first, cage, turned in made:
        if not turned:
            groups.setdefault(obj.data.materials[0].name, []).append((first, cage))
    for surface, group in groups.items():
        if surface not in layouts:
            scale, moves = pack([cage for _, cage in group])
            layouts[surface] = scale, {(group[c][0], n): move for (c, n), move in moves.items()}
        for name, cage in group:
            if any((name, n) not in layouts[surface][1] for n in range(len(cage.islands))):
                raise ValueError(
                    f"{name}: the light version has a surface that the detailed one lacks. "
                    "Close and thicken both alike, or give a part of the light version alone its own material"
                )
            lay_out(cage, name, layouts[surface])
    for _, obj, _, cage, turned in made:
        uvs = mirrored(cage).uvs if turned else cage.uvs
        obj.data.uv_layers["UV"].uv.foreach_set("vector", np.concatenate(uvs).astype(np.float32).ravel())


def build(spec, level, layouts, builder, examine=None):
    collection = bpy.data.collections.new(level.upper())
    bpy.context.scene.collection.children.link(collection)
    line = spec.get("outline")
    pen = (bpy.data.materials.get("Outline") or ink(line.get("color", "#14141c")), float(line["width"])) if line and level == "high" else None
    made, rows, wrong = [], [], []
    for order, group in enumerate(GROUPS):
        parts = [part for part in (level_part(part, level) for part in builder.stages.get(order, [])) if part]
        fresh, broken = [], []
        for part in parts:
            try:
                objects, found = place(part, spec, level, builder, collection, pen)
            except ValueError as error:
                broken.append(str(error))
                continue
            fresh += objects
            rows += found
        if broken and not examine:
            raise ValueError("\n".join(broken))
        before = [obj for _, obj, *_ in made]
        made += fresh
        later = [part["name"] for k in range(order + 1, len(GROUPS)) for part in builder.stages.get(k, [])]
        if examine:
            wrong = broken + (examine(group, parts, [(part, obj, cage) for part, obj, _, cage, _ in fresh], bool(later or broken), before) if fresh else [])
            if builder.left[order] and later:
                wrong.append(f"{group}: no part follows {'; '.join(builder.left[order])}")
            if wrong:
                if later:
                    print(f"Stopped after the {group}. Not built: {', '.join(later)}")
                break
    share_uvs(made, spec, layouts)
    return rows, [(part, obj) for part, obj, *_ in made], wrong


def lab(color):
    r, g, b = linear(color)
    x, y, z = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.9505, 0.2126 * r + 0.7152 * g + 0.0722 * b, (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.089
    x, y, z = (v ** (1 / 3) if v > 0.008856 else 7.787 * v + 16 / 116 for v in (x, y, z))
    return np.array([116 * y - 16, 500 * (x - y), 200 * (y - z)])


def check_colors(spec, builder, limit=12.0):
    looks, wrong = spec.get("materials", {}), []
    for item, wanted in builder.drawing.colors.items():
        parts = {part["name"]: part.get("material", "Character") for part in spec["parts"] if item in builder.items.get(part["name"], ())}
        if any("color" in part.get("accept", {}) for part in spec["parts"] if part["name"] in parts):
            continue
        shades = []
        for surface in parts.values():
            look = looks.get(surface, {})
            shades += [look[key] for key in ("color",) if key in look] + [color for _, color in look.get("gradient", [])]
        near = min(shades, key=lambda c: np.linalg.norm(lab(c) - lab(wanted)), default=None)
        if parts and near is None:
            wrong.append(f"{item}: the picture shows {wanted}, and none of its materials {sorted(set(parts.values()))} has a color yet")
        elif parts and np.linalg.norm(lab(near) - lab(wanted)) > limit:
            wrong.append(f"{item}: the picture shows {wanted}, the closest color of its materials {sorted(set(parts.values()))} is {near}")
    return wrong


def main():
    args = parse_args()
    spec = read_parts(args.parts)
    builder = Builder(spec, args.parts.parent)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    layouts = {}
    levels = ("high", "low") if args.level == "both" else (args.level,)
    if args.level == "low":
        build(spec, "high", layouts, builder)
        bpy.ops.wm.read_factory_settings(use_empty=True)
    views = builder.drawing.sheets()
    limit = float(spec.get("limit_px", max(1.5, 0.002 * max(v.sheet["ground_y"] - v.sheet["top_y"] for v in views))))
    args.check.mkdir(parents=True)
    wrong, report, made, unread, allowed = [], {}, {}, [], []
    for level in levels:
        folder = args.check if len(levels) == 1 else args.check / level
        folder.mkdir(exist_ok=True)
        notes = spec.get("loops", {}) if level == "high" else spec.get("low_loops", {})
        room = limit if level == "high" else 2 * limit

        def examine(group, parts, fresh, later, before):
            claims = {part["name"]: builder.claims(part) for part in parts}
            accepted = {part["name"]: part.get("accept", {}) for part in parts}
            off = check_lines([(part, obj) for part, obj, _ in fresh], claims, accepted, views, folder / f"lines-{group}.json", room, group)
            off += check_mesh(fresh, accepted, folder / f"mesh-{group}.json", group, before)
            code, note = topology([obj for _, obj, _ in fresh]), notes.get(group) or {}
            read = note.get("mesh") == code and bool(str(note.get("follow", "")).strip())
            if off or not read:
                show_mesh(fresh, folder, group)
            if not off and not read:
                key = "loops" if level == "high" else "low_loops"
                asked = (
                    f'{group}: the mesh is new. Open {folder.name}/mesh-{group}-*.png and write into the parts file '
                    f'"{key}": {{"{group}": {{"mesh": "{code}", "follow": "<what the edge loops follow round each opening, joint, border and tip>"}}}}'
                )
                if later or args.final:
                    off.append(asked)
                else:
                    unread.append(asked)
            return off

        report[level], made[level], off = build(spec, level, layouts, builder, examine)
        objects = [obj for _, obj in made[level]]
        show(objects, views, folder, args.close, room)
        if args.final and not off:
            off = [f"The inventory lists {name}, and no part follows it" for names in builder.left.values() for name in names]
            if not off:
                accepted = {part["name"]: part.get("accept", {}) for part in spec["parts"]}
                claims = {part["name"]: builder.claims(part) for part in spec["parts"] if level_part(part, level)}
                off, allowed = compare(made[level], views, folder, room, accepted, spec.get("accept", {}), claims)
                off += check_colors(spec, builder)
        wrong += off
        if off:
            break
    bpy.data.texts.new("Parts.json").write(json.dumps(spec, ensure_ascii=False, indent=1))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.out.absolute()), check_existing=False)
    for level, rows in report.items():
        print(json.dumps({"level": level, "parts": len(rows), "quads": sum(r["quads"] for r in rows)}))
    with (args.check / "parts.json").open("x", encoding="utf-8") as fp:
        json.dump(report, fp, indent=1, ensure_ascii=False)
    for name, face in builder.faces.items():
        print(json.dumps({"head": name, **face.report()}))
    print(f"Look at the drawing over the model and at the wireframes in {args.check}")
    if wrong:
        print("\n".join(wrong))
        raise SystemExit(f"{len(wrong)} open points. Settle them, then build again")
    todo = next(((GROUPS[k], names) for k, names in builder.left.items() if names), None)
    if args.final:
        print("Every item of the inventory is built, every outline is matched and the whole figure holds against every view")
        signed = [f"{part['name']}, {key}: {reason}" for part in spec["parts"] for key, reason in part.get("accept", {}).items() if not key.startswith(("edges in", "covered"))]
        if signed or allowed:
            print("\n".join(["Differences you accepted. Name each of them to the user:", *signed, *allowed]))
    else:
        print("\n".join(["Every line and mesh so far is good.", *unread]))
        print(f"Next: the {todo[0]}: {'; '.join(todo[1])}" if todo else "Every item of the inventory has a part. Build once more with --final")


if __name__ == "__main__":
    main()
