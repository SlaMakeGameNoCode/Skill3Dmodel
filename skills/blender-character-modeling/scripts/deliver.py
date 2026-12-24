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
from head_check import bald_head
from overlay import show
from marks import write_code
from part_check import hanging, painted, told
from sheet_view import open_study, pixels, save_picture
from silhouette_check import compare
from steps import ASKED, TASK, Steps, fingerprint, listed, numbered, refused, seal

GOOD, POOR, DRIFT = 0.94, 0.85, 0.01
AROUND = {"front": (0, -1, 0), "three_quarter": (1, -1, 0), "back_three_quarter": (-1, 1, 0)}
MARGIN, TALL, ACROSS, MOST, CAPTION = 26, 230, 1800, 24, 34
IGNORED = 0.01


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
    p.add_argument("--explain", type=explained, action="append", default=[], metavar="NAME=WHY", help=f"Accept an outline between {POOR:.0%} and {GOOD:.0%} that was measured on two builds, a part that hangs free, or flat colors, with the reason the user will read")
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


def outlines(objects, views, folder, reasons, steps):
    rows, problems = {}, []
    for view in views:
        if view.entry.get("perspective"):
            rows[view.name] = {"overlap": None, "accepted": "drawn in perspective, so it was compared by eye and no tool measured it"}
            continue
        place = folder / f"outline-{view.name}"
        found = compare(objects, view, place)
        rows[view.name] = row = {k: found[k] for k in ("overlap", "edge_px", "best_fit", "worst")}
        if found["overlap"] >= GOOD:
            continue
        why = reasons.get(view.name)
        no = refused(why, steps.outline_tried(), steps.names()) if why else None
        row["accepted"] = why if found["overlap"] >= POOR and not no else None
        if row["accepted"]:
            continue
        fit = found["best_fit"]
        moved = f" The whole model sits {fit['shift_px']} px off at scale {fit['scale']}: move it first." if fit["overlap"] > found["overlap"] + DRIFT else ""
        way = f"Or tell the user why it stays with --explain {view.name}=\"...\"" if found["overlap"] >= POOR else f"Under {POOR:.0%} no reason is accepted"
        way += f". The reason given does not count: {no}" if no else ""
        problems.append(
            f"Step 13, outline: {view.name} overlaps the sheet by {found['overlap']:.1%}, {GOOD:.0%} is needed.{moved} "
            f"Look at {place / 'overlay.png'} and correct the model: {largest_misses(found['worst'], apart=0.04 * view.height)}. {way}"
        )
    return rows, problems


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


def cut(picture, box):
    height, width = picture.shape[:2]
    x0, y0, x1, y1 = max(box[0] - MARGIN, 0), max(box[1] - MARGIN, 0), min(box[2] + MARGIN, width), min(box[3] + MARGIN, height)
    wide = max(8, round((x1 - x0) * TALL / (y1 - y0)))
    rows, columns = np.linspace(y0, y1 - 1, TALL).round().astype(int), np.linspace(x0, x1 - 1, wide).round().astype(int)
    return picture[np.ix_(rows, columns)]


def differences(steps, stays, path):
    looks, tiles = steps.looks(), []
    for line in stays:
        area = looks[line["picture"]]
        frame = next((frame for frame in area["frames"] if line["code"] and seal(f"{line['picture']} {frame['number']}", line["code"]) == frame["seal"]), None)
        if frame:
            tiles.append((frame["worth"], area["picture"], frame["spots"], line["code"]))
    rows, wide = [[]], 0
    for _, picture, spots, code in sorted(tiles, key=lambda tile: -tile[0])[:MOST]:
        whole = pixels(Path(picture))[..., :3]
        sheet, model = (cut(whole, box) for box in spots)
        pair = np.concatenate([sheet, np.full((TALL, 4, 3), 0.1), model], axis=1)
        pair = np.pad(pair, ((0, CAPTION), (0, max(22, 120 - pair.shape[1])), (0, 0)), constant_values=1.0)
        write_code(pair, code, 0, TALL + 4, 3)
        if rows[-1] and wide + pair.shape[1] > ACROSS:
            rows.append([])
            wide = 0
        rows[-1].append(pair)
        wide += pair.shape[1]
    lines = [np.concatenate(row, axis=1) for row in rows if row]
    if not lines:
        return False
    wide = max(line.shape[1] for line in lines)
    save_picture(np.concatenate([np.pad(line, ((0, 22), (0, wide - line.shape[1]), (0, 0)), constant_values=1.0) for line in lines]), path)
    return True


def cell(text):
    return str(text).replace("|", "/").replace("\n", " ")


