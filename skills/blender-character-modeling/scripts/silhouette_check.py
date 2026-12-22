import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_review import VIEWS, select_objects, suppress_modifiers
from reference_stage import read_sheet

SIDES = ("front", "back", "side_pos_x", "side_neg_x")
REACH = 24
SCALES = (1.0, *(1 + sign * step / 200 for step in range(1, 13) for sign in (-1, 1)))
WORST = 12


def rows(text):
    first, _, last = text.partition(":")
    pair = int(first), int(last or first)
    if not 0 < pair[0] <= pair[1]:
        raise argparse.ArgumentTypeError("Expected FIRST:LAST pixel rows")
    return pair


def parse_args():
    p = argparse.ArgumentParser(description="Compare the outline of one orthographic view with a reference image.")
    p.add_argument("--out", type=Path, required=True, help="New directory")
    p.add_argument("--sheet", type=Path, required=True, help="View JSON used for the reference stage")
    p.add_argument("--image", type=Path, required=True, help="Reference image on a plain or transparent background")
    p.add_argument("--view", choices=SIDES, required=True, help="Side of the model the camera looks from")
    p.add_argument("--height", type=float, default=1.0, help="Blender units between top_y and ground_y")
    p.add_argument("--crop", type=int, nargs=4, metavar=("X0", "Y0", "X1", "Y1"), help="Pixels holding this view")
    p.add_argument("--ignore", type=int, nargs=4, action="append", default=[], metavar=("X0", "Y0", "X1", "Y1"))
    p.add_argument("--guide-rows", type=rows, action="append", default=[], metavar="FIRST:LAST")
    p.add_argument("--mask", action="store_true", help="The image is a finished mask, white on black")
    p.add_argument("--tolerance", type=float, default=0.07, help="Color distance from the background, 0 to 1")
    p.add_argument("--scene")
    p.add_argument("--collection")
    p.add_argument("--frame", type=int)
    p.add_argument("--include")
    p.add_argument("--exclude")
    p.add_argument("--exclude-modifier")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:
        p.error("Open a .blend in a separate background Blender process")
    if not args.height > 0 or not 0 < args.tolerance < 1:
        p.error("--height must be positive and --tolerance between 0 and 1")
    if args.out.exists() or args.out.is_symlink():
        p.error("--out must be a new directory")
    return args


def pixels(path):
    image = bpy.data.images.load(str(path.resolve()), check_existing=False)
    width, height = image.size
    if not width or not height:
        raise ValueError(f"Could not read {path}")
    data = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(data)
    bpy.data.images.remove(image)
    return data.reshape(height, width, 4)[::-1]


def spread(mask, combine):
    padded = np.pad(mask, 1)
    out = mask.copy()
    for y in range(3):
        for x in range(3):
            combine(out, padded[y : y + mask.shape[0], x : x + mask.shape[1]], out=out)
    return out


def reference_mask(rgba, args):
    if args.mask:
        return rgba[..., 0] >= 0.5
    if rgba[..., 3].min() < 0.5:
        return rgba[..., 3] >= 0.5
    height, width = rgba.shape[:2]
    y, x = np.mgrid[0:1:height * 1j, 0:1:width * 1j]
    basis = np.stack([np.ones_like(x), x, y, x * x, y * y, x * y], axis=-1).reshape(-1, 6)
    color = rgba[..., :3].reshape(-1, 3).astype(np.float64)
    rim = np.ones((height, width), dtype=bool)
    rim[4:-4, 4:-4] = False
    near = np.linalg.norm(color - np.median(color[rim.ravel()], axis=0), axis=1) < args.tolerance * 2
    background = basis @ np.linalg.lstsq(basis[near], color[near], rcond=None)[0]
    mask = (np.linalg.norm(color - background, axis=1) > args.tolerance).reshape(height, width)
    return spread(spread(mask, np.logical_and), np.logical_or)


