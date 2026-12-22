import json
import re
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blender_doll as doll


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


FOLLOW = {
    "face": "4 rings round each eye and 5 round the lips, 9 rings from the ear root over its rim, one row along the jaw, poles on temple, cheek and chin, a square grid on the crown",
    "hair": "columns from a square grid on the crown down to the hairline, the last row of the cap on the hairline itself, long edges from root to tip of each lock, tips narrowed to a few quads",
    "body": "rows square to each limb, 4 of them close together at the elbow, a square grid on shoulder and fingertip",
    "clothes": "level rows from neckline to hem with the last one on the hem, belt columns in line with the dress, a cube grid on each shoe",
    "accessories": "a square grid inside the rim of the button, a cube grid on each earring",
}
FOLLOW_LOW = {
    **FOLLOW,
    "face": "3 rings round each eye and 4 round the lips, 3 from the ear root over its rim, one row along the jaw, poles on temple, cheek and chin, a square grid on the crown",
    "accessories": "one straight grid of 6 quads across the button, a cube grid on each earring",
}


def refused(words, act):
    try:
        act()
    except ValueError as error:
        assert words in str(error), (words, str(error))
    else:
        raise AssertionError(f"Accepted what should fail with: {words}")


def spoiled(root, name, change):
    data = load(root / f"{name}.json")
    change(data)
    path = root / f"spoiled-{name}.json"
    doll.write(path, data)
    return path


def views(root):
    from sheet_view import read_views
    from study_sheet import hold_together

    def lower(entry, pixels):
        entry["sheet"]["top_y"] += pixels
        entry["sheet"]["ground_y"] += pixels

    for words, change in (
        ("The views do not share one scale", lambda v: v[1]["sheet"]["landmarks"].update(Belt=[doll.AXIS, 330])),
        ("Name at least three landmarks", lambda v: v[0]["sheet"]["landmarks"].pop("Hem")),
        ("Set axis_x of back", lambda v: v[2]["sheet"].update(axis_x=doll.AXIS + 9)),
        ("The top of the figure sits at", lambda v: lower(v[2], 9)),
        ("check_only suits a view that repeats another one", lambda v: v[1].update(check_only=True)),
        ("Check this view", lambda v: v[0].update(crops=[0, 0, 9, 9])),
    ):
        path = spoiled(root, "views", change)
        refused(words, lambda: hold_together(read_views(path, 1.0)))


def drawing(root):
    from inventory import read_inventory
    from sheet_view import open_study

    sides = {view["name"]: view["view"] for view in doll.views()}
    drawn = [f"{view}/{name}" for view, curves in load(root / "rough.json").items() for name in curves]

    def item(data, name):
        return next(row for group in data.values() for row in group if row["name"] == name)

    for words, change in (
        ("no item is named after the ear", lambda d: d["face"].remove(item(d, "Ear"))),
        ("one direction cannot place it", lambda d: (item(d, "Iris").pop("on"), item(d, "Pupil").pop("on"))),
        ("color_at gives a view", lambda d: item(d, "Dress").pop("color_at")),
        ("name its outlines, or say in \"assumed\"", lambda d: item(d, "Belt").pop("outlines")),
        ("accessories: list its items", lambda d: d.pop("accessories")),
    ):
        path = spoiled(root, "inventory", change)
        refused(words, lambda: read_inventory(path, sides))
    known = lambda: read_inventory(root / "inventory.json", sides)
    refused("Finish the outlines of the face first", lambda: known().check_order([line for line in drawn if line != "front/Lash"]))
    refused("No item of the inventory owns these curves", lambda: known().check_order([*drawn, "front/Stray"]))
    assert not any(missing for _, _, missing in known().check_order(drawn))
    path = root / "views.json"
    kept = path.read_bytes()
    try:
        path.write_bytes(kept + b"\n")
        refused("changed after the study", lambda: open_study(root / "study"))
    finally:
        path.write_bytes(kept)


