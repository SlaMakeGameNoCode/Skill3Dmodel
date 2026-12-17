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


if __name__ == "__main__":
    action, work, scripts = sys.argv[sys.argv.index("--") + 1 :]
    if action == "create":
        fixture(Path(work))
    elif action == "verify":
        inspect_stage(Path(work))
        check_uv(Path(scripts))
        check_fixed_caps(Path(scripts))
    else:
        raise ValueError(action)
