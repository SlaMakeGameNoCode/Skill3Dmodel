"""Build a separate, normalized orthographic reference stage in background Blender."""

import argparse
import json
import math
import sys
from pathlib import Path


def read_sheet(path):
    with Path(path).open(encoding="utf-8") as fp:
        sheet = json.load(fp)
    required = {"image_size", "axis_x", "top_y", "ground_y", "landmarks"}
    if not isinstance(sheet, dict) or not required.issubset(sheet):
        raise ValueError(f"{path} needs {sorted(required)}")
    unknown = sheet.keys() - required - {"inferred", "spans"}
    if unknown:
        raise ValueError(f"Unknown sheet fields: {sorted(unknown)}")
    if not isinstance(sheet["image_size"], list) or len(sheet["image_size"]) != 2:
        raise ValueError("image_size expects [width, height]")
    w, h = sheet["image_size"]
    if not all(type(n) is int and n > 0 for n in (w, h)):
        raise ValueError("image_size expects two positive integers")

    def valid(x, limit):
        return type(x) in (int, float) and math.isfinite(x) and 0 <= x <= limit

    axis, top, floor = sheet["axis_x"], sheet["top_y"], sheet["ground_y"]
    if not (valid(axis, w) and valid(top, h) and valid(floor, h) and top < floor):
        raise ValueError("Place axis_x, top_y and ground_y within the image, top above ground")
    points = sheet["landmarks"]
    if not isinstance(points, dict) or not points:
        raise ValueError("Supply named landmarks")
    for name, pair in points.items():
        if not name.strip() or not isinstance(pair, list) or len(pair) != 2:
            raise ValueError(f"Expected a named [x,y] landmark at {name!r}")
        if not (valid(pair[0], w) and valid(pair[1], h)):
            raise ValueError(f"Out-of-bounds or invalid landmark: {name}")
    inferred = sheet.get("inferred", [])
    if not isinstance(inferred, list) or not all(isinstance(p, str) and p in points for p in inferred):
        raise ValueError("Every inferred landmark must be declared")
    spans = sheet.get("spans", {})
    if not isinstance(spans, dict) or any(not label.strip() for label in spans):
        raise ValueError("spans must map labels to pairs of landmarks")
    for label, pair in spans.items():
        if (
            not isinstance(pair, list)
            or len(pair) != 2
            or pair[0] == pair[1]
            or not all(isinstance(k, str) and k in points for k in pair)
        ):
            raise ValueError(f"Invalid span {label!r}")
    return sheet


def normalize(sheet, x, y):
    height = sheet["ground_y"] - sheet["top_y"]
    return (x - sheet["axis_x"]) / height, (sheet["ground_y"] - y) / height


def measurements(sheet):
    pts = {k: normalize(sheet, *p) for k, p in sheet["landmarks"].items()}
    widths = {k: abs(pts[a][0] - pts[b][0]) for k, (a, b) in sheet.get("spans", {}).items()}
    return {
        "landmarks_u_z": pts,
        "inferred": sheet.get("inferred", []),
        "horizontal_spans_over_height": widths,
    }


