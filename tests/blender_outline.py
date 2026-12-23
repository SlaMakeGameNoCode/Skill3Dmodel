import json
import sys
from pathlib import Path

import bpy
import numpy as np

SHEET = {"image_size": [200, 300], "axis_x": 90, "top_y": 40, "ground_y": 240, "landmarks": {"Top": [90, 40]}}


def box(name, low, high):
    corners = [(x, y, z) for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(corners, [], faces)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, mesh))


def save(root, name, rgba):
    height, width = rgba.shape[:2]
    image = bpy.data.images.new(name, width=width, height=height, alpha=True, is_data=True)
    image.pixels.foreach_set(rgba[::-1].astype(np.float32).ravel())
    image.filepath_raw = str(root / f"{name}.png")
    image.file_format = "PNG"
    image.save()


def figure(dx=0, dy=0, flip=False):
    mask = np.zeros((300, 200), dtype=bool)
    mask[40 + dy : 240 + dy, 60 + dx : 120 + dx] = True
    arm = slice(30 + dx, 60 + dx) if flip else slice(120 + dx, 150 + dx)
    mask[80 + dy : 100 + dy, arm] = True
    return mask


def painted(mask):
    y, x = np.mgrid[0:1:300j, 0:1:200j]
    rgba = np.ones((300, 200, 4))
    rgba[..., :3] = np.stack([0.20 + 0.24 * y, 0.35 + 0.15 * x, 0.45 + 0.10 * x * y], axis=-1)
    rgba[mask, :3] = 0.9, 0.8, 0.7
    return rgba


def main():
    root = Path(sys.argv[sys.argv.index("--") + 1])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    box("Trunk", (-0.3, -0.2, 0.0), (0.3, 0.2, 2.0))
    box("Arm", (0.3, -0.1, 1.4), (0.6, 0.1, 1.6))
    box("Stray", (-0.9, -0.1, 0.0), (-0.8, 0.1, 2.5))
    save(root, "plain", painted(figure()))
    save(root, "back", painted(figure(flip=True)))
    save(root, "moved", painted(figure(5, -7)))
    fringe = figure()
    fringe[150:170, 120:132] = True
    save(root, "lump", painted(fringe))
    ruled = painted(figure())
    ruled[120:124, :, :3] = 0.1
    ruled[270:290, 170:200, :3] = 0.9
    save(root, "ruled", ruled)
    save(root, "drawn", np.repeat(figure()[..., None], 4, axis=2))
    y, x = np.mgrid[0:300, 0:200]
    floor = painted(figure())
    floor[(np.abs(x - 90) < 70) & (np.abs(y - 240) < 7) & ~figure(), :3] *= 0.7
    save(root, "shadow", floor)
    handle = figure()
    handle[150:200, 120:160] = True
    handle[155:195, 120:155] = False
    save(root, "handle", painted(handle))
    frame = {key: value for key, value in SHEET.items() if key != "image_size"}
    view = {"name": "front", "view": "front", "image": "handle.png", "sheet": frame}
    (root / "closed.json").write_text(json.dumps([view]), encoding="utf-8")
    (root / "opened.json").write_text(json.dumps([{**view, "gaps": [[135, 175]]}]), encoding="utf-8")
    clear = painted(figure())
    clear[~figure(), 3] = 0
    save(root, "clear", clear)
    (root / "outline.json").write_text(json.dumps(SHEET), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(root / "outline.blend"))


if __name__ == "__main__":
    main()
