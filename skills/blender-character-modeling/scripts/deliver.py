import argparse
import json
import re
import shutil
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import edge_flow
import soundness
from blender_review import array, audit, clay_views, framing, poor_quads, select_objects, suppress_modifiers, verdict
from head_check import MOVED, base_mesh, moved
from overlay import show
from part_check import hanging, painted, told
from sheet_view import open_study
from silhouette_check import compare
from steps import Steps, fingerprint, numbered

GOOD, POOR, DRIFT = 0.94, 0.85, 0.01
AROUND = {"front": (0, -1, 0), "three_quarter": (1, -1, 0), "back_three_quarter": (-1, 1, 0)}


def explained(text):
    key, _, why = text.partition("=")
    if len(why.split()) < 4:
        raise argparse.ArgumentTypeError('Expected VIEW="what differs from the sheet and why it stays", PART="why it hangs free", or colors="why no color is projected"')
    return key.strip(), why.strip()


def parse_args():
    p = argparse.ArgumentParser(description="Check the finished model against its study and save the file to hand over. Without a pass nothing is saved.")
    p.add_argument("--study", type=Path, required=True, help="Directory written by study_sheet.py")
    p.add_argument("--out", type=Path, required=True, help="New directory for the report and the pictures to show")
    p.add_argument("--save", type=Path, required=True, help="New .blend, written only when every check passes")
    p.add_argument("--explain", type=explained, action="append", default=[], metavar="NAME=WHY", help=f"Accept an outline between {POOR:.0%} and {GOOD:.0%}, a part that hangs free, or flat colors, with the reason the user will read")
    p.add_argument("--collection", help="Exact collection name, includes descendants")
    p.add_argument("--exclude-modifier", default="^(Outline|Subdivision)$", help="Modifiers muted while the mesh is audited (regex)")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    args.frame = args.include = args.exclude = None
    if not bpy.app.background or not bpy.data.filepath:
        p.error("Open the finished .blend in a separate background Blender process")
    if args.out.exists() or args.out.is_symlink():
        p.error("--out must be a new directory")
    if args.save.suffix != ".blend" or args.save.exists():
        p.error("--save must be a new .blend path")
    return args


def largest_misses(cells, most=4, apart=0.06):
    chosen = []
    for cell in cells:
        spot = np.array(list(cell["model"].values()))
        if len(chosen) < most and all(np.linalg.norm(spot - other) > apart for _, other in chosen):
            chosen.append((cell, spot))
    return "; ".join(f"{cell['kind']} at " + " ".join(f"{axis} {value:.3f}" for axis, value in cell["model"].items()) for cell, _ in chosen)


def outlines(objects, views, folder, reasons):
    rows, problems = {}, []
    for view in views:
        if view.entry.get("perspective"):
            rows[view.name] = {"overlap": None, "accepted": "drawn in perspective, so compare it in the matched source camera"}
            continue
        place = folder / f"outline-{view.name}"
        found = compare(objects, view, place)
        rows[view.name] = row = {k: found[k] for k in ("overlap", "edge_px", "best_fit", "worst")}
        if found["overlap"] >= GOOD:
            continue
        row["accepted"] = reasons.get(view.name) if found["overlap"] >= POOR else None
        if row["accepted"]:
            continue
        fit = found["best_fit"]
        moved = f" The whole model sits {fit['shift_px']} px off at scale {fit['scale']}: move it first." if fit["overlap"] > found["overlap"] + DRIFT else ""
        way = f"Or tell the user why it stays with --explain {view.name}=\"...\"" if found["overlap"] >= POOR else f"Under {POOR:.0%} no reason is accepted"
        problems.append(
            f"Step 13, outline: {view.name} overlaps the sheet by {found['overlap']:.1%}, {GOOD:.0%} is needed.{moved} "
            f"Look at {place / 'overlay.png'} and correct the model: {largest_misses(found['worst'], apart=0.04 * view.height)}. {way}"
        )
    return rows, problems


def bald_head(steps, objects, reasons):
    if "head" in reasons:
        return []
    missing = steps.before_hair()
    if missing:
        return [f'{missing[0]}. For a character without a human face say so with --explain head="..."']
    heads = [obj for obj in objects if "head" in obj]
    far = moved(base_mesh(heads[0])[0], steps.notes("head")[-1]["head"]) if heads else 0
    return [f"Step 7, bald head: it changed by {far:.1%} of the way from chin to eye after it was checked. Run head_check.py on this file again"] if far > MOVED else []


def mesh_rows(objects, folder, muted):
    if any(re.search(muted, m.name) for obj in objects for m in obj.modifiers):
        suppress_modifiers(objects, muted)
    deps = bpy.context.evaluated_depsgraph_get()
    rows, shapes, snapshots, marks = [], [], [], []
    for obj in objects:
        ev = obj.evaluated_get(deps)
        rows.append({"name": obj.name, "edge_flow": edge_flow.inspect(obj.data, np.array(obj.matrix_world, dtype=np.float64), array)})
        shapes.append(soundness.geometry(ev, array))
        snapshots.append((bpy.data.meshes.new_from_object(ev, depsgraph=deps), ev.matrix_world.copy()))
        marks.append(poor_quads(obj, ev, edge_flow))
    for row, found in zip(rows, soundness.inspect(shapes)):
        row["soundness"] = found
    corners = np.concatenate([points for points, *_ in shapes])
    folder.mkdir()
    options = argparse.Namespace(out=folder, size=1024, wire=True)
    clay_views(snapshots, options, framing(np.stack([corners.min(axis=0), corners.max(axis=0)]), None), AROUND, marks=marks)
    return rows


