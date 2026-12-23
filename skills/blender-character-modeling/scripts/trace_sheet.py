import argparse
import json
import os
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from drawn_curves import draw_over, read_rough
from line_art import even, length
from measure_sheet import grid_lines, hexadecimal
from sheet_view import open_study, reach_of, save_picture, tree_of
from study_sheet import paint

ON_LINE = 0.7
APART, REACH, BESIDE, SHORT = 0.22, 3.0, 2.5, 6.0


def close_up(text):
    name, *numbers = text.split(",")
    if len(numbers) != 5:
        raise argparse.ArgumentTypeError("Expected VIEW,ACROSS0,ACROSS1,Z0,Z1,STEP")
    a0, a1, z0, z1, step = map(float, numbers)
    if not (a0 < a1 and z0 < z1 and step > 0):
        raise argparse.ArgumentTypeError("Give the smaller edge first and a positive step")
    return name, a0, a1, z0, z1, step


def parse_args():
    p = argparse.ArgumentParser(description="Lay hand-placed curves over the reference picture and pull them onto the drawn lines beside them.")
    p.add_argument("--study", type=Path, required=True, help="Directory written by study_sheet.py")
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


def left_over(view, curves):
    corner = np.array(view.box[:2])
    flat = [np.array([view.to_pixel(*p) for p in curve["points"]]) - corner for curve in curves.values()]
    known = [even(p, 1.0) for p in flat] + [even(p, 1.0) for kind, p in view.drawing() if kind == "outline"]
    tree = tree_of(np.concatenate(known))
    rows = []
    for kind, line in view.drawing():
        size = length(line)
        if kind == "outline" or size < SHORT:
            continue
        spots = even(line, 1.0)
        way = np.gradient(spots, axis=0)
        normal = np.stack([-way[:, 1], way[:, 0]], axis=1) / np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)
        a, b = (np.median(tints(view, spots + side * BESIDE * normal), axis=0) for side in (1, -1))
        far = reach_of(spots, tree)[0] > REACH
        if np.linalg.norm(a - b) < APART or far.mean() < 0.5:
            continue
        middle = view.to_world(*(spots[len(spots) // 2] + corner))
        rows.append({"length_px": round(size, 1), **middle, "between": [hexadecimal(a), hexadecimal(b)]})
    return sorted(rows, key=lambda row: -row["length_px"])


def enlarge(view, curves, box, step, path):
    a0, a1, z0, z1 = box
    corners = [np.array(view.to_pixel(a, z)) - view.box[:2] for a in (a0, a1) for z in (z0, z1)]
    low = np.maximum(np.floor(np.min(corners, axis=0)).astype(int), 0)
    high = np.minimum(np.ceil(np.max(corners, axis=0)).astype(int), view.mask.shape[::-1])
    if (high - low < 4).any():
        raise ValueError(f"--close {view.name}: the area lies outside the view")
    zoom = int(np.clip(round(1300 / (high - low).max()), 2, 24))
    picture = paint(view, curves, zoom, (*low, *high), detected=False)
    grid_lines(picture, view, step, zoom, low + view.box[:2])
    save_picture(picture, path)


def main():
    args = parse_args()
    views, study = open_study(args.study)
    names = {view.name: view for view in views}
    rough = read_rough(args.curves, names)
    for name, *_ in args.close:
        if name not in names:
            raise ValueError(f"--close: no view is named {name!r}. Views: {sorted(names)}")
    result = {view.name: {"view": view.side, "unit": view.unit, "curves": draw_over(view, rough.get(view.name, {}))} for view in views}
    args.out.mkdir(parents=True)
    for view in views:
        curves = result[view.name]["curves"]
        zoom = int(np.clip(round(1500 / max(view.mask.shape)), 1, 8))
        save_picture(paint(view, curves, zoom, detected=False), args.out / f"{view.name}.png")
        print(f"{view.name}: " + (", ".join(f"{number} {name}" for number, name in enumerate(curves, 1)) or "no curves"))
        for name, curve in curves.items():
            if curve["on_a_line"] < ON_LINE and curve["snap"] != "none":
                print(f'  look at {name}: {curve["on_a_line"]:.0%} of it lies on a drawn line')
        found = [] if view.entry.get("check_only") or not curves else left_over(view, curves)
        result[view.name]["without_a_curve"] = found
        for row in found[:10]:
            print(f"  no curve near {json.dumps(row)}")
    for count, (name, a0, a1, z0, z1, step) in enumerate(args.close, 1):
        enlarge(names[name], result[name]["curves"], (a0, a1, z0, z1), step, args.out / f"close-{count}-{name}.png")
    with (args.out / "curves.json").open("x", encoding="utf-8") as fp:
        json.dump({
            "height": study["height"],
            "study": os.path.relpath(args.study.resolve(), args.out.resolve()),
            "views": result,
        }, fp, indent=1, ensure_ascii=False, allow_nan=False)
        fp.write("\n")
    print(f"Open every picture in {args.out} and compare each curve with the line under it")


if __name__ == "__main__":
    main()
