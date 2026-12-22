import argparse
import json
import os
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from drawn_curves import draw_over, read_rough
from inventory import read_inventory
from line_art import even, length
from measure_sheet import grid_lines, hexadecimal
from sheet_view import open_study, reach_of, save_picture, tree_of
from study_sheet import paint

ON_LINE = 0.7
APART, REACH, BESIDE, SHORT = 0.22, 3.0, 2.5, 6.0
OPEN_SHARE = 0.15


def close_up(text):
    name, *numbers = text.split(",")
    if len(numbers) != 5:
        raise argparse.ArgumentTypeError("Expected VIEW,ACROSS0,ACROSS1,Z0,Z1,STEP")
    a0, a1, z0, z1, step = map(float, numbers)
    if not (a0 < a1 and z0 < z1 and step > 0):
        raise argparse.ArgumentTypeError("Give the smaller edge first and a positive step")
    return name, a0, a1, z0, z1, step


def parse_args():
    p = argparse.ArgumentParser(description="Outline every item of the inventory on the drawn lines, group by group.")
    p.add_argument("--study", type=Path, required=True, help="Directory written by study_sheet.py")
    p.add_argument("--inventory", type=Path, required=True, help="JSON of every item, by group")
    p.add_argument("--curves", type=Path, required=True, help="JSON of named curves, by view, as [across, z] points in Blender units")
    p.add_argument("--out", type=Path, required=True, help="New directory")
    p.add_argument("--close", type=close_up, action="append", default=[], metavar="VIEW,A0,A1,Z0,Z1,STEP", help="Enlarge one area under a grid")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    if not bpy.app.background:
        p.error("Run in a background Blender process")
    if args.out.exists() or args.out.is_symlink():
        p.error("--out must be a new directory")
    return args


def tints(view, spots):
    height, width = view.picture.shape[:2]
    x, y = np.floor(spots).astype(int).T
    return view.picture[y.clip(0, height - 1), x.clip(0, width - 1), :3]


def within(points, ring):
    x, y = points.T
    a, b = ring, np.roll(ring, -1, axis=0)
    inside = np.zeros(len(points), dtype=bool)
    for (x0, y0), (x1, y1) in zip(a.tolist(), b.tolist()):
        cross = (y0 > y) != (y1 > y)
        if cross.any():
            inside ^= cross & (x < x0 + (y - y0) * (x1 - x0) / ((y1 - y0) or 1))
    return inside


