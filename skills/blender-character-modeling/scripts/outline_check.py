import argparse
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_review import select_objects, suppress_modifiers
from sheet_view import open_study, pixels, spread
from silhouette_check import compare
from steps import Steps, fingerprint, numbered, printed_number
from study_sheet import with_number

PICTURE = "lines.png"
TALL = 1400
LEGS = 0.4
RED, BLUE, BOTH = (0.86, 0.1, 0.2), (0.0, 0.42, 0.88), (0.35, 0.1, 0.45)


def parse_args():
    p = argparse.ArgumentParser(description="Measure the outline of the whole figure against every view of the sheet, as numbers and as one picture.")
    p.add_argument("--study", type=Path, required=True, help="Directory written by study_sheet.py")
    p.add_argument("--out", type=Path, required=True, help="New directory")
    p.add_argument("--rows", type=int, default=90, help="Heights measured between the top and the ground")
    p.add_argument("--scene")
    p.add_argument("--collection")
    p.add_argument("--frame", type=int)
    p.add_argument("--include")
    p.add_argument("--exclude")
    p.add_argument("--exclude-modifier")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:
        p.error("Open a .blend in a separate background Blender process")
    if args.out.exists() or args.out.is_symlink():
        p.error("--out must be a new directory")
    if args.rows < 10:
        p.error("--rows must be 10 or more")
    return args


def edges(mask, row):
    found = np.flatnonzero(mask[row])
    return (int(found[0]), int(found[-1]) + 1) if len(found) else None


def measured(view, reference, model, count):
    x0, y0 = view.box[:2]
    top, ground = view.sheet["top_y"], view.sheet["ground_y"]
    rows = []
    for v in np.unique(np.linspace(top, ground - 1, count).round().astype(int)):
        if not 0 <= v - y0 < len(reference):
            continue
        ours, theirs = edges(reference, v - y0), edges(model, v - y0)
        if ours and theirs:
            z = view.place(0, v + 0.5)[1]
            rows.append((z, [view.exact(u + x0, v)[0] for u in ours], [view.exact(u + x0, v)[0] for u in theirs], ours[0] - theirs[0], theirs[1] - ours[1]))
    return rows


def middles(rows, height):
    parts = []
    for legs in (False, True):
        off = [(right - left) / 2 for z, _, _, left, right in rows if (z < LEGS * height) == legs]
        parts.append(float(np.median(off)) if off else 0.0)
    return parts


def written(found):
    lines = [
        "# Outline of the figure, sheet and model", "",
        "Edges in Blender units, from screen left to screen right, X in a front or back view and Y in a side view. "
        "`Out` is how far the model stands out past the sheet at that edge in pixels of the sheet, negative where it falls short. "
        "`Middle` is how far the middle of the model sits to the right of the middle of the sheet.", "",
        "| View | Overlap | Edge off, half of it | 95% of it | Middle of the trunk | Middle of the legs |", "| --- | --- | --- | --- | --- | --- |",
    ]
    for name, (report, rows, (trunk, legs)) in found.items():
        lines.append(f"| {name} | {report['overlap']:.1%} | {report['edge_px']['median']:.1f} px | {report['edge_px']['p95']:.1f} px | {trunk:+.1f} px | {legs:+.1f} px |")
    for name, (_, rows, _) in found.items():
        lines += ["", f"## {name}", "", "| Height | Sheet | Model | Out left | Out right |", "| --- | --- | --- | --- | --- |"]
        lines += [f"| {z:.3f} | {a[0]:.3f} to {a[1]:.3f} | {b[0]:.3f} to {b[1]:.3f} | {left:+d} | {right:+d} |" for z, a, b, left, right in rows]
    return "\n".join(lines) + "\n"


def line(mask):
    return mask & ~spread(mask, np.logical_and)


def drawn(views, masks):
    above = max(view.sheet["ground_y"] - view.box[1] for view in views)
    below = max(view.box[3] - view.sheet["ground_y"] for view in views)
    zoom = int(np.clip(round(TALL / (above + below)), 1, 3))
    tiles = []
    for view, (reference, model) in zip(views, masks):
        paint = (0.55 + 0.45 * view.picture[..., :3]).repeat(zoom, 0).repeat(zoom, 1)
        ours, theirs = (line(np.pad(mask.repeat(zoom, 0).repeat(zoom, 1), 1))[1:-1, 1:-1] for mask in (reference, model))
        paint[ours], paint[theirs], paint[ours & theirs] = RED, BLUE, BOTH
        lift = (above - (view.sheet["ground_y"] - view.box[1])) * zoom, (below - (view.box[3] - view.sheet["ground_y"])) * zoom
        tiles.append(np.pad(paint, (lift, (0, 0), (0, 0)), constant_values=1.0))
    return np.concatenate(tiles, 1)


def main():
    args = parse_args()
    steps = Steps(args.study)
    views = [view for view in open_study(args.study)[0] if not view.entry.get("perspective")]
    if not views:
        raise ValueError("Every view of this study is drawn in perspective. Compare a render from the source camera instead")
    scene = bpy.data.scenes[args.scene] if args.scene else bpy.context.scene
    objects, _ = select_objects(scene, args)
    if not objects:
        raise ValueError("No visible mesh in the requested scope")
    waiting = steps.before_build() + steps.parts_open([obj.name for obj in objects]) + steps.unlaid()
    if args.exclude_modifier:
        suppress_modifiers(objects, args.exclude_modifier)
    args.out.mkdir(parents=True)
    found, masks = {}, []
    for view in views:
        report = compare(objects, view, args.out / view.name)
        reference = view.mask & ~view.ignored
        model = (pixels(args.out / view.name / "model.png")[..., 3] >= 0.5) & ~view.ignored
        rows = measured(view, reference, model, args.rows)
        found[view.name] = report, rows, middles(rows, view.height)
        masks.append((reference, model))
    number = printed_number(PICTURE, [fingerprint(bpy.data.filepath)])
    picture, table = (args.out / PICTURE).resolve(), (args.out / "outline.md").resolve()
    with_number(drawn(views, masks), number, picture)
    table.write_text(written(found), encoding="utf-8")
    for name, (report, _, (trunk, legs)) in found.items():
        print(f"{name}: overlap {report['overlap']:.1%}, edge {report['edge_px']['median']:.1f} px, 95% within {report['edge_px']['p95']:.1f} px, middle of the trunk {trunk:+.1f} px, of the legs {legs:+.1f} px")
    print(f"Open {picture}: the outline of the sheet is red, that of the model blue. The numbers of every height are in {table}")
    if waiting:
        print(f"This run does not count as step 11 yet, which needs the whole figure:\n{numbered(waiting)}")
        return
    steps.note(outline={name: report["overlap"] for name, (report, *_) in found.items()}, picture=str(picture), number=number)
    steps.open_outline(list(found))
    print(steps.next_step())


if __name__ == "__main__":
    main()
