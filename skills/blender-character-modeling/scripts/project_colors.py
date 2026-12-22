import argparse
import json
import re
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_review import array, select_objects
from outline_match import without_ink
from sheet_view import read_views, save_picture, spread
from silhouette_check import render_side

FACING = 0.2
SHARPNESS = 4
RIM_TRUST = 1e-4
SURE = 0.02
ZOOM = 2
OWN_KEYS = ("weight", "include", "exclude", "inset", "clearance")


def color(text):
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", text):
        raise argparse.ArgumentTypeError("Expected a color such as #1c2030")
    return np.array([int(text[i : i + 2], 16) / 255 for i in (1, 3, 5)])


def parse_args():
    p = argparse.ArgumentParser(description="Paint the reference views onto the UVs of the model.")
    p.add_argument("--views", type=Path, required=True, help="JSON list of reference views")
    p.add_argument("--height", type=float, default=1.0, help="Blender units between top_y and ground_y")
    p.add_argument("--out", type=Path, required=True, help="New directory")
    p.add_argument("--size", type=int, default=2048, help="Texture width and height in pixels")
    p.add_argument("--inset", type=int, help="Pixels to keep away from the drawn outline, 0.5 %% of the figure by default")
    p.add_argument("--clearance", type=int, help="Pixels to keep away from a part in front, same as --inset by default")
    p.add_argument("--mirror", action="store_true", help="Fill a hidden area from the opposite side of the body")
    p.add_argument("--keep-color", type=color, action="append", default=[], help="Only accept drawing pixels near this color")
    p.add_argument("--color-distance", type=float, default=0.25, help="Reach of --keep-color, 0 to 1")
    p.add_argument("--save", type=Path, help="Also save a .blend copy with the textures assigned")
    p.add_argument("--scene")
    p.add_argument("--collection")
    p.add_argument("--frame", type=int)
    p.add_argument("--include")
    p.add_argument("--exclude")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:
        p.error("Open a .blend in a separate background Blender process")
    if not args.height > 0 or not 64 <= args.size <= 8192 or min(args.inset or 0, args.clearance or 0) < 0:
        p.error("--height must be positive, --size between 64 and 8192, --inset and --clearance zero or more")
    if args.out.exists() or args.out.is_symlink():
        p.error("--out must be a new directory")
    if args.save and (args.save.suffix != ".blend" or args.save.exists()):
        p.error("--save must be a new .blend path")
    return args


def trusted_views(args):
    views = read_views(args.views, args.height, OWN_KEYS)
    for view in views:
        entry = view.entry
        view.weight = float(entry.get("weight", 1))
        view.include, view.exclude = entry.get("include"), entry.get("exclude")
        figure = view.sheet["ground_y"] - view.sheet["top_y"]
        given = (entry.get("inset", args.inset), entry.get("clearance", args.clearance))
        view.inset = max(2, round(figure * 0.005)) if given[0] is None else int(given[0])
        view.clearance = view.inset if given[1] is None else int(given[1])
        usable = view.mask & ~view.ignored
        if args.keep_color:
            apart = [np.linalg.norm(view.picture[..., :3] - c, axis=2) for c in args.keep_color]
            usable &= np.min(apart, axis=0) <= args.color_distance
        layers = [usable]
        for _ in range(view.inset):
            layers.append(spread(layers[-1], np.logical_and))
        view.trust = np.where(layers[-1], 1.0, np.where(layers[min(1, view.inset)], RIM_TRUST, 0.0)).astype(np.float32)
    return views


def rasterize(corners, width, height):
    low = np.floor(corners.min(axis=1) - 0.5).astype(int)
    reach = (np.ceil(corners.max(axis=1) + 0.5).astype(int) - low).max(axis=1)
    a, b, c = corners.transpose(1, 0, 2)
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    found = []
    done = np.abs(area) < 1e-9
    limit = 4
    while not done.all():
        batch = np.flatnonzero(~done & (reach <= limit))
        done[batch] = True
        step = max(1, 2_000_000 // limit**2)
        for i in range(0, len(batch), step):
            t = batch[i : i + step]
            x = low[t, 0, None, None] + np.arange(limit)[None, None]
            y = low[t, 1, None, None] + np.arange(limit)[None, :, None]
            x, y = np.broadcast_arrays(x, y)
            px, py = x + 0.5, y + 0.5

            def share(p, q):
                return ((q[t, 0, None, None] - p[t, 0, None, None]) * (py - p[t, 1, None, None])
                        - (q[t, 1, None, None] - p[t, 1, None, None]) * (px - p[t, 0, None, None])) / area[t, None, None]

            weights = np.stack([share(b, c), share(c, a), share(a, b)], axis=-1)
            keep = (weights > -1e-6).all(axis=-1) & (x >= 0) & (y >= 0) & (x < width) & (y < height)
            n, _, _ = np.nonzero(keep)
            found.append((t[n], y[keep] * width + x[keep], weights[keep]))
        limit *= 2
    if not found:
        return np.empty(0, int), np.empty(0, int), np.empty((0, 3))
    return tuple(np.concatenate(part) for part in zip(*found))


def snapshot(obj, deps):
    evaluated = obj.evaluated_get(deps)
    mesh = evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        matrix = np.array(evaluated.matrix_world)
        points = array(mesh.vertices, "co", 3, np.float32) @ matrix[:3, :3].T + matrix[:3, 3]
        normals = array(mesh.corner_normals, "vector", 3, np.float32) @ np.linalg.inv(matrix[:3, :3])
        layer = next((uv for uv in mesh.uv_layers if uv.active_render), None)
        return {
            "points": points,
            "triangles": array(mesh.loop_triangles, "vertices", 3, np.int32),
            "corners": array(mesh.loop_triangles, "loops", 3, np.int32),
            "slots": array(mesh.loop_triangles, "material_index", 1, np.int32).ravel(),
            "normals": normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12),
            "uv": None if layer is None else array(layer.uv, "vector", 2, np.float32),
        }
    finally:
        evaluated.to_mesh_clear()


