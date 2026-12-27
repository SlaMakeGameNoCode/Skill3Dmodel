import argparse
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_review import character_objects, mesh_coverage, suppress_modifiers
from marks import coded
from sheet_view import open_study, pixels, spread
from silhouette_check import compare
from steps import Steps, fingerprint, numbered, seal
from contract import files
from stage_check import validate_live
from workflow import reasons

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
    p.add_argument("--collection",help="Optional collection containing every renderable character mesh")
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
        "| View | Overlap | Median edge distance | 95th percentile | Maximum | Nonzero samples | Middle of the trunk | Middle of the legs |", "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name, (report, rows, (trunk, legs)) in found.items():
        lines.append(f"| {name} | {report['overlap']:.1%} | {report['edge_px']['median']:.2f} px | {report['edge_px']['p95']:.2f} px | {report['edge_px']['maximum']:.2f} px | {report['edge_px']['off_grid']}/{report['edge_px']['samples']} | {trunk:+.1f} px | {legs:+.1f} px |")
    for name, (_, rows, _) in found.items():
        lines += ["", f"## {name}", "", "| Height | Sheet | Model | Out left | Out right |", "| --- | --- | --- | --- | --- |"]
        lines += [f"| {z:.3f} | {a[0]:.3f} to {a[1]:.3f} | {b[0]:.3f} to {b[1]:.3f} | {left:+d} | {right:+d} |" for z, a, b, left, right in rows]
    return "\n".join(lines) + "\n"


def line(mask):
    return mask & ~spread(mask, np.logical_and)


def drawn(views, masks):
    above = max(round(view.sheet["ground_y"]) - view.box[1] for view in views)
    below = max(view.box[3] - round(view.sheet["ground_y"]) for view in views)
    zoom = int(np.clip(round(TALL / (above + below)), 1, 3))
    tiles = []
    for view, (reference, model) in zip(views, masks):
        # Draw only projected model coverage and both boundaries. A reference face
        # behind a blank model would give the illusion that the model has eyes.
        paint = np.full((*model.shape,3),.98,dtype=np.float32)
        paint[model]=(.76,.79,.84)
        paint=paint.repeat(zoom,0).repeat(zoom,1)
        ours, theirs = (line(np.pad(mask.repeat(zoom, 0).repeat(zoom, 1), 1))[1:-1, 1:-1] for mask in (reference, model))
        paint[ours], paint[theirs], paint[ours & theirs] = RED, BLUE, BOTH
        lift = (above - (round(view.sheet["ground_y"]) - view.box[1])) * zoom, (below - (view.box[3] - round(view.sheet["ground_y"]))) * zoom
        tiles.append(np.pad(paint, (lift, (0, 0), (0, 0)), constant_values=1.0))
    return np.concatenate(tiles, 1)


def main():
    args = parse_args()
    steps = Steps(args.study)
    if waiting:=reasons(steps,"10"):
        raise ValueError(waiting[0])
    views=open_study(args.study)[0]
    if args.exclude_modifier or args.include or args.exclude or args.frame is not None or args.scene:
        raise ValueError("Use the complete saved pose for the recorded outline. Use silhouette_check.py for filtered diagnostics")
    scene = bpy.data.scenes[args.scene] if args.scene else bpy.context.scene
    objects, _ = character_objects(scene, args)
    if not objects:
        raise ValueError("No visible mesh in the requested scope")
    stamp=validate_live(steps,objects,views,"outline")
    if args.exclude_modifier:
        suppress_modifiers(objects, args.exclude_modifier)
    args.out.mkdir(parents=True)
    found, masks = {}, []
    for view in views:
        report = compare(objects, view, args.out / view.name)
        reference = getattr(getattr(view,"correction",None),"expected",view.mask) & ~view.ignored
        alpha = pixels(args.out / view.name / "model.png")[..., 3]
        if view.entry.get("perspective"):
            x0,y0,x1,y1 = view.box
            alpha = alpha[y0:y1,x0:x1]
        model = (alpha >= 0.5) & ~view.ignored
        rows = measured(view, reference, model, args.rows)
        found[view.name] = report, rows, middles(rows, view.height)
        masks.append((reference, model))
    picture, table = (args.out / PICTURE).resolve(), (args.out / "outline.md").resolve()
    code = coded(drawn(views, masks), picture)
    table.write_text(written(found), encoding="utf-8")
    for name, (report, _, (trunk, legs)) in found.items():
        print(f"{name}: overlap {report['overlap']:.1%}, median edge distance {report['edge_px']['median']:.2f} px, 95% within {report['edge_px']['p95']:.2f} px, maximum {report['edge_px']['maximum']:.2f} px, {report['edge_px']['off_grid']}/{report['edge_px']['samples']} nonzero samples, middle of the trunk {trunk:+.1f} px, of the legs {legs:+.1f} px")
    print(f"Open {picture}: the outline of the sheet is red, that of the model blue. The numbers of every height are in {table}")
    errors=[f"{n}: only {r['overlap']:.1%} silhouette overlap" for n,(r,*_) in found.items() if r["overlap"]<.85]
    steps.note(coverage=mesh_coverage(objects,args.collection),
               outline={name: report["overlap"] for name, (report, *_) in found.items()}, picture=str(picture), seal=seal("outline", code), sha256=fingerprint(bpy.data.filepath),
               files=files([picture,table,bpy.data.filepath,*(args.out/n/"report.json" for n in found)]),errors=errors,**stamp)
    steps.open_outline(list(found))
    print(steps.closing())
    if errors:
        raise ValueError(" | ".join(errors))


if __name__ == "__main__":
    main()