def model_mask(objects, view, center, scale, size, path):
    deps = bpy.context.evaluated_depsgraph_get()
    scene = bpy.data.scenes.new("Outline")
    corners = []
    for obj in objects:
        ev = obj.evaluated_get(deps)
        mesh = bpy.data.meshes.new_from_object(ev, depsgraph=deps)
        mesh.transform(ev.matrix_world)
        mesh.materials.clear()
        scene.collection.objects.link(bpy.data.objects.new("Outline", mesh))
        corners.extend(ev.matrix_world @ Vector(c) for c in ev.bound_box)
    normal = Vector(VIEWS[view])
    depth = [c.dot(normal) for c in corners]
    room = max(max(depth) - min(depth), scale)
    camera = bpy.data.objects.new("Outline", bpy.data.cameras.new("Outline"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = scale
    camera.data.clip_start = room * 0.01
    camera.data.clip_end = room * 4
    camera.location = center + normal * (max(depth) + room)
    camera.rotation_euler = (-normal).to_track_quat("-Z", "Y").to_euler()
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.max_bounces = 0
    scene.cycles.pixel_filter_type = "BOX"
    scene.cycles.use_denoising = False
    scene.render.film_transparent = True
    scene.render.resolution_percentage = 100
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filepath = str(path.absolute())
    if "FINISHED" not in bpy.ops.render.render(scene=scene.name, write_still=True):
        raise RuntimeError("Outline render failed")
    return pixels(path)[..., 3] >= 0.5


def best_fit(reference, model, anchor):
    size = [n + REACH for n in reference.shape]
    target = np.fft.rfft2(reference, size)
    steps = np.arange(-REACH, REACH + 1)
    padded = np.pad(model, 1)
    best = (0.0,)
    for scale in SCALES:
        source = [
            np.clip(np.floor((np.arange(n) + 0.5 - pivot) / scale + pivot).astype(int) + 1, 0, n + 1)
            for n, pivot in zip(model.shape, anchor)
        ]
        scaled = padded[np.ix_(*source)]
        shared = np.fft.irfft2(target * np.conj(np.fft.rfft2(scaled, size)), size)[np.ix_(steps, steps)].round()
        overlap = shared / (reference.sum() + scaled.sum() - shared)
        y, x = np.unravel_index(np.argmax(overlap), overlap.shape)
        if overlap[y, x] > best[0]:
            best = float(overlap[y, x]), scale, int(steps[x]), int(steps[y])
    return best


def outline(mask):
    return np.argwhere(mask & ~spread(mask, np.logical_and)).astype(np.float32)


def distances(points, others):
    parts = [points[i : i + 512, None] - others[None] for i in range(0, len(points), 512)]
    return np.concatenate([np.sqrt((p * p).sum(axis=2).min(axis=1)) for p in parts])


def extent(mask):
    y, x = np.flatnonzero(mask.any(axis=1)), np.flatnonzero(mask.any(axis=0))
    return np.array([x[0], y[0], x[-1] + 1, y[-1] + 1])


def worst_cells(reference, model, corner, to_world):
    cell = max(8, reference.shape[0] // 50)
    found = []
    for kind, wrong in (("missing", reference & ~model), ("extra", model & ~reference)):
        y, x = np.nonzero(wrong)
        key = (y // cell) * reference.shape[1] + x // cell
        for k in np.unique(key):
            here = key == k
            u, v = float(x[here].mean() + corner[0] + 0.5), float(y[here].mean() + corner[1] + 0.5)
            found.append({"kind": kind, "pixels": int(here.sum()), "image": [round(u, 1), round(v, 1)], "model": to_world(u, v)})
    return sorted(found, key=lambda c: -c["pixels"])[:WORST]


def save_overlay(reference, model, path):
    height, width = reference.shape
    paint = np.ones((height, width, 4), dtype=np.float32)
    paint[reference & model, :3] = 0.8
    paint[reference & ~model, :3] = 0.86, 0.23, 0.2
    paint[model & ~reference, :3] = 0.16, 0.43, 0.86
    image = bpy.data.images.new("Overlay", width=width, height=height, is_data=True)
    image.pixels.foreach_set(paint[::-1].ravel())
    image.filepath_raw = str(path.absolute())
    image.file_format = "PNG"
    image.save()


def main():
    args = parse_args()
    sheet = read_sheet(args.sheet)
    picture = pixels(args.image)
    height, width = picture.shape[:2]
    if [width, height] != sheet["image_size"]:
        raise ValueError(f"Image is {width}x{height}, the sheet says {sheet['image_size']}")
    x0, y0, x1, y1 = args.crop or (0, 0, width, height)
    if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
        raise ValueError("--crop must lie within the image")
    unit = args.height / (sheet["ground_y"] - sheet["top_y"])
    scene = bpy.data.scenes[args.scene] if args.scene else bpy.context.scene
    objects, _ = select_objects(scene, args)
    if not objects:
        raise ValueError("No visible mesh in the requested scope")
    if args.exclude_modifier:
        suppress_modifiers(objects, args.exclude_modifier)
    right = Vector((0, 0, 1)).cross(Vector(VIEWS[args.view]))

    def place(u, v):
        return (u - sheet["axis_x"]) * unit, (sheet["ground_y"] - v) * unit

    def to_world(u, v):
        across, up = place(u, v)
        return {"x" if right.x else "y": round(across * (right.x or right.y), 4), "z": round(up, 4)}

    across, up = place((x0 + x1) / 2, (y0 + y1) / 2)
    center = right * across + Vector((0, 0, up))
    reference = reference_mask(picture[y0:y1, x0:x1], args)
    for first, last in args.guide_rows:
        top, bottom = first - 1 - y0, last + 1 - y0
        if top < 0 or bottom >= len(reference):
            raise ValueError("--guide-rows must leave one clean row on each side inside the crop")
        reference[top + 1 : bottom] = reference[top] & reference[bottom]
    args.out.mkdir(parents=True)
    size = (x1 - x0, y1 - y0)
    model = model_mask(objects, args.view, center, max(size) * unit, size, args.out / "model.png")
    for a, b, c, d in args.ignore:
        box = slice(max(b - y0, 0), max(d - y0, 0)), slice(max(a - x0, 0), max(c - x0, 0))
        reference[box] = model[box] = False
    if not reference.any() or not model.any():
        raise ValueError("Empty outline. Check the crop, the view, --height and the background tolerance")
    gaps = np.concatenate([distances(outline(reference), outline(model)), distances(outline(model), outline(reference))])
    fitted, scale, dx, dy = best_fit(reference, model, (sheet["ground_y"] - y0, sheet["axis_x"] - x0))
    boxes = [extent(m) + np.array([x0, y0, x0, y0]) for m in (reference, model)]
    report = {
        "view": args.view,
        "overlap": round(float((reference & model).sum() / (reference | model).sum()), 4),
        "edge_px": {"median": round(float(np.median(gaps)), 2), "p95": round(float(np.percentile(gaps, 95)), 2)},
        "best_fit": {
            "shift_px": [dx, dy],
            "scale": scale,
            "overlap": round(fitted, 4),
            "height": round(args.height / scale, 5),
            "axis_x": sheet["axis_x"] + dx,
            "ground_y": sheet["ground_y"] + dy,
        },
        "bounds_px": {
            "reference": boxes[0].tolist(),
            "model": boxes[1].tolist(),
            "model_minus_reference": (boxes[1] - boxes[0]).tolist(),
        },
        "worst": worst_cells(reference, model, (x0, y0), to_world),
        "pixels_per_unit": round(1 / unit, 3),
        "objects": [obj.name for obj in objects],
    }
    save_overlay(reference, model, args.out / "overlay.png")
    with (args.out / "report.json").open("x", encoding="utf-8") as fp:
        json.dump(report, fp, indent=2, allow_nan=False, ensure_ascii=False)
        fp.write("\n")
    print(json.dumps({k: report[k] for k in ("view", "overlap", "edge_px", "best_fit")}))


if __name__ == "__main__":
    main()