def on_picture(view, points):
    column = 0 if view.axis == "x" else 1
    u, v = view.to_pixel(points[:, column], points[:, 2])
    return u - view.box[0], v - view.box[1]


def sample(view, points):
    u, v = (n - 0.5 for n in on_picture(view, points))
    height, width = view.mask.shape
    i, j = np.floor(v).astype(int), np.floor(u).astype(int)
    total, weight = np.zeros((len(points), 3)), np.zeros(len(points))
    for di in (0, 1):
        for dj in (0, 1):
            a, b = i + di, j + dj
            inside = (a >= 0) & (b >= 0) & (a < height) & (b < width)
            a, b = a.clip(0, height - 1), b.clip(0, width - 1)
            w = np.abs(1 - di - (v - i)) * np.abs(1 - dj - (u - j)) * inside * view.trust[a, b]
            total += view.picture[a, b, :3] * w[:, None]
            weight += w
    return total / np.maximum(weight, 1e-12)[:, None], weight


def nearest_depth(view, points, triangles):
    height, width = (n * ZOOM for n in view.mask.shape)
    corners = np.stack(on_picture(view, points), axis=1)[triangles] * ZOOM
    depth = points @ np.array(view.toward)
    t, pixel, share = rasterize(corners, width, height)
    front = np.full(width * height, -np.inf)
    np.maximum.at(front, pixel, (share * depth[triangles[t]]).sum(axis=1))
    front = front.reshape(height, width)
    for _ in range(view.clearance * ZOOM):
        front = spread(front, np.maximum, -np.inf)
    return front


def visible(view, points, facing):
    u, v = (np.floor(n * ZOOM).astype(int) for n in on_picture(view, points))
    height, width = view.front.shape
    inside = (u >= 0) & (v >= 0) & (u < width) & (v < height)
    slope = np.sqrt(1 - facing**2) / facing
    room = view.unit * (0.5 + slope * (view.clearance + 1.5 / ZOOM) * np.sqrt(2))
    return inside & (points @ np.array(view.toward) + room >= view.front[v.clip(0, height - 1), u.clip(0, width - 1)])


def fill(values, weight):
    levels = [(values * weight[..., None], weight)]
    while max(levels[-1][1].shape) > 1:
        c, w = levels[-1]
        pad = [(0, n % 2) for n in w.shape]
        c, w = np.pad(c, [*pad, (0, 0)]), np.pad(w, pad)
        levels.append(tuple((n[::2, ::2] + n[1::2, ::2] + n[::2, 1::2] + n[1::2, 1::2]) / 4 for n in (c, w)))
    c, w = levels[-1]
    out = c / np.maximum(w, 1e-30)[..., None]
    for c, w in levels[-2::-1]:
        out = out.repeat(2, axis=0).repeat(2, axis=1)[: w.shape[0], : w.shape[1]]
        soft = np.pad(out, ((1, 1), (1, 1), (0, 0)), mode="edge")
        soft = sum(soft[1 + i : 1 + i + w.shape[0], 1 + j : 1 + j + w.shape[1]] for i in (-1, 0, 1) for j in (-1, 0, 1)) / 9
        sure = np.clip(w / 0.05, 0, 1)[..., None]
        out = soft * (1 - sure) + c / np.maximum(w, 1e-30)[..., None] * sure
    return out