def build_view(scene, label, spec, image_path, facing):
    import bpy
    from mathutils import Vector

    group = bpy.data.collections.new("Guides | " + label)
    scene.collection.children.link(group)
    group.hide_render = True
    front = label == "Front"
    right = Vector((1, 0, 0) if front else (0, 1 if facing == "left" else -1, 0))
    up = Vector((0, 0, 1))
    normal = right.cross(up)
    rotation = (-normal).to_track_quat("-Z", "Y")

    def position(x, y, depth=0.0):
        u, z = normalize(spec, x, y)
        return right * u + up * z + normal * depth

    def add(name, data, location):
        obj = bpy.data.objects.new(label + " | " + name, data)
        obj.location = location
        obj["reference_guide"] = True
        group.objects.link(obj)
        return obj

    w, h = spec["image_size"]
    extent = max(w, h) / (spec["ground_y"] - spec["top_y"])
    if image_path:
        img = bpy.data.images.load(str(image_path.resolve()), check_existing=True)
        if tuple(img.size) != (w, h):
            raise ValueError(f"{label} image dimensions {tuple(img.size)} differ from {(w, h)}")
        img.pack()
        # An image empty cannot contribute geometry to a character export.
        plane = add("Plate", None, position(w / 2, h / 2, -0.02))
        plane.empty_display_type = "IMAGE"
        plane.data = img
        plane.rotation_euler = rotation.to_euler()
        plane.empty_display_size = extent
        plane.empty_image_depth = "BACK"
        plane.empty_image_side = "FRONT"
        plane.color[3] = 0.65
        plane.hide_select = True

    for key, (x, y) in spec["landmarks"].items():
        mark = add(key, None, position(x, y))
        guess = key in spec.get("inferred", [])
        mark.empty_display_type = "SPHERE" if guess else "PLAIN_AXES"
        mark.empty_display_size = 0.007
        mark.show_name = True
        mark.show_in_front = True
        mark["evidence"] = "inferred" if guess else "observed"
        mark["source_pixels"] = [float(x), float(y)]

    guide = bpy.data.curves.new(label + " | Measurement lines", "CURVE")
    guide.dimensions = "3D"

    def line(p, q):
        spline = guide.splines.new("POLY")
        spline.points.add(1)
        for knot, point in zip(spline.points, (p, q)):
            knot.co = (*position(*point), 1)

    for level in (spec["top_y"], spec["ground_y"]):
        line((0, level), (w, level))
    line((spec["axis_x"], 0), (spec["axis_x"], h))
    for a, b in spec.get("spans", {}).values():
        line(spec["landmarks"][a], spec["landmarks"][b])
    lines = add("Measurement lines", guide, (0, 0, 0))
    lines.show_in_front = True
    lines.hide_select = True

    data = bpy.data.cameras.new(label + " | Orthographic")
    data.type = "ORTHO"
    data.ortho_scale = 1.08 * extent
    data.clip_end = max(100.0, 10.0 * extent)
    camera = bpy.data.objects.new(label + " | Orthographic", data)
    scene.collection.objects.link(camera)
    camera.location = position(w / 2, h / 2, max(3.0, 2.0 * extent))
    camera.rotation_euler = rotation.to_euler()
    return camera


def main():
    import bpy

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--front", required=True, type=Path)
    parser.add_argument("--profile", type=Path)
    parser.add_argument("--front-image", type=Path)
    parser.add_argument("--profile-image", type=Path)
    parser.add_argument("--profile-facing", choices=["left", "right"], default="left")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("Use a fresh background Blender process without an input .blend")
    if args.profile_image and not args.profile:
        parser.error("--profile-image needs --profile")
    out = args.out.absolute()
    if out.suffix.lower() != ".blend" or out.exists() or out.is_symlink():
        parser.error("--out must name a new .blend file")
    front = read_sheet(args.front)
    side = read_sheet(args.profile) if args.profile else None
    result = {"height_bu": 1, "front": measurements(front)}
    if side:
        result["profile"] = measurements(side)
        a, b = (result[k]["landmarks_u_z"] for k in ("front", "profile"))
        result["profile_minus_front_z"] = {k: b[k][1] - a[k][1] for k in sorted(a.keys() & b.keys())}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Reference stage"
    scene.render.resolution_x = scene.render.resolution_y = 1200
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1.0
    scene.camera = build_view(scene, "Front", front, args.front_image, args.profile_facing)
    if side:
        build_view(scene, "Profile", side, args.profile_image, args.profile_facing)
        # Start in the frontal view. Toggle guide collections to switch plates.
        bpy.context.view_layer.layer_collection.children["Guides | Profile"].hide_viewport = True
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
    report = bpy.data.texts.new("Reference measurements.json")
    report.write(json.dumps(result, indent=2, allow_nan=False))
    out.parent.mkdir(parents=True, exist_ok=True)
    if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(out)):
        raise RuntimeError(f"Could not write {out}")
    print("Reference stage saved", out)


if __name__ == "__main__":
    main()
