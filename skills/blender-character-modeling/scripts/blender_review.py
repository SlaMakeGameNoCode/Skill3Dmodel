"""Audit evaluated mesh objects and optionally render aligned CPU clay turnarounds."""

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

VIEWS = {
    "front": (0, -1, 0),
    "three_quarter": (1, -1, 0),
    "side_pos_x": (1, 0, 0),
    "back": (0, 1, 0),
    "side_neg_x": (-1, 0, 0),
    "back_three_quarter": (-1, 1, 0),
    "top": (0, 0, 1),
}
FAULTS = {
    ("edge_flow", "other_faces"): "faces without four sides",
    ("edge_flow", "skewed_quads"): "skewed quads",
    ("soundness", "crossing_pairs"): "pairs of faces that cut through each other",
    ("soundness", "inside_out_shells"): "shells inside out",
}
JUDGED = {
    ("edge_flow", "high_poles"): "vertices with six or more edges",
    ("edge_flow", "stretched_quads"): "quads longer than 12:1",
    ("edge_flow", "crowded_quads"): "crowded quads",
}


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True, help="New directory")
    p.add_argument("--scene", help="Exact scene name, defaults to the active scene")
    p.add_argument("--collection", help="Exact collection name, includes descendants")
    p.add_argument("--frame", type=int, help="Defaults to the saved scene frame")
    p.add_argument("--include", help="Keep matching object names (regular expression)")
    p.add_argument("--exclude", help="Skip matching object names (regular expression)")
    p.add_argument("--exclude-modifier", help="Temporarily suppress matching modifier names (regex)")
    p.add_argument("--uv-domain", help="Material name regex for one shared texture set")
    p.add_argument("--uv-layer", help="Override the render UV for the overlap test")
    p.add_argument("--low-poly", action="store_true", help="Report face types, manifold checks and parts.csv")
    p.add_argument("--target-tris", type=int, help="Compare viewport triangles to a budget, implies --low-poly")
    p.add_argument("--bake-mask", type=Path, help="Undilated white-hit mask for --uv-domain, one tile")
    p.add_argument("--edge-flow", action="store_true", help="Report poles and quad shape on the base cage")
    p.add_argument("--soundness", action="store_true", help="Report faces that cross and shells that face inward")
    p.add_argument("--clay", action="store_true", help="Render seven orthographic views")
    p.add_argument("--wire", action="store_true", help="Draw mesh edges on the --clay views")
    p.add_argument("--size", type=int, default=512, help="Square render size in pixels")
    p.add_argument("--framing", type=Path, help="Reuse center and ortho scale from a prior report")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:
        p.error("Open a .blend in a separate background Blender process")
    if (args.uv_layer or args.bake_mask) and not args.uv_domain:
        p.error("--uv-layer and --bake-mask need --uv-domain")
    if args.wire and not args.clay:
        p.error("--wire needs --clay")
    if args.target_tris is not None:
        if args.target_tris < 1:
            p.error("--target-tris must be positive")
        args.low_poly = True
    if not 64 <= args.size <= 4096:
        p.error("--size must be between 64 and 4096")
    if args.out.exists() or args.out.is_symlink():
        p.error("--out must be a new directory")
    return args


def select_objects(scene, args):
    """Apply both render flags and current view-layer visibility."""
    if bpy.context.scene != scene:
        bpy.context.window.scene = scene
    if args.frame is not None:
        scene.frame_set(args.frame)
    view = bpy.context.view_layer
    view.update()
    keep = re.compile(args.include) if args.include else None
    omit = re.compile(args.exclude) if args.exclude else None
    allowed = set()
    found = False

    def visit(layer, in_scope):
        nonlocal found
        c = layer.collection
        in_scope = in_scope or c.name == args.collection
        found |= in_scope
        if layer.exclude or layer.hide_viewport or c.hide_viewport or c.hide_render:
            return
        if in_scope:
            allowed.update(c.objects)
        for child in layer.children:
            visit(child, in_scope)

    visit(view.layer_collection, args.collection is None)
    if not found:
        raise ValueError("Collection absent from the scene or hidden by a parent")
    skipped = Counter()
    selected = []
    for obj in scene.objects:
        if obj.type != "MESH":
            skipped["non_mesh"] += 1
        elif obj not in allowed or obj.hide_render or not obj.visible_get(view_layer=view):
            skipped["hidden_or_outside_collection"] += 1
        elif (keep and not keep.search(obj.name)) or (omit and omit.search(obj.name)):
            skipped["name_filter"] += 1
        else:
            selected.append(obj)
    return sorted(selected, key=lambda obj: obj.name), skipped


