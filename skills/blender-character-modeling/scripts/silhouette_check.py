import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_review import select_objects, suppress_modifiers
from sheet_view import add_options, check_options, pixels, save_picture, spread, view_of
from steps import require
from projection import camera_setup,perspective

REACH = 24
SCALES = (1.0, *(1 + sign * step / 200 for step in range(1, 13) for sign in (-1, 1)))
WORST = 12


def parse_args():
    p = argparse.ArgumentParser(description="Compare the outline of one orthographic view with a reference image.")
    p.add_argument("--out", type=Path, required=True, help="New directory")
    add_options(p)
    p.add_argument("--finished", action="store_true", help="The model was not built from this --study, such as one you were asked to review")
    p.add_argument("--scene")
    p.add_argument("--collection")
    p.add_argument("--frame", type=int)
    p.add_argument("--include")
    p.add_argument("--exclude")
    p.add_argument("--exclude-modifier")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:
        p.error("Open a .blend in a separate background Blender process")
    check_options(p, args)
    return args


def render_side(objects, view, path, zoom=1, shaded=False):
    # project_colors saves the open file after these renders. Retain only the
    # original scenes, including any of the artist's own objects named Outline.
    temporary = []

    def track(block):
        temporary.append(block)
        return block

    try:
        return _render_side(objects, view, path, zoom, shaded, track)
    finally:
        if temporary:
            bpy.data.batch_remove(ids=temporary)


def _render_side(objects, view, path, zoom, shaded, track):
    x0, y0, x1, y1 = view.box
    size = x1 - x0, y1 - y0
    scale = max(size) * view.unit
    across, up = view.place((x0 + x1) / 2, (y0 + y1) / 2)
    center = view.right * across + Vector((0, 0, up))
    deps = bpy.context.evaluated_depsgraph_get()
    scene = track(bpy.data.scenes.new("Outline"))
    corners = []
    for obj in objects:
        ev = obj.evaluated_get(deps)
        mesh = track(bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=shaded, depsgraph=deps))
        mesh.transform(ev.matrix_world)
        if not shaded:
            mesh.materials.clear()
        scene.collection.objects.link(track(bpy.data.objects.new("Outline", mesh)))
        corners.extend(ev.matrix_world @ Vector(c) for c in ev.bound_box)
    depth = [c.dot(view.toward) for c in corners]
    room = max(max(depth) - min(depth), scale)
    camera = track(bpy.data.objects.new("Outline", track(bpy.data.cameras.new("Outline"))))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = scale
    camera.data.clip_start = room * 0.01
    camera.data.clip_end = room * 4
    camera.location = center + view.toward * (max(depth) + room)
    camera.rotation_euler = (-view.toward).to_track_quat("-Z", "Y").to_euler()
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.max_bounces = 0
    scene.cycles.pixel_filter_type = "BOX"
    scene.cycles.use_denoising = False
    scene.view_settings.view_transform = "Standard"
    scene.render.film_transparent = True
    scene.render.resolution_percentage = 100
    scene.render.resolution_x, scene.render.resolution_y = (n * zoom for n in size)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    crop=camera_setup(scene,view,view.box,zoom) if perspective(view) else np.s_[:,:]
    scene.render.filepath = str(path.absolute())
    if "FINISHED" not in bpy.ops.render.render(scene=scene.name, write_still=True):
        raise RuntimeError("Outline render failed")
    return pixels(path)[crop]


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
    paint = np.ones((*reference.shape, 3), dtype=np.float32)
    paint[reference & model] = 0.8
    paint[reference & ~model] = 0.86, 0.23, 0.2
    paint[model & ~reference] = 0.16, 0.43, 0.86
    save_picture(paint, path)


def compare(objects, view, folder):
    x0, y0 = view.box[:2]
    folder.mkdir(parents=True)
    model = render_side(objects, view, folder / "model.png")[..., 3] >= 0.5
    original = view.mask & ~view.ignored
    correction=getattr(view,"correction",None)
    reference = original if correction is None else correction.expected & ~view.ignored
    model &= ~view.ignored
    if not reference.any() or not model.any():
        raise ValueError("Empty outline. Check the crop, the view, --height and the background tolerance")
    gaps = np.concatenate([distances(outline(reference), outline(model)), distances(outline(model), outline(reference))])
    axis_x, ground_y = view.sheet["axis_x"], view.sheet["ground_y"]
    fitted, scale, dx, dy = best_fit(reference, model, (ground_y - y0, axis_x - x0))
    boxes = [extent(m) + np.array([x0, y0, x0, y0]) for m in (reference, model)]
    report = {
        "view": view.name,
        "overlap": round(float((reference & model).sum() / (reference | model).sum()), 4),
        "edge_px": {"median": round(float(np.median(gaps)), 2), "p95": round(float(np.percentile(gaps, 95)), 2),
                    "maximum": round(float(gaps.max()), 2), "off_grid": int(np.count_nonzero(gaps)), "samples": int(gaps.size)},
        "best_fit": {
            "shift_px": [dx, dy],
            "scale": scale,
            "overlap": round(fitted, 4),
            "height": round(view.height / scale, 5),
            "axis_x": axis_x + dx,
            "ground_y": ground_y + dy,
        },
        "bounds_px": {
            "reference": boxes[0].tolist(),
            "model": boxes[1].tolist(),
            "model_minus_reference": (boxes[1] - boxes[0]).tolist(),
        },
        "worst": worst_cells(reference, model, (x0, y0), view.to_world),
        "pixels_per_unit": round(1 / view.unit, 3),
        "objects": [obj.name for obj in objects],
    }
    if correction is not None:
        report["primary"]=correction.primary
        report["original_overlap"]=round(float((original&model).sum()/(original|model).sum()),4)
        report["disagreement_pixels"]=int(correction.difference.sum())
        save_overlay(original,model,folder/"original-overlay.png")
    save_overlay(reference, model, folder / "overlay.png")
    with (folder / "report.json").open("x", encoding="utf-8") as fp:
        json.dump(report, fp, indent=2, allow_nan=False, ensure_ascii=False)
        fp.write("\n")
    return report


def main():
    args = parse_args()
    if args.study and not args.finished:
        require(args.study)
    view = view_of(args)
    scene = bpy.data.scenes[args.scene] if args.scene else bpy.context.scene
    objects, _ = select_objects(scene, args)
    if not objects:
        raise ValueError("No visible mesh in the requested scope")
    if args.exclude_modifier:
        suppress_modifiers(objects, args.exclude_modifier)
    report = compare(objects, view, args.out)
    print(json.dumps({k: report[k] for k in ("view", "overlap", "edge_px", "best_fit")}))


if __name__ == "__main__":
    main()
