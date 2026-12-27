import argparse
import json
import sys
from contextlib import contextmanager
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_review import select_objects
from line_art import draw, enlarged
from marks import coded
from measure_sheet import grid_lines
from sheet_view import open_study, pixels, save_picture
from steps import Steps, require, seal
from projection import perspective,camera_setup,project
from study_sheet import step_for

RED, BLUE = (0.9, 0.05, 0.05), (0.05, 0.3, 0.9)
AROUND = 315, 45, 135, 225, 270


def ink_shell(obj,modifier):
    """Exclude only the inverted outline helper made by draw_outline, never an arbitrary modifier by name."""
    if (modifier.type!="SOLIDIFY" or modifier.name.split(".")[0]!="Outline" or
            not modifier.use_flip_normals or modifier.use_rim or abs(modifier.offset-1.)>1.e-6):
        return False
    index=modifier.material_offset
    if not 0<index<len(obj.material_slots):
        return False
    material=obj.material_slots[index].material
    return bool(material and material.use_backface_culling and material.node_tree and
                any(n.type=="BSDF_TRANSPARENT" for n in material.node_tree.nodes))


@contextmanager
def without_ink(objects):
    shells = [m for obj in objects for m in obj.modifiers if m.show_viewport and ink_shell(obj,m)]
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
    return project(view, points)


class Stage:
    def __init__(self, objects):
        self.corners = []
        self.copies = {}
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        scene = self.scene = bpy.data.scenes.new("Overlay")
        for obj in objects:
            ev = obj.evaluated_get(deps)
            mesh = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=deps)
            mesh.transform(ev.matrix_world)
            if ev.matrix_world.determinant() < 0:
                mesh.flip_normals()
            copy = bpy.data.objects.new("Overlay", mesh)
            # Preserve object-linked overrides as well as shared mesh materials.
            for i,slot in enumerate(ev.material_slots):
                if i<len(mesh.materials) and slot.link=="OBJECT":
                    mesh.materials[i]=slot.material.original if slot.material else None
            scene.collection.objects.link(copy)
            self.copies[obj.name] = copy
            self.corners += [ev.matrix_world @ Vector(c) for c in ev.bound_box]
        camera = bpy.data.objects.new("Overlay", bpy.data.cameras.new("Overlay"))
        scene.collection.objects.link(camera)
        scene.camera = camera
        camera.data.type = "ORTHO"
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.max_bounces = 0
        scene.cycles.transparent_max_bounces = 16
        scene.cycles.pixel_filter_type = "BOX"
        scene.cycles.use_denoising = False
        scene.cycles.samples = 9
        scene.view_settings.view_transform = "Standard"
        scene.render.film_transparent = True
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"

    def shoot(self, view, box, zoom, path):
        scene = self.scene
        x0, y0, x1, y1 = box
        size = x1 - x0, y1 - y0
        scale = max(size) * view.unit
        across, up = view.place((x0 + x1) / 2, (y0 + y1) / 2)
        depth = [c.dot(view.toward) for c in self.corners]
        room = max(max(depth) - min(depth), scale)
        camera = scene.camera
        camera.data.type="ORTHO"
        camera.data.shift_x=camera.data.shift_y=0
        camera.data.sensor_fit="AUTO"
        camera.data.dof.use_dof=False
        camera.data.ortho_scale = scale
        camera.data.clip_start, camera.data.clip_end = room * 0.01, room * 4
        camera.location = view.right * across + Vector((0, 0, up)) + view.toward * (max(depth) + room)
        camera.rotation_euler = (-view.toward).to_track_quat("-Z", "Y").to_euler()
        scene.render.resolution_x, scene.render.resolution_y = (n * zoom for n in size)
        crop=camera_setup(scene,view,box,zoom) if perspective(view) else np.s_[:,:]
        scene.render.filepath = str(path.absolute())
        if "FINISHED" not in bpy.ops.render.render(scene=scene.name, write_still=True):
            raise RuntimeError("Render failed")
        found = pixels(path)[crop]
        path.unlink()
        return found