def render_issue(obj):
    """Explain any render geometry that a viewport mesh snapshot cannot prove."""
    if obj.instance_type != 'NONE':
        return f"{obj.instance_type} instance (make instances real)"
    if obj.type in {"EMPTY","CAMERA","LIGHT","LIGHT_PROBE","SPEAKER","ARMATURE","LATTICE"}:
        return None
    if obj.type == "CURVE":
        # A path with no faces can drive a rig. Never exempt bevels, planar fills,
        # or generated geometry merely because Blender calls their source a path.
        data = obj.data
        if (data.dimensions == "3D" and not data.extrude and not data.bevel_depth
                and data.bevel_object is None and not obj.modifiers and not obj.particle_systems):
            return None
    if obj.type != "MESH":
        return f"{obj.type} geometry (convert to mesh)"
    if not obj.visible_camera or obj.is_holdout or obj.is_shadow_catcher:
        return "hidden from camera, holdout or shadow catcher"
    if obj.particle_systems:
        return "particle system (realize the rendered geometry)"
    for mod in obj.modifiers:
        if mod.show_render != mod.show_viewport:
            return f"{mod.name} ({mod.type}) has different viewport and render visibility"
        if not mod.show_render:
            continue
        if mod.type == "NODES":
            return f"{mod.name} (realize instances and apply Geometry Nodes)"
        if mod.type in {"SUBSURF","MULTIRES"} and mod.levels != mod.render_levels:
            return f"{mod.name} has different viewport and render subdivision levels"
    return None


def character_objects(scene, args, *, drafting=False):
    """Record the complete rendered scope, including indirect geometry.

    A partially built unit may park later pieces in the viewport. From assembly
    onward a visible piece that disappears on render is a delivery error too.
    """
    selected, skipped = select_objects(scene, args)
    candidates = set()
    problems = set()

    def visit(layer, masked=False):
        collection = layer.collection
        if layer.exclude or collection.hide_render:
            return
        masked |= layer.holdout or layer.indirect_only
        for obj in collection.objects:
            if not obj.hide_render:
                candidates.add(obj)
                if masked and obj.type == "MESH":
                    problems.add(f"{obj.name}: holdout or indirect-only collection")
        for child in layer.children:
            visit(child, masked)

    for layer in scene.view_layers:
        if layer.use or layer == bpy.context.view_layer:
            visit(layer.layer_collection)
    for obj in candidates:
        if issue := render_issue(obj):
            problems.add(f"{obj.name}: {issue}")
    if not drafting:
        for obj in scene.objects:
            if obj not in candidates and obj.visible_get(view_layer=bpy.context.view_layer):
                if obj.type == "MESH" or render_issue(obj):
                    problems.add(f"{obj.name}: visible in the viewport but hidden from render")
    if problems:
        raise ValueError("Unchecked render geometry. Match the viewport to the delivered render "
                         "in both source and candidate files. " + " | ".join(sorted(problems)))
    renderable = {obj.name for obj in candidates if obj.type == "MESH"}
    names = {obj.name for obj in selected}
    missing = sorted(renderable - names)
    if missing:
        why = f"Collection {args.collection!r}" if args.collection else "Current viewport"
        raise ValueError(f"{why} includes {len(names)}/{len(renderable)} renderable meshes. "
                         f"Unchecked meshes: {', '.join(missing)}. Use the complete character and show "
                         "every renderable mesh in the audit view. Filtered diagnostics cannot certify delivery")
    if not names:
        raise ValueError("No visible mesh to audit")
    return selected, skipped


def mesh_coverage(objects, collection=None):
    names = sorted(obj.name for obj in objects)
    return dict(collection=collection, checked=len(names), renderable=len(names), names=names)