def parts(root):
    from build_parts import Builder, build, read_parts
    from inventory import GROUPS
    from mesh_check import topology

    def part(data, name):
        return next(row for row in data["parts"] if row["name"] == name)

    def start(path):
        return Builder(read_parts(path), root)

    for words, change in (
        ("unknown keys ['widht']", lambda d: part(d, "Dress").update(widht=1)),
        ("mirror takes true", lambda d: part(d, "Shoe").update(mirror="both")),
        ("Two parts are named 'Head'", lambda d: part(d, "Brow").update(name="Head", mirror=False)),
        ("name the drawn lines this part follows", lambda d: part(d, "Shoe").pop("follows")),
        ("No drawn curve is named 'front/Skirt'", lambda d: part(d, "Dress").update(follows=["front/Skirt"])),
        ("accept takes one of", lambda d: part(d, "Dress").update(accept={"ugly": "late"})),
        ("accept gives a reason", lambda d: part(d, "Dress").update(accept={"high_poles": ""})),
        ("accept of the whole figure", lambda d: d.update(accept={"areas in top": "late"})),
        ("the inventory has no item", lambda d: part(d, "Hair roots").update(item="Wig")),
        ("Trace the sheet with trace_sheet.py first", lambda d: d.pop("drawing")),
    ):
        path = spoiled(root, "parts", change)
        refused(words, lambda: start(path))

    spec = read_parts(root / "parts.json")
    builder, layouts, noted = Builder(spec, root), {}, load(root / "parts.json")
    for level, key, follow in (("high", "loops", FOLLOW), ("low", "low_loops", FOLLOW_LOW)):
        made = {}
        for name, obj in build(spec, level, layouts, builder)[1]:
            made.setdefault(name, []).append(obj)
        rows = {GROUPS[k]: [obj for row in builder.stages.get(k, []) for obj in made.get(row["name"], [])] for k in range(len(GROUPS))}
        noted[key] = {group: {"mesh": topology(found), "follow": follow[group]} for group, found in rows.items() if found}
    doll.write(root / "noted.json", noted)

    part(noted, "Lash")["offset"] = 0.02
    noted["parts"].remove(part(noted, "Brow"))
    noted["parts"].append({"name": "Splinter", "material": "Skin", "mesh": "splinter.blend", "object": "Splinter", "item": "Nose", "assumed": "a part that has to fail"})
    doll.write(root / "flawed.json", noted)


def plain(value, room=150, depth=0):
    line = json.dumps(value, ensure_ascii=False)
    if len(line) + depth <= room or not isinstance(value, (dict, list)) or not value:
        return line
    pad = " " * (depth + 1)
    rows = [f"{json.dumps(k, ensure_ascii=False)}: {plain(v, room, depth + 1)}" for k, v in value.items()] if isinstance(value, dict) else [plain(v, room, depth + 1) for v in value]
    first, last = "{}" if isinstance(value, dict) else "[]"
    return f"{first}\n{pad}" + f",\n{pad}".join(rows) + f"\n{' ' * depth}{last}"


def shipped(root):
    return {
        "views.json": load(root / "views.json"),
        "inventory.json": load(root / "inventory.json"),
        "curves.json": load(root / "rough.json"),
        "parts.json": {**load(root / "noted.json"), "drawing": "drawing/curves.json"},
    }


def ship(root):
    folder = Path(sys.argv[-1])
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in shipped(root).items():
        (folder / name).write_text(plain(data) + "\n", encoding="utf-8")
    for name in ("front.png", "side.png", "back.png", "hand.blend"):
        (folder / name).write_bytes((root / name).read_bytes())


def same(root):
    folder = Path(sys.argv[-1])
    old = [name for name, data in shipped(root).items() if load(folder / name) != data]
    assert not old, f"{old} in {folder} no longer match the doll of the tests. Write them again with the mode ship"
    assert all((folder / name).is_file() for name in ("front.png", "side.png", "back.png", "hand.blend"))