class Turned:
    def __init__(self, degrees, unit):
        a = np.radians(degrees)
        self.right, self.toward, self.unit = Vector((np.cos(a), np.sin(a), 0)), Vector((np.sin(a), -np.cos(a), 0)), unit

    def place(self, x, y):
        return x * self.unit, -y * self.unit


def turned(stage, degrees, across, heights, unit, path):
    (a0, a1), (z0, z1) = across, heights
    box = [round(v / unit) for v in (a0, -z1, a1, -z0)]
    painted = stage.shoot(Turned(degrees, unit), box, 1, path.with_name(f"{path.stem}-model.png"))
    return painted[..., :3] * painted[..., 3:] + (1 - painted[..., 3:])


def around(stage, path, save=save_picture):
    corners = np.array([list(c) for c in stage.corners])
    room = 0.03 * float(np.ptp(corners[:, 2]))
    heights = corners[:, 2].min() - room, corners[:, 2].max() + room
    spans = [corners @ np.array(Turned(degrees, 1).right) for degrees in AROUND]
    spans = [(span.min() - room, span.max() + room) for span in spans]
    unit = max((heights[1] - heights[0]) / 900, sum(b - a for a, b in spans) / 2000)
    pictures = [turned(stage, degrees, span, heights, unit, path) for degrees, span in zip(AROUND, spans)]
    gap = np.full((len(pictures[0]), 6, 3), 0.6)
    save(np.concatenate([part for picture in pictures for part in (picture, gap)][:-1], axis=1), path)


def lines_of(view, curves):
    if not curves:
        return view.drawing()
    corner = np.array(view.box[:2])
    drawn = [("outline" if curve.get("group")=="silhouette" else "detail",
              np.asarray(curve["pixels"] if "pixels" in curve else [view.to_pixel(*p) for p in curve["points"]]) - corner)
             for curve in curves.values()]
    return drawn + [line for line in view.drawing() if line[0] == "outline"]


def panels(view, stage, box, path, curves=None, ruled=False, save=save_picture):
    x0, y0, x1, y1 = box
    zoom = int(np.clip(round(1000 / max(x1 - x0, y1 - y0)), 1, 16))
    painted = stage.shoot(view, box, zoom, path.with_name(f"{path.stem}-model.png"))
    a, b = x0 - view.box[0], y0 - view.box[1]
    drawn = np.clip(enlarged(view.picture[b : b + y1 - y0, a : a + x1 - x0, :3], zoom), 0, 1)
    alpha = painted[..., 3:]
    plain = painted[..., :3] * alpha + (1 - alpha)
    lined = (painted[..., :3] * 0.75 + 0.25) * alpha + (1 - alpha)
    thick = max(1, round(zoom / 4))
    for kind, points in lines_of(view, curves):
        draw(lined, (points - (a, b)) * zoom, RED if kind == "outline" else BLUE, thick + (kind == "outline"))
    if ruled:
        grid_lines(lined, view, step_for(view, zoom), zoom, (x0, y0))
    gap = np.full((len(drawn), max(6, zoom), 3), 0.6)
    save(np.concatenate([drawn, gap, plain, gap, lined], axis=1), path)


def boxed(view, low, high):
    low = np.maximum(np.floor(low).astype(int), view.box[:2])
    high = np.minimum(np.ceil(high).astype(int), view.box[2:])
    return (*low.tolist(), *high.tolist()) if (high - low > 4).all() else None


