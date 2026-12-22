"""Make disposable Blender assets or inspect the smoke test outputs inside Blender."""

import json
import sys
from pathlib import Path

import bpy
import numpy as np


def fixture(root):
    scene = bpy.context.scene
    scene.name = "Model"
    character = bpy.data.collections.new("Character")
    scene.collection.children.link(character)
    nested = bpy.data.collections.new("Detail")
    character.children.link(nested)
    body = bpy.data.objects["Cube"]
    body.name = "Cage"
    for c in list(body.users_collection):
        c.objects.unlink(body)
    character.objects.link(body)
    body.location.z = 1
    body.scale.y = 0.75
    while body.data.uv_layers:
        body.data.uv_layers.remove(body.data.uv_layers[0])
    body.shape_key_add(name="Basis")
    lift = body.shape_key_add(name="Lift")
    for p in lift.data:
        if p.co.z > 0:
            p.co.z += 1
    lift.value = 0.5
    sub = body.modifiers.new("Preview", "SUBSURF")
    sub.subdivision_type = "SIMPLE"
    sub.levels = 1
    sub.render_levels = 2
    sub.driver_add("show_viewport").driver.expression = "1"
    body.keyframe_insert(data_path="location", frame=1)
    body.location.x = 4
    body.keyframe_insert(data_path="location", frame=2)
    scene.frame_set(1)

    mat = bpy.data.materials.new("Skin")

    def patch(name, faces, uv, y):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(u - 0.5, y, v + 0.25) for u, v in uv], [], faces)
        mesh.update()
        layer = mesh.uv_layers.new(name="Atlas")
        for loop in mesh.loops:
            layer.uv[loop.index].vector = uv[loop.vertex_index]
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(name, mesh)
        nested.objects.link(obj)
        return obj

    patch("Panel", [(0, 1, 2), (0, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], -0.8)
    patch("Stack", [(0, 1, 2)], [(0, 0), (1, 1), (1, 0)], -0.85)
    hidden = patch("Hidden", [(0, 1, 2)], [(0, 0), (1, 1), (1, 0)], -10)
    hidden.hide_render = True
    scene.collection.objects.link(body.copy())
    other = bpy.data.scenes.new("Other")
    other.collection.objects.link(body.copy())
    bpy.context.window.scene = other
    img = bpy.data.images.new("Plate", width=800, height=1200)
    img.filepath_raw = str(root / "front.png")
    img.file_format = "PNG"
    img.save()
    hits = bpy.data.images.new("Bake hits", width=8, height=4, alpha=False, is_data=True)
    pixels = np.ones((4, 8, 4), dtype=np.float32)
    pixels[0, 2, :3] = 0
    hits.pixels.foreach_set(pixels.ravel())
    hits.filepath_raw = str(root / "hits.png")
    hits.file_format = "PNG"
    hits.save()
    bpy.ops.wm.save_as_mainfile(filepath=str(root / "input.blend"))


def inspect_stage(root):
    scene = bpy.context.scene
    assert scene.camera.data.type == "ORTHO"
    assert not any(o.type == "MESH" for o in scene.objects)
    guide = bpy.data.objects["Front | Crown"]
    assert guide["evidence"] == "inferred" and guide.empty_display_type == "SPHERE"
    assert bpy.data.objects["Front | Plate"].data.packed_file
    assert bpy.context.view_layer.layer_collection.children["Guides | Profile"].hide_viewport
    profile = bpy.data.objects["Profile | Orthographic"]
    assert profile.location.x < 0
    eye = bpy.data.objects["Profile | EyeLine"]
    local = profile.matrix_world.inverted() @ eye.location
    assert abs(local.x - (262 - 300) / 900) < 1e-5
    assert abs(local.y - (500 - 150) / 900) < 1e-5
    report = json.loads(bpy.data.texts["Reference measurements.json"].as_string())
    delta = report["profile_minus_front_z"]["Chin"]
    assert abs(delta - ((950 - 192) / 900 - (1140 - 230) / 1080)) < 1e-7
    for file in (root / "review").glob("*.png"):
        image = bpy.data.images.load(str(file))
        assert tuple(image.size) == (96, 96)
        alpha = np.array(image.pixels[:]).reshape(96, 96, 4)[:, :, 3]
        assert np.count_nonzero(alpha > 0.9) > 100
        assert alpha[[0, -1]].max() == 0 and alpha[:, [0, -1]].max() == 0


def check_uv(script_dir):
    sys.path.insert(0, str(script_dir))
    from low_poly import islands
    from uv_overlap import bake_coverage, intersections

    a = [[0, 0], [1, 0], [1, 1]]
    b = [[0, 0], [1, 1], [0, 1]]
    zero = [[0, 0], [1, 1], [0, 0]]
    bad = [[0, 0], [np.nan, 0], [0, 1]]
    out = intersections([a, b, a[::-1], zero, bad])
    assert out["positive_area_pairs"] == 1
    assert out["skipped_collapsed"] == out["skipped_nonfinite"] == 1
    cells = np.asarray([np.array([a, b]) + [i, j] for i in range(20) for j in range(14)])
    grid = cells.reshape(-1, 3, 2)
    assert intersections(grid)["positive_area_pairs"] == 0
    assert intersections(np.concatenate([grid, grid]))["positive_area_pairs"] == len(grid)
    big = [[-10, -10], [60, -10], [-10, 60]]
    assert intersections([*grid, big])["positive_area_pairs"] == len(grid)
    assert intersections([a] * 140)["positive_area_pairs"] == 140 * 139 // 2
    # Cover reversed winding, shared edges, a partial row block and an empty bake.
    grid = np.array([a, b[::-1]], dtype=float)
    empty = np.zeros((130, 75), dtype=bool)
    result = bake_coverage([grid], ["Panel"], empty)
    assert result["missed_texels"] == result["expected_texels"] == 130 * 75
    assert result["hit_texels"] == 0
    try:
        bake_coverage([grid + 1], ["UDIM"], empty)
    except ValueError:
        pass
    else:
        raise AssertionError("Out-of-tile masks must not silently wrap")

    # A stacked duplicate with distinct vertex IDs remains a separate island.
    plane = bpy.data.meshes.new("Seams")
    coords = [(0, 0), (1, 0), (1, 1), (0, 1)]
    plane.from_pydata([(x, y, z) for z in (0, 1) for x, y in coords], [],
                      [(0, 1, 2), (0, 2, 3), (4, 5, 6, 7)])
    layer = plane.uv_layers.new()
    for loop in plane.loops:
        layer.uv[loop.index].vector = coords[loop.vertex_index % 4]
    assert islands(plane) == 2
    layer.uv[3].vector = (0, 0.25)
    assert islands(plane) == 3


def check_fixed_caps(script_dir):
    sys.path.insert(0, str(script_dir))
    import bmesh
    from quad_loops import orb

    verts, faces = orb()
    mesh = bpy.data.meshes.new("Orb")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new("Orb", mesh)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new("Fixed", "TRIANGULATE")
    mod.quad_method = "FIXED"
    mod.ngon_method = "BEAUTY"
    dg = bpy.context.evaluated_depsgraph_get()
    result = obj.evaluated_get(dg).data
    expected = {frozenset(t) for a, b, c, d in faces for t in ((a, b, c), (a, c, d))}
    assert len(mesh.polygons) == 60 and len(result.polygons) == 120
    assert {frozenset(p.vertices) for p in result.polygons} == expected
    bm = bmesh.new()
    bm.from_mesh(result)
    assert bm.calc_volume(signed=True) > 0 and all(e.is_contiguous for e in bm.edges)
    assert all(f.calc_area() > 0 for f in bm.faces)
    bm.free()


def check_edge_flow(root, script_dir):
    sys.path.insert(0, str(script_dir))
    from blender_review import array
    from edge_flow import inspect
    from quad_loops import orb

    def flow(points, faces, scale=(1, 1, 1)):
        mesh = bpy.data.meshes.new("Flow")
        mesh.from_pydata([(*p, 0)[:3] for p in points], [], faces)
        mesh.update()
        return inspect(mesh, np.diag([*scale, 1.0]), array)

    square = [(0, 0), (1, 0), (1, 1), (0, 1)]
    clean = flow(square, [(0, 1, 2, 3)])
    assert clean["quads"] == 1 and clean["corner_degrees"] == [90, 90] and not clean["poles"]
    assert not clean["skewed_quads"] and not clean["stretched_quads"]
    assert flow(square, [(0, 1, 2, 3)], (12, 1, 1))["stretched_quads"] == 0
    long = flow(square, [(0, 1, 2, 3)], (13, 1, 1))
    assert long["stretched_quads"] == 1 and long["examples"]["stretched_quads"][0]["world"] == [6.5, 0.5, 0]
    x, y = np.cos(np.radians(15)), np.sin(np.radians(15))
    lean = flow([(0, 0), (1, 0), (1 + x, y), (x, y), (-1, 0), (-1, -1)], [(4, 5, 0), (0, 1, 2, 3)])
    assert lean["other_faces"] == 1 and lean["skewed_quads"] == 1 and lean["corner_degrees"] == [15, 165]
    assert lean["examples"]["skewed_quads"][0]["index"] == 1
    folded = flow([(0, 0), (1, 0), (1, 0), (0, 1)], [(0, 1, 2, 3)])
    assert folded["skewed_quads"] == 1
    steps = [0, 1, 2, 3, 3.2]
    strip = flow([(x, y) for x in steps for y in (0, 1)], [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(4)])
    assert strip["crowded_quads"] == 0 and strip["crowded_area_percent"] == 0
    pinched = flow([(x, y) for x in [0, 1, 2, 3, 3.05] for y in (0, 1)], [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(4)])
    assert pinched["crowded_quads"] == 1 and pinched["crowded_area_percent"] == 1.64
    assert pinched["examples"]["crowded_quads"] == [{"index": 3, "times_smaller": 20.0, "world": [3.025, 0.5, 0.0]}]
    ball = flow(*orb(16, 8))
    assert ball["high_poles"] == 2 and ball["poles"]["8"] == 2 and ball["examples"]["high_poles"][0]["edges"] == 8
    only_triangle = flow(square[:3], [(0, 1, 2)])
    assert only_triangle["quads"] == 0 and only_triangle["other_faces"] == 1 and only_triangle["corner_degrees"] is None
    views = sorted((root / "wired").glob("*.png"))
    assert len(views) == 7
    for file in views:
        image = bpy.data.images.load(str(file))
        pixels = np.array(image.pixels[:]).reshape(-1, 4)
        solid = pixels[pixels[:, 3] > 0.99, :3].max(axis=1)
        assert (solid < 0.85 * np.median(solid)).sum() > 100, file.name


if __name__ == "__main__":
    action, work, scripts = sys.argv[sys.argv.index("--") + 1 :]
    if action == "create":
        fixture(Path(work))
    elif action == "verify":
        inspect_stage(Path(work))
        check_uv(Path(scripts))
        check_fixed_caps(Path(scripts))
        check_edge_flow(Path(work), Path(scripts))
    else:
        raise ValueError(action)