def paint(entries, views, args):
    size = args.size
    total, weight = np.zeros((size * size, 3)), np.zeros(size * size)
    covered = np.zeros(size * size, dtype=bool)
    owners = []
    for name, shape, chosen in entries:
        uv = shape["uv"][shape["corners"][chosen]].astype(float) * size
        t, texel, share = rasterize(uv, size, size)
        if not len(t):
            raise ValueError(f"{name}: no texel of its UV lies in the 0 to 1 tile")
        points = np.einsum("nk,nkd->nd", share, shape["points"][shape["triangles"][chosen][t]])
        normals = np.einsum("nk,nkd->nd", share, shape["normals"][shape["corners"][chosen][t]])
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
        covered[texel] = True
        owners.append((name, np.unique(texel)))
        for flipped in (False, True) if args.mirror else (False,):
            sign = np.array([-1.0 if flipped else 1.0, 1, 1])
            for view in views:
                if (view.include and not re.search(view.include, name)) or (view.exclude and re.search(view.exclude, name)):
                    continue
                facing = (normals * sign) @ np.array(view.toward)
                worth = np.clip((facing - FACING) / (1 - FACING), 0, 1) ** SHARPNESS * view.weight * (0.01 if flipped else 1)
                near = np.flatnonzero(worth > 0)
                near = near[visible(view, points[near] * sign, facing[near])]
                tint, trust = sample(view, points[near] * sign)
                worth = worth[near] * trust
                near, tint, worth = near[worth > 0], tint[worth > 0], worth[worth > 0]
                np.add.at(total, texel[near], tint * worth[:, None])
                np.add.at(weight, texel[near], worth)
    known = total / np.maximum(weight, 1e-12)[:, None]
    sure = np.clip(weight / SURE, 0, 1)
    if not sure.any():
        raise ValueError(f"No view shows {', '.join(name for name, *_ in entries)}. Check the views and their scopes")
    common = (known * sure[:, None]).sum(axis=0) / sure.sum()
    out = np.zeros_like(total)
    rows = []
    for name, texels in owners:
        y, x = np.divmod(texels, size)
        y0, y1, x0, x1 = y.min(), y.max() + 1, x.min(), x.max() + 1
        c, w = np.zeros((y1 - y0, x1 - x0, 3)), np.zeros((y1 - y0, x1 - x0))
        c[y - y0, x - x0], w[y - y0, x - x0] = known[texels], sure[texels]
        out[texels] = fill(c, w)[y - y0, x - x0] if w.any() else common
        rows.append({"name": name, "seen_percent": round(float(100 * (sure[texels] > 0.1).mean()), 1)})
    flat = fill(out.reshape(size, size, 3), covered.reshape(size, size).astype(float))
    return flat, sure.reshape(size, size), rows


def assign(name, path):
    surface = bpy.data.materials[name]
    if surface.node_tree is None:
        surface.use_nodes = True
    nodes, links = surface.node_tree.nodes, surface.node_tree.links
    nodes.clear()
    picture = nodes.new("ShaderNodeTexImage")
    picture.image = bpy.data.images.load(str(path.resolve()))
    picture.image.pack()
    glow = nodes.new("ShaderNodeEmission")
    links.new(picture.outputs["Color"], glow.inputs["Color"])
    links.new(glow.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])


def compare(objects, view, path):
    zoom = max(1, round(900 / view.mask.shape[0]))
    model = render_side(objects, view, path, zoom, shaded=True)
    left = view.picture[..., :3].repeat(zoom, axis=0).repeat(zoom, axis=1)
    right = model[..., :3] * 1.0 + (1 - model[..., 3:4]) * np.median(view.picture[~view.mask][:, :3], axis=0)
    save_picture(np.concatenate([left, right.clip(0, 1)], axis=1), path)


def main():
    args = parse_args()
    scene = bpy.data.scenes[args.scene] if args.scene else bpy.context.scene
    objects, _ = select_objects(scene, args)
    if not objects:
        raise ValueError("No visible mesh in the requested scope")
    everything = argparse.Namespace(frame=None, include=None, exclude=None, collection=args.collection)
    around, _ = select_objects(scene, everything)
    views = trusted_views(args)
    with without_ink(around) as deps:
        shapes = {obj.name: snapshot(obj, deps) for obj in around}
    counts = np.cumsum([0] + [len(s["points"]) for s in shapes.values()])
    triangles = np.concatenate([s["triangles"] + n for s, n in zip(shapes.values(), counts)])
    points = np.concatenate([s["points"] for s in shapes.values()])
    for view in views:
        view.front = nearest_depth(view, points, triangles)
    groups = {}
    for obj in objects:
        shape = shapes[obj.name]
        if shape["uv"] is None:
            raise ValueError(f"{obj.name} has no UV layer")
        for slot in np.unique(shape["slots"]):
            surface = obj.material_slots[slot].material if slot < len(obj.material_slots) else None
            if surface is None:
                raise ValueError(f"{obj.name} has faces without a material")
            groups.setdefault(surface.name, []).append((obj.name, shape, np.flatnonzero(shape["slots"] == slot)))
    args.out.mkdir(parents=True)
    report = {"size": args.size, "textures": {}}
    for name, entries in groups.items():
        texture, sure, rows = paint(entries, views, args)
        path = args.out / (re.sub(r"[^\w.-]+", "-", name) + ".png")
        save_picture(texture[::-1].clip(0, 1), path)
        save_picture(np.repeat((sure[::-1] > 0.1)[..., None], 3, axis=2), path.with_name(path.stem + "-seen.png"))
        assign(name, path)
        report["textures"][name] = {"file": path.name, "objects": rows}
    for view in views:
        compare(around, view, args.out / f"compare-{view.name}.png")
    with (args.out / "report.json").open("x", encoding="utf-8") as fp:
        json.dump(report, fp, indent=2, ensure_ascii=False)
        fp.write("\n")
    if args.save:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(args.save.absolute()), copy=True, check_existing=False)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