def show(objects, views, folder, closes=(), curves=None, margin=8, save=save_picture):
    stage, curves, made = Stage(objects), curves or {}, []
    corners = np.array([list(c) for c in stage.corners])
    for view in views:
        spots = flat(view, corners)
        box = boxed(view, spots.min(axis=0) - margin, spots.max(axis=0) + margin)
        if box:
            made.append(f"{view.name}.png")
            panels(view, stage, box, folder / made[-1], curves.get(view.name), save=save)
    made.append("turned.png")
    around(stage, folder / made[-1], save)
    by_name = {view.name: view for view in views}
    for number, (name, a0, a1, z0, z1) in enumerate(closes, 1):
        if name not in by_name:
            made.append(f"close-{number}-turned-{name}.png")
            path = folder / made[-1]
            save(turned(stage, float(name), (a0, a1), (z0, z1), max(a1 - a0, z1 - z0) / 900, path), path)
            continue
        view = by_name[name]
        spots = np.array([view.to_pixel(a, z) for a in (a0, a1) for z in (z0, z1)])
        box = boxed(view, spots.min(axis=0), spots.max(axis=0))
        if box is None:
            raise ValueError(f"--close {name}: the area lies outside the view")
        made.append(f"close-{number}-{name}.png")
        panels(view, stage, box, folder / made[-1], curves.get(name), True, save)
    return made


def close_up(text):
    name, *numbers = text.split(",")
    if len(numbers) != 4 or float(numbers[0]) >= float(numbers[1]) or float(numbers[2]) >= float(numbers[3]):
        raise argparse.ArgumentTypeError("Expected VIEW,ACROSS0,ACROSS1,Z0,Z1")
    return name, *map(float, numbers)


def parse_args():
    p = argparse.ArgumentParser(description="Show the reference, the model from the same side, and the drawn lines over the model.")
    p.add_argument("--study", type=Path, required=True, help="Directory written by study_sheet.py")
    p.add_argument("--curves", type=Path, help="curves.json of trace_sheet.py. Shows your own curves in place of the lines found in the picture")
    p.add_argument("--out", type=Path, required=True, help="New directory")
    p.add_argument("--finished", action="store_true", help="The model was not built from this study, such as one you were asked to review")
    p.add_argument("--scene", help="Exact scene name, defaults to the active scene")
    p.add_argument("--collection", help="Exact collection name, includes descendants")
    p.add_argument("--include", help="Keep matching object names (regular expression)")
    p.add_argument("--exclude", help="Skip matching object names (regular expression)")
    p.add_argument("--close", type=close_up, action="append", default=[], metavar="VIEW,A0,A1,Z0,Z1", help="Enlarge one area under a grid in Blender units. VIEW is a view of the study, or degrees round the model from 0 to 360: 45 is its front left")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    args.frame = None
    if not bpy.app.background or not bpy.data.filepath:
        p.error("Open a .blend in a separate background Blender process")
    if args.out.exists() or args.out.is_symlink():
        p.error("--out must be a new directory")
    return args


def main():
    args = parse_args()
    if not args.finished:
        require(args.study).new_run(args.out)
    views = open_study(args.study)[0]
    names = {view.name for view in views}
    for name, *_ in args.close:
        if name not in names and not name.replace(".", "", 1).isdigit():
            raise ValueError(f"--close: {name!r} is neither a view nor an angle. Views: {sorted(names)}")
    curves = None
    if args.curves:
        with args.curves.open(encoding="utf-8") as fp:
            curves = {name: view["curves"] for name, view in json.load(fp)["views"].items()}
    scene = bpy.data.scenes[args.scene] if args.scene else bpy.context.scene
    selected, _ = select_objects(scene, args)
    if not selected:
        raise ValueError("No visible mesh in the requested scope")
    args.out.mkdir(parents=True)
    seals = {}

    def save(picture, path):
        seals[path.name] = seal(f"{args.out.name} {path.name}", coded(picture, path))

    made = show(selected, views, args.out, args.close, curves, save=save_picture if args.finished else save)
    print("Open every picture: " + ", ".join(str(args.out / name) for name in made))
    if not args.finished:
        steps = Steps(args.study)
        steps.record_run(args.out,seals,[Path(bpy.data.filepath)],review=False,overlay=[obj.name for obj in selected])
        print("Diagnostic only. A general overlay cannot close a part cycle")
        print(steps.closing())


if __name__ == "__main__":
    main()