def judge(root):
    from build_parts import Builder, check_colors, read_parts, sides
    from outline_match import compare

    spec = read_parts(root / "noted.json")
    builder = Builder(spec, root)
    front = builder.drawing.sheets()[:1]
    owner = {name: part["name"] for part in spec["parts"] for name in (sides(part["name"]) if part.get("mirror") else [part["name"]])}
    high = bpy.data.collections["HIGH"]
    for name in ("Shoe.L", "Leg.L"):
        bpy.data.objects.remove(bpy.data.objects[name])
    bpy.data.objects["Button"].location.x += 0.02
    bpy.data.objects["Belt"].scale = 0.9, 0.9, 1
    bpy.context.view_layer.update()
    made = [(owner[obj.name], obj) for obj in high.objects]
    claims = {part["name"]: builder.claims(part) for part in spec["parts"]}
    signed, whole = {}, {}
    for number in range(2):
        folder = root / f"judged-{number}"
        folder.mkdir()
        wrong, allowed = compare(made, front, folder, 1.5, signed, whole, claims)
        found = "\n".join(allowed if number else wrong)
        assert not (wrong if number else allowed), (wrong, allowed)
        for words in (
            "Button shows an edge the front view does not have",
            "Belt is covered where the front view shows it",
            "leaves the outline of the front view",
            "cover different areas",
        ):
            assert words in found, (words, found)
        assert "Dress is covered" not in found and "Arm is covered" not in found, found
        for text in wrong:
            key = json.loads(text[text.rindex("[") :])[0]
            name = re.split(" shows an edge | is covered ", text)[0]
            (whole if key.startswith(("outline", "areas")) else signed.setdefault(owner.get(name, name), {}))[key] = "broken for the test"
    assert not check_colors(spec, builder)
    spec["materials"]["Belt"]["color"] = "#2040c0"
    del spec["materials"]["Shoe"]
    found = "\n".join(check_colors(spec, builder))
    assert "Belt: the picture shows" in found and "Shoe: the picture shows" in found and found.count("\n") == 1, found


def tools(root):
    rows = np.array(load(root / "measured/lines.json")["traces"]["Dress"]["table"])
    half = np.interp(rows[:, 0], doll.DRESS[:, 0], doll.DRESS[:, 1])
    assert len(rows) > 10 and np.abs(rows[:, 1:] - np.stack([-half, half], axis=1)).max() < 1.6 * doll.UNIT, rows
    report = load(root / "painted/report.json")
    assert set(report["textures"]) == {"Dress"}
    surface = bpy.data.materials["Dress"]
    picture = next(node.image for node in surface.node_tree.nodes if node.type == "TEX_IMAGE")
    assert picture.packed_file
    width, height = picture.size
    data = np.empty(width * height * 4, dtype=np.float32)
    picture.pixels.foreach_get(data)
    data = data.reshape(height, width, 4)[..., :3]
    mesh = bpy.data.objects["Dress"].data
    for level, look in ((0.45, "Dress"), (sum(doll.STRIPE) / 2, "Stripe")):
        front = [p for p in mesh.polygons if p.normal.y < -0.8 and p.center.y < 0 and abs(p.center.x) < 0.03]
        face = min(front, key=lambda p: abs(p.center.z - level))
        spots = np.array([mesh.uv_layers.active.uv[i].vector for i in face.loop_indices])
        tall = np.array([mesh.vertices[v].co.z for v in face.vertices])
        t = (level - tall.min()) / np.ptp(tall)
        low, top = spots[tall < tall.mean()].mean(axis=0), spots[tall > tall.mean()].mean(axis=0)
        u, v = low + (top - low) * t
        assert np.abs(data[int(v * height), int(u * width)] - doll.rgb(doll.LOOKS[look])).max() < 0.06, (look, data[int(v * height), int(u * width)])


def main():
    mode, root, scripts = sys.argv[sys.argv.index("--") + 1 :][:3]
    sys.path.insert(0, scripts)
    if not bpy.data.filepath:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    {"views": views, "drawing": drawing, "parts": parts, "judge": judge, "tools": tools, "ship": ship, "same": same}[mode](Path(root))


if __name__ == "__main__":
    main()