def handover(steps, path, saved, stays, others, framed):
    task = steps.said(TASK)
    lines = ["# Handover", "", f"File: `{saved}`", "", *(f"- {name}: {cell(task.get(name, ''))}" for name in ASKED), "", "## What still differs from the sheet", ""]
    if framed:
        lines += ["Each pair shows the sheet and then the model. The pink frames were set by measurement, not by the one who built the model.", "", "![What still differs](differences.png)", ""]
    if stays:
        lines += ["| Place | What differs | Why it stays |", "| --- | --- | --- |", *(f"| {cell(line['name'])} in {line['picture']} | {cell(line['said'])} | {cell(line['why'])} |" for line in stays)]
    lines += ["", "## Also tell the user", "", *(f"- {line}" for line in others or ["nothing else"])]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def reopened(path):
    bpy.ops.wm.open_mainfile(filepath=str(path.resolve()))
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH" and not obj.hide_render]
    pictures = [image for image in bpy.data.images if image.source in {"FILE", "TILED"} and image.users]
    return {
        "file": str(path.resolve()),
        "sha256": fingerprint(path),
        "meshes": len(meshes),
        "faces": sum(len(obj.data.polygons) for obj in meshes),
        "without_material": [obj.name for obj in meshes if not any(slot.material for slot in obj.material_slots)],
        "pictures": {image.name: {"size": list(image.size), "packed": bool(image.packed_files)} for image in pictures},
        "armatures": len(bpy.data.armatures),
        "linked_libraries": len(bpy.data.libraries),
    }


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
    unknown = set(reasons) - {view.name for view in views} - {"colors", *free}
    if unknown:
        raise ValueError(f"--explain knows the views of the study, colors and the parts that hang free: {', '.join(free) or 'none here'}. Not {sorted(unknown)}")
    for name in {"colors", *free} & set(reasons):
        if no := refused(reasons[name], True, ()):
            raise ValueError(f"--explain {name}: {no}")
    problems = steps.before_look([obj.name for obj in objects]) + bald_head(objects, steps)
    args.out.mkdir(parents=True)
    pictures = [str(args.out / name) for name in show(objects, views, args.out)]
    rows, missed = outlines(objects, views, args.out, reasons, steps)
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
    found = steps.looked()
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
        "no_human_head_because": steps.no_human_head(),
        "head": steps.notes("head")[-1:],
        "left_out": steps.ended("left out"),
        "only_painted": sorted(steps.ended("texture")),
        "loose_parts": {name: {**row, "accepted": reasons.get(name)} for name, row in free.items()},
        "framed_areas": sum(len(area["frames"]) for area in steps.looks().values()),
        "parts_that_differ": found["stays"],
        "steps": steps.summary()[:-1],
    }
    with (args.out / "report.json").open("x", encoding="utf-8") as fp:
        json.dump(report, fp, indent=1, ensure_ascii=False, allow_nan=False)
        fp.write("\n")
    if problems:
        print(f"NOT READY. {args.save} was not written. Settle these, then run deliver.py on the new build:\n{numbered(problems)}", flush=True)
        sys.exit(1)
    share = {name: f"{name} {row['overlap']:.1%}" if row["overlap"] else f"{name} not measured" for name, row in rows.items()}
    others = [f"{share[name]}: {row['accepted']}" for name, row in rows.items() if row.get("accepted")]
    others += [f"{name} hangs free: {reasons[name]}" for name in free]
    others += [f"left out {name}: {why}" for name, why in report["left_out"].items()]
    if report["only_painted"]:
        others.append(f"painted on, not modeled: {', '.join(report['only_painted'])}")
    if not surfaces:
        others.append(f"flat colors: {reasons['colors']}")
    if steps.no_human_head():
        others.append(f"head not set beside a human one: {steps.no_human_head()}")
    others += [f"head: {note['explained']}" for note in steps.notes("head")[-1:] if note.get("explained")]
    for view in views:
        hidden = float((view.mask & view.ignored).sum() / max(view.mask.sum(), 1))
        if hidden > IGNORED:
            others.append(f"{view.name}: {hidden:.0%} of the drawn figure is set to `ignore` in views.json, and no tool compared it")
    if steps.study.get("not_entered"):
        others.append(f"pictures that lie beside the sheet and were not used: {listed(steps.study['not_entered'], 12)}")
    others += [f"no answer yet from the user about: {name}" for name in steps.unanswered()]
    framed = differences(steps, found["stays"], args.out / "differences.png")
    args.save.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(bpy.data.filepath, args.save)
    handover(steps, args.out / "handover.md", args.save.resolve(), found["stays"], others, framed)
    triangles = report["triangles"]
    again = reopened(args.save)
    with (args.out / "reopened.json").open("x", encoding="utf-8") as fp:
        json.dump(again, fp, indent=1, ensure_ascii=False)
        fp.write("\n")
    steps.note(delivered=str(args.save.resolve()), sha256=model, page=str((args.out / "handover.md").resolve()))
    print(f"READY: {args.save.resolve()}")
    print("Outline " + ", ".join(share.values()))
    print(f"Triangles {triangles['cage']} in the cage, {triangles['with_modifiers']} with modifiers. Heaviest: " + ", ".join(f"{k} {v}" for k, v in triangles["heaviest"].items()))
    print("\n".join(lines))
    print(f"Reopened: {again['meshes']} meshes, {again['faces']} faces, {len(again['pictures'])} pictures, see {args.out / 'reopened.json'}")
    stays = [f"{line['name']}: {line['said']}, because {line['why']}" for line in found["stays"]] + others
    if stays:
        print("Tell the user what stays different:\n" + "\n".join(f"- {line}" for line in stays))
    first = [str(args.out / "differences.png")] if framed else []
    print("Show the user " + ", ".join([*first, *pictures, *(str(args.out / "wireframe" / f"{name}.png") for name in AROUND)]))
    print(f"The same as a page, for the handoff: {args.out / 'handover.md'}")
    print(steps.closing(), flush=True)


if __name__ == "__main__":
    main()