def main():
    args = parse_args()
    steps, views = Steps(args.study), open_study(args.study)[0]
    reasons = dict(args.explain)
    objects, _ = select_objects(bpy.context.scene, args)
    deps = bpy.context.evaluated_depsgraph_get()
    counts = {obj.name: audit(obj, obj.evaluated_get(deps)) for obj in objects}
    objects = [obj for obj in objects if counts[obj.name]]
    if not objects:
        raise ValueError("No visible mesh in the requested scope")
    model, free = fingerprint(bpy.data.filepath), hanging(objects)
    unknown = set(reasons) - {view.name for view in views} - {"colors", "head", *free}
    if unknown:
        raise ValueError(f"--explain knows the views of the study, head, colors and the parts that hang free: {', '.join(free) or 'none here'}. Not {sorted(unknown)}")
    problems = steps.before_look([obj.name for obj in objects]) + bald_head(steps, objects, reasons)
    args.out.mkdir(parents=True)
    pictures = [str(args.out / name) for name in show(objects, views, args.out)]
    rows, missed = outlines(objects, views, args.out, reasons)
    problems += missed
    surfaces = painted(objects)
    if not surfaces and "colors" not in reasons:
        problems.append('Step 12, colors: no material carries a picture. Project the sheet with project_colors.py, or say why flat colors are right with --explain colors="..."')
    unpacked = sorted(image.name for image in bpy.data.images if image.source in {"FILE", "TILED"} and image.users and not image.packed_files)
    if unpacked:
        problems.append(f"Pack these pictures into the file, or the copy loses them: {', '.join(unpacked)}")
    problems += [
        f'Step 13, loose parts: {told(name, row)}, and nothing surrounds it. Seat it on the part that carries it, or say why it hangs free with --explain "{name}=..."'
        for name, row in free.items() if name not in reasons
    ]
    problems += steps.before_handover(model)
    audited = mesh_rows(objects, args.out / "wireframe", args.exclude_modifier)
    passed, lines = verdict(audited)
    if not passed:
        problems.append(f"Step 13, mesh: {lines[0]}. Bad quads are red in {args.out / 'wireframe'}")
    heavy = sorted(objects, key=lambda obj: -counts[obj.name]["evaluated_triangles"])[:5]
    report = {
        "ready": not problems,
        "model": bpy.data.filepath,
        "sha256": model,
        "problems": problems,
        "outlines": rows,
        "mesh": lines,
        "triangles": {
            "cage": sum(counts[obj.name]["base_triangles"] for obj in objects),
            "with_modifiers": sum(counts[obj.name]["evaluated_triangles"] for obj in objects),
            "heaviest": {obj.name: counts[obj.name]["evaluated_triangles"] for obj in heavy},
        },
        "painted_materials": surfaces,
        "flat_colors_because": reasons.get("colors"),
        "head_unchecked_because": reasons.get("head"),
        "head": steps.notes("head")[-1:],
        "left_out": steps.set_aside(),
        "loose_parts": {name: {**row, "accepted": reasons.get(name)} for name, row in free.items()},
        "parts_that_differ": steps.looked()[3],
        "steps": steps.summary()[:-1],
    }
    with (args.out / "report.json").open("x", encoding="utf-8") as fp:
        json.dump(report, fp, indent=1, ensure_ascii=False, allow_nan=False)
        fp.write("\n")
    if problems:
        print(f"NOT READY. {args.save} was not written. Settle these, then run deliver.py on the new build:\n{numbered(problems)}", flush=True)
        sys.exit(1)
    args.save.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(bpy.data.filepath, args.save)
    steps.note(delivered=str(args.save.resolve()), sha256=report["sha256"])
    print(f"READY: {args.save.resolve()}")
    share = {name: f"{name} {row['overlap']:.1%}" if row["overlap"] else f"{name} not compared" for name, row in rows.items()}
    print("Outline " + ", ".join(share.values()))
    print(f"Triangles {report['triangles']['cage']} in the cage, {report['triangles']['with_modifiers']} with modifiers. Heaviest: " + ", ".join(f"{k} {v}" for k, v in report["triangles"]["heaviest"].items()))
    print("\n".join(lines))
    stays = [f"{share[name]}: {row['accepted']}" for name, row in rows.items() if row.get("accepted")]
    stays += report["parts_that_differ"]
    stays += [f"{name} hangs free: {reasons[name]}" for name in free]
    stays += [f"left out {name}: {why}" for name, why in report["left_out"].items()]
    if not surfaces:
        stays.append(f"flat colors: {reasons['colors']}")
    if "head" in reasons:
        stays.append(f"head not set beside a human one: {reasons['head']}")
    stays += [f"head: {note['explained']}" for note in steps.notes("head")[-1:] if note.get("explained")]
    if stays:
        print("Tell the user what stays different:\n" + "\n".join(f"- {line}" for line in stays))
    if steps.unanswered():
        print(f"The user has not answered yet about: {', '.join(steps.unanswered())}. Show those pictures again and ask")
    print("Show the user " + ", ".join([*pictures, *(str(args.out / "wireframe" / f"{name}.png") for name in AROUND)]))
    print(steps.next_step(), flush=True)


if __name__ == "__main__":
    main()