def suppress_modifiers(objects, pattern):
    """Disable selected viewport effects after frame evaluation in this process only."""
    match = re.compile(pattern)
    changes = {}
    muted = 0
    for obj in objects:
        mods = [m for m in obj.modifiers if match.search(m.name)]
        if not mods:
            continue
        changes[obj.name] = [m.name for m in mods]
        paths = {m.path_from_id("show_viewport") for m in mods}
        if obj.animation_data:
            for curve in obj.animation_data.drivers:
                if curve.data_path in paths and not curve.mute:
                    curve.mute = True
                    muted += 1
        for m in mods:
            m.show_viewport = False
    if not changes:
        raise ValueError("No modifier matches --exclude-modifier in the requested scope")
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    for obj in objects:
        if obj.name in changes:
            mods = obj.evaluated_get(deps).modifiers
            if any(mods[name].show_viewport for name in changes[obj.name]):
                raise RuntimeError(f"Could not disable driven modifiers on {obj.name}")
    return {"pattern": pattern, "muted_visibility_drivers": muted, "modifiers": changes}


def array(items, key, width, dtype):
    data = np.empty(len(items) * width, dtype=dtype)
    items.foreach_get(key, data)
    return data.reshape((-1, width))


def load_mask(path):
    image = bpy.data.images.load(str(path.resolve()), check_existing=False)
    try:
        image.colorspace_settings.name = "Non-Color"
        width, height = image.size
        if not width or not height or image.source != "FILE" or image.type != "IMAGE":
            raise ValueError("Expected one readable mask image")
        rgba = np.empty(width * height * 4, dtype=np.float32)
        image.pixels.foreach_get(rgba)
        red = rgba.reshape(height, width, 4)[:, :, 0]
        if not np.isfinite(red).all():
            raise ValueError("Non-finite bake mask")
        return red >= 0.5
    finally:
        bpy.data.images.remove(image)


def uv_stats(mesh):
    """Measure the render UV layer on the base cage, in UV coordinates."""
    layer = next((u for u in mesh.uv_layers if u.active_render), None)
    if layer is None:
        return None
    coords = array(layer.uv, "vector", 2, np.float32).astype(np.float64)
    mesh.calc_loop_triangles()
    corners = array(mesh.loop_triangles, "loops", 3, np.int32)
    a, b, c = coords[corners].transpose((1, 0, 2))
    ab, ac = b - a, c - a
    area = (ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]) * 0.5
    return {
        "layer": layer.name,
        "layers": list(mesh.uv_layers.keys()),
        "triangles": len(corners),
        "collapsed": int(np.count_nonzero(np.abs(area) <= 1e-12)),
        "negative_orientation": int(np.count_nonzero(area < -1e-12)),
        "nonfinite_corners": int(np.count_nonzero(~np.isfinite(coords).all(axis=1))),
        "outside_unit_square": int(
            np.count_nonzero(((coords < -1e-6) | (coords > 1.000001)).any(axis=1))
        ),
    }


def audit(obj, evaluated):
    mesh = evaluated.data
    mesh.calc_loop_triangles()
    indices = array(mesh.loop_triangles, "vertices", 3, np.int32)
    if not len(indices):
        return None
    matrix = np.array(evaluated.matrix_world, dtype=np.float64)
    local = array(mesh.vertices, "co", 3, np.float32)
    world = local @ matrix[:3, :3].T + matrix[:3, 3]
    if not np.isfinite(world).all():
        raise ValueError(f"Non-finite coordinates on {obj.name}")
    triangles = world[indices]
    a, b, c = triangles.transpose((1, 0, 2))
    cross = np.cross(b - a, c - a)
    # Exclude loose vertices from framing. Count edge incidence on polygons, before tessellation.
    bounds = [triangles.min(axis=(0, 1)).tolist(), triangles.max(axis=(0, 1)).tolist()]
    edges = array(mesh.loops, "edge_index", 1, np.int32)
    incidence = np.bincount(edges.ravel(), minlength=len(mesh.edges))
    base = obj.data
    base.calc_loop_triangles()
    keys = base.shape_keys
    return {
        "name": obj.name,
        "base_vertices": len(base.vertices),
        "base_polygons": len(base.polygons),
        "base_triangles": len(base.loop_triangles),
        "base_render_uv": uv_stats(base),
        "shape_keys": {k.name: k.value for k in keys.key_blocks} if keys else {},
        "materials": [s.material.name if s.material else None for s in obj.material_slots],
        "modifier_types": [m.type for m in obj.modifiers if m.show_viewport],
        "different_render_settings": [
            m.name
            for m in obj.modifiers
            if m.show_viewport != m.show_render
            or (m.type in {"SUBSURF", "MULTIRES"} and m.levels != m.render_levels)
        ],
        "evaluated_vertices": len(mesh.vertices),
        "evaluated_triangles": len(indices),
        "zero_area_triangles": int(np.count_nonzero((cross == 0).all(axis=1))),
        "loose_edges": int(np.count_nonzero(incidence == 0)),
        "boundary_edges": int(np.count_nonzero(incidence == 1)),
        "edges_over_two_faces": int(np.count_nonzero(incidence > 2)),
        "world_bounds": bounds,
    }


