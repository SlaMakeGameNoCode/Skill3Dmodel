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
    from uv_overlap import intersections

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


if __name__ == "__main__":
    action, work, scripts = sys.argv[sys.argv.index("--") + 1 :]
    if action == "create":
        fixture(Path(work))
    elif action == "verify":
        inspect_stage(Path(work))
        check_uv(Path(scripts))
    else:
        raise ValueError(action)