def open_borders(view, curves, painted):
    corner = np.array(view.box[:2])
    flat = {name: np.array([view.to_pixel(*p) for p in curve["points"]]) - corner for name, curve in curves.items()}
    known = [even(p, 1.0) for p in flat.values()] + [even(p, 1.0) for kind, p in view.drawing() if kind == "outline"]
    tree = tree_of(np.concatenate(known))
    areas = [flat[name] for name in painted if name in flat and curves[name]["closed"]]
    total, loose, rows = 0.0, 0.0, []
    for kind, line in view.drawing():
        size = length(line)
        if kind == "outline" or size < SHORT:
            continue
        spots = even(line, 1.0)
        way = np.gradient(spots, axis=0)
        normal = np.stack([-way[:, 1], way[:, 0]], axis=1) / np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)
        a, b = (tints(view, spots + side * BESIDE * normal) for side in (1, -1))
        if min(np.median(np.linalg.norm(a - b, axis=1)), np.linalg.norm(np.median(a, axis=0) - np.median(b, axis=0))) < APART:
            continue
        far = reach_of(spots, tree)[0] > REACH
        for area in areas:
            far &= ~within(spots, area)
        total += size
        loose += size * far.mean()
        if far.mean() > 0.5:
            middle = spots[len(spots) // 2] + corner
            colors = [hexadecimal(np.median(side, axis=0)) for side in (a, b)]
            rows.append({"length_px": round(size, 1), **view.to_world(*middle), "between": colors})
    rows.sort(key=lambda row: -row["length_px"])
    return total, loose, rows


def color_of(view, across, up):
    spot = np.array(view.to_pixel(across, up)) - view.box[:2]
    near, wide = (tints(view, np.stack(np.meshgrid(*[np.arange(-n, n + 1)] * 2), axis=-1).reshape(-1, 2) + spot) for n in (1, 4))
    around = np.median(wide, axis=0)
    apart = np.linalg.norm(near - around, axis=1)
    thin = apart.max() > 0.12 and (np.linalg.norm(wide - around, axis=1) < 0.06).mean() > 0.5
    return hexadecimal(near[np.argmax(apart)] if thin else np.median(near, axis=0))


def enlarge(view, curves, box, step, path):
    a0, a1, z0, z1 = box
    corners = [np.array(view.to_pixel(a, z)) - view.box[:2] for a in (a0, a1) for z in (z0, z1)]
    low = np.maximum(np.floor(np.min(corners, axis=0)).astype(int), 0)
    high = np.minimum(np.ceil(np.max(corners, axis=0)).astype(int), view.mask.shape[::-1])
    if (high - low < 4).any():
        raise ValueError(f"--close {view.name}: the area lies outside the view")
    zoom = int(np.clip(round(1300 / (high - low).max()), 2, 24))
    picture = paint(view, curves, zoom, (*low, *high))
    grid_lines(picture, view, step, zoom, low + view.box[:2])
    save_picture(picture, path)


def main():
    args = parse_args()
    views, study = open_study(args.study)
    names = {view.name: view for view in views}
    inventory = read_inventory(args.inventory, {view.name: view.side for view in views})
    rough = read_rough(args.curves, names)
    drawn = [f"{view}/{name}" for view, curves in rough.items() for name in curves]
    rows = inventory.check_order(drawn)
    for name, *_ in args.close:
        if name not in names:
            raise ValueError(f"--close: no view is named {name!r}. Views: {sorted(names)}")
    result = {view.name: {"view": view.side, "unit": view.unit, "curves": draw_over(view, rough.get(view.name, {}))} for view in views}
    args.out.mkdir(parents=True)
    painted = [line for line, owners in inventory.owners.items() if all(inventory.items[o].get("painted") for o in owners)]
    loose, borders = [], {}
    for view in views:
        curves = result[view.name]["curves"]
        zoom = int(np.clip(round(1500 / max(view.mask.shape)), 1, 8))
        save_picture(paint(view, curves, zoom), args.out / f"{view.name}.png")
        for number, (name, curve) in enumerate(curves.items(), 1):
            if curve["on_a_line"] < ON_LINE and curve["snap"] != "none":
                loose.append(f"{view.name}/{name}")
                print(f'{view.name} {number} {name} leaves the drawing: on a line {curve["on_a_line"]:.0%}, moved up to {curve["moved_px"][1]} px. Move its points')
        total, missed, found = open_borders(view, curves, [line.partition("/")[2] for line in painted if line.startswith(view.name + "/")])
        borders[view.name] = {
            "border_px": round(total), "without_a_curve": round(missed / max(total, 1), 3),
            "check_only": bool(view.entry.get("check_only")), "longest": found[:20],
        }
    for count, (name, a0, a1, z0, z1, step) in enumerate(args.close, 1):
        enlarge(names[name], result[name]["curves"], (a0, a1, z0, z1), step, args.out / f"close-{count}-{name}.png")
    colors = {name: color_of(names[item["color_at"][0]], *item["color_at"][1:]) for name, item in inventory.items.items() if "color_at" in item}
    missing = [line for _, _, lines in rows for line in lines]
    open_views = [name for name, found in borders.items() if found["without_a_curve"] > OPEN_SHARE and not found["check_only"]]
    ready = not missing and not loose and not open_views
    with (args.out / "curves.json").open("x", encoding="utf-8") as fp:
        json.dump({
            "height": study["height"],
            "study": os.path.relpath(args.study.resolve(), args.out.resolve()),
            "ready": ready,
            "missing": missing,
            "loose": loose,
            "borders": borders,
            "colors": colors,
            "inventory": inventory.data,
            "views": result,
        }, fp, indent=1, ensure_ascii=False, allow_nan=False)
        fp.write("\n")
    for group, wanted, left in rows:
        print(f"{group}: {len(wanted) - len(left)} of {len(wanted)} outlines drawn" + (f". Missing: {', '.join(left)}" if left else ""))
    shares = ", ".join(f'{name} {found["without_a_curve"]:.0%}' + (" (check only)" if found["check_only"] else "") for name, found in borders.items())
    print(f"Lines between two colors that no curve follows: {shares}. At most {OPEN_SHARE:.0%} in each view")
    if ready:
        print("Colors on the picture: " + ", ".join(f"{name} {color}" for name, color in colors.items()))
        print(f"The drawing is complete. Look at every picture in {args.out}, then name {args.out / 'curves.json'} as the drawing of parts.json")
        return
    group = next((group for group, _, left in rows if left), None)
    if group is None and not loose:
        for name in open_views:
            for row in borders[name]["longest"][:10]:
                print(f"  {name}: {json.dumps(row)}")
    print("The drawing is not ready to build from. " + (
        f"Next: the {group}." if group else "Move the curves that leave it." if loose else "Outline the items these lines belong to, or list their area as painted."
    ))


if __name__ == "__main__":
    main()