def framing(bounds, path):
    center = bounds.mean(axis=0)
    x, y, z = bounds[1] - bounds[0]
    extent = float(max(math.hypot(x, y), z))
    scale = extent * 1.12
    if path:
        with path.open(encoding="utf-8") as fp:
            prior = json.load(fp)["framing"]
        center = np.asarray(prior["center"], dtype=float)
        scale = float(prior["ortho_scale"])
    if center.shape != (3,) or not np.isfinite(center).all() or not math.isfinite(scale) or scale <= 0:
        raise ValueError("Invalid center or ortho scale")
    offsets = np.abs(bounds - center).max(axis=0)
    return {
        "center": center.tolist(),
        "ortho_scale": scale,
        "possible_crop": bool(max(math.hypot(*offsets[:2]), offsets[2]) * 2 > scale),
    }


def tally(rows, wanted, most=5):
    found = []
    for (group, key), label in wanted.items():
        parts = sorted(((row[group][key], row["name"]) for row in rows if row.get(group, {}).get(key)), reverse=True)
        if parts:
            named = ", ".join(f"{name} {count}" for count, name in parts[:most]) + (f" and {len(parts) - most} more parts" if len(parts) > most else "")
            found.append(f"{sum(count for count, _ in parts)} {label} ({named})")
    return found


def verdict(rows):
    faults, judged = tally(rows, FAULTS), tally(rows, JUDGED)
    missing = [option for option, group in (("--edge-flow", "edge_flow"), ("--soundness", "soundness")) if group not in rows[0]]
    bare = [f'{row["name"]} {rim["world"]}' for row in rows for rim in row.get("edge_flow", {}).get("openings", ()) if rim["rings"] < 2]
    if bare:
        judged.append(f"openings with fewer than two rings round them ({', '.join(bare[:5])})")
    state = "FAILS" if faults else "IS HALF MEASURED" if missing else "PASSES"
    lines = [f"MESH {state}" + (": " + ", ".join(faults) if faults else f": add {' and '.join(missing)}" if missing else "")]
    return not faults and not missing, lines + ([f"Judge by eye in the wireframe: {'; '.join(judged)}"] if judged else [])


def poor_quads(obj, evaluated, edge_flow):
    if len(obj.data.polygons) != len(evaluated.data.polygons):
        return np.zeros(0, dtype=int)
    flow = edge_flow.Flow(obj.data, np.array(obj.matrix_world, dtype=np.float64), array)
    return np.flatnonzero(flow.other | flow.skewed | flow.stretched)


def flat_material(name, color):
    ink = bpy.data.materials.new(name)
    if ink.node_tree is None:
        ink.use_nodes = True
    tree = ink.node_tree
    tree.nodes.clear()
    flat = tree.nodes.new("ShaderNodeEmission")
    flat.inputs["Color"].default_value = (*color, 1)
    tree.links.new(flat.outputs[0], tree.nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return ink


class Clay:
    """Detached mesh snapshots in a scene of their own. The input scene, lights and shaders stay separate."""

    def __init__(self, snapshots, wire=False, marks=None, samples=16):
        scene = self.scene = bpy.data.scenes.new("Clay review")
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = samples
        scene.cycles.use_denoising = False
        scene.cycles.max_bounces = 1
        scene.render.film_transparent = True
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.world = bpy.data.worlds.new("Soft ambient")
        scene.world.color = (0.45, 0.45, 0.45)
        clay = bpy.data.materials.new("Neutral clay")
        clay.diffuse_color = (0.58, 0.60, 0.63, 1)
        clay.roughness = 0.85
        ink = flat_material("Edge lines", (0.01, 0.015, 0.04)) if wire else None
        fault = flat_material("Marked faces", (0.9, 0.05, 0.05)) if marks else None
        self.wires, self.parts = [], []
        for number, (mesh, matrix) in enumerate(snapshots):
            mesh.materials.clear()
            mesh.materials.append(clay)
            chosen = np.zeros(len(mesh.polygons), dtype=np.int32)
            if marks:
                mesh.materials.append(fault)
                chosen[marks[number]] = 1
            mesh.polygons.foreach_set("material_index", chosen)
            mesh.transform(matrix)
            self.parts.append([self.link(mesh)])
            if wire:
                lines = mesh.copy()
                for slot in range(len(lines.materials)):
                    lines.materials[slot] = ink
                self.parts[-1].append(self.link(lines))
                edges = self.parts[-1][-1].modifiers.new("Edge lines", "WIREFRAME")
                edges.offset = 0
                edges.use_even_offset = False
                self.wires.append(edges)
        camera = bpy.data.cameras.new("Orthographic")
        self.camera = scene.camera = self.link(camera)
        camera.type = "ORTHO"
        sun = bpy.data.lights.new("Key", "SUN")
        sun.energy = 3.0
        sun.angle = math.radians(18)
        self.key = self.link(sun)

    def link(self, data):
        obj = bpy.data.objects.new(data.name, data)
        self.scene.collection.objects.link(obj)
        return obj

    def show_only(self, numbers):
        for number, pair in enumerate(self.parts):
            for obj in pair:
                obj.hide_render = number not in numbers

    def shoot(self, direction, center, across, reach, size, path, unit=None):
        """Render size = (width, height) pixels. across is what the longer side holds in Blender units, unit the width of a pixel"""
        normal = Vector(direction).normalized()
        orientation = (-normal).to_track_quat("-Z", "Y")
        self.scene.render.resolution_x, self.scene.render.resolution_y = size
        camera = self.camera.data
        camera.ortho_scale = across
        camera.clip_start, camera.clip_end = max(1e-6, reach * 0.001), reach * 8
        thick = (unit or across / max(size)) * 1.5
        for wire in self.wires:
            if wire.thickness != thick:
                wire.thickness = thick
        self.camera.location = Vector(center) + normal * (reach * 3)
        self.camera.rotation_euler = orientation.to_euler()
        light_position = orientation @ Vector((-0.55, 0.85, 1.0))
        self.key.rotation_euler = (-light_position).to_track_quat("-Z", "Y").to_euler()
        self.scene.render.filepath = str(path.absolute())
        if "FINISHED" not in bpy.ops.render.render(scene=self.scene.name, write_still=True):
            raise RuntimeError(f"Render failed for {path.stem}")


def clay_views(snapshots, args, frame, views=None, frames=None, marks=None):
    clay, outputs = Clay(snapshots, args.wire, marks), []
    for name, direction in (views or VIEWS).items():
        near = (frames or {}).get(name, frame)
        clay.shoot(direction, near["center"], near["ortho_scale"], frame["ortho_scale"], (args.size, args.size), args.out / f"{name}.png")
        outputs.append(f"{name}.png")
    return outputs


def main():
    args = parse_args()
    if args.uv_domain or args.low_poly or args.edge_flow or args.soundness:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    if args.low_poly:
        import low_poly
    if args.edge_flow:
        import edge_flow
    if args.soundness:
        import soundness
    scene = bpy.data.scenes[args.scene] if args.scene else bpy.context.scene
    selected, skipped = select_objects(scene, args)
    suppressed = suppress_modifiers(selected, args.exclude_modifier) if args.exclude_modifier else None
    deps = bpy.context.evaluated_depsgraph_get()
    rows, snapshots, included, shapes, marks = [], [], [], [], []
    for obj in selected:
        ev = obj.evaluated_get(deps)
        row = audit(obj, ev)
        if row is None:
            skipped["no_evaluated_faces"] += 1
            continue
        if args.low_poly:
            row["low_poly"] = low_poly.inspect(obj.data, ev.data)
        if args.edge_flow:
            row["edge_flow"] = edge_flow.inspect(obj.data, np.array(obj.matrix_world, dtype=np.float64), array)
        if args.soundness:
            shapes.append(soundness.geometry(ev, array))
        rows.append(row)
        included.append(obj)
        if args.clay:
            snapshots.append(
                (bpy.data.meshes.new_from_object(ev, depsgraph=deps), ev.matrix_world.copy())
            )
            if args.wire and args.edge_flow:
                marks.append(poor_quads(obj, ev, edge_flow))
    if not rows:
        raise ValueError("No visible mesh faces in the requested scope")
    if args.soundness:
        for row, found in zip(rows, soundness.inspect(shapes)):
            row["soundness"] = found
    boxes = np.asarray([row["world_bounds"] for row in rows])
    bounds = np.stack((boxes[:, 0].min(axis=0), boxes[:, 1].max(axis=0)))
    frame = framing(bounds, args.framing)
    keys = (
        "base_vertices",
        "base_polygons",
        "base_triangles",
        "evaluated_vertices",
        "evaluated_triangles",
        "zero_area_triangles",
        "loose_edges",
        "boundary_edges",
        "edges_over_two_faces",
    )
    totals = {k: sum(row[k] for row in rows) for k in keys}
    totals["meshes"] = len(rows)
    uv = [r["base_render_uv"] for r in rows if r["base_render_uv"] is not None]
    totals["without_base_render_uv"] = len(rows) - len(uv)
    for key in ("collapsed", "negative_orientation", "nonfinite_corners", "outside_unit_square"):
        totals["base_uv_" + key] = sum(u[key] for u in uv)
    totals["different_modifier_settings"] = sum(bool(r["different_render_settings"]) for r in rows)
    if args.edge_flow:
        totals |= edge_flow.summarize(rows)
    if args.soundness:
        totals |= soundness.summarize(rows)
    report = {
        "source": Path(bpy.data.filepath).name,
        "scene": scene.name,
        "view_layer": bpy.context.view_layer.name,
        "frame": scene.frame_current,
        "suppressed": suppressed,
        "collection": args.collection,
        "include": args.include,
        "exclude": args.exclude,
        "blender_version": bpy.app.version_string,
        "units": "Blender units",
        "world_bounds": bounds.tolist(),
        "framing": frame,
        "skipped": dict(skipped),
        "totals": totals,
        "objects": rows,
        "limits": [
            "Viewport evaluation of mesh objects. Instances and non-mesh objects are omitted.",
            "UV indicators use the base render layer. Padding and texture links are unchecked.",
            "Clay is opaque. Shaders, transparency and shader displacement are omitted.",
        ],
    }
    if args.low_poly:
        report["low_poly"] = low_poly.summarize(rows, args.target_tris)
        report["limits"].append(
            "BMesh manifold checks include open edges."
            + ("" if args.soundness else " Self-intersections and contacts are unchecked.")
        )
    if args.uv_domain:
        from uv_overlap import check_domain

        mask = load_mask(args.bake_mask) if args.bake_mask else None
        report["uv_overlap"] = check_domain(
            included, re.compile(args.uv_domain), args.uv_layer, array, mask=mask
        )
        if mask is not None:
            report["limits"].append(
                "The hit mask cannot distinguish a wrong donor or separate overlapping UVs."
            )
    else:
        report["limits"].append("UV overlap was not tested.")
    args.out.mkdir(parents=True)
    if args.low_poly:
        low_poly.write_parts(args.out / "parts.csv", rows)
    if args.clay:
        report["clay_views"] = clay_views(snapshots, args, frame, marks=marks)
        report["image_size"] = [args.size, args.size]
    with (args.out / "report.json").open("x", encoding="utf-8") as fp:
        json.dump(report, fp, indent=2, allow_nan=False, ensure_ascii=False)
        fp.write("\n")
    print(json.dumps(totals))
    if args.edge_flow or args.soundness:
        print("\n".join(verdict(rows)[1]))


if __name__ == "__main__":
    main()
