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
from blender_review import array, audit, clay_views, framing, poor_quads, character_objects, mesh_coverage, suppress_modifiers, verdict
from head_check import bald_head
from overlay import show
from marks import coded, write_code
from part_check import hanging, painted, told
from sheet_view import open_study, pixels, save_picture
from silhouette_check import compare
from steps import ASKED, TASK, EASY, Steps, fingerprint, listed, numbered, refused, seal
from contract import files, hash_file, load, valid_text
from finish import init_finish
from workflow import Flow
from stage_check import validate_live
from mesh_policy import topology, construction, summary as mesh_summary, compare_export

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
    p.add_argument("--explain", type=explained, action="append", default=[], metavar="NAME=WHY", help=f"Accept an outline between {POOR:.0%} and {GOOD:.0%} that improved on a revised build, a part that hangs free, or flat colors, with the reason the user will read")
    p.add_argument("--collection", help="Optional collection containing every renderable character mesh")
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


def approval(steps,name,why):
    quote=why.partition(":")[2].strip()
    return {quote} if quote in steps.decisions() and steps.approved("accept",name,quote) else set()


def technique(steps,name,why):
    # A reference drawn with flat colors or intentionally suspended objects
    # needs a description. It never waives a color, shape or remaining-frame check.
    if why.casefold().startswith("user:"):
        return refused(why,False,decisions=approval(steps,name,why))
    if EASY.search(why) or not valid_text(why,5):
        return "describe the visible source evidence for this construction choice"
    if name=="colors" and not re.search(r"flat|uniform|solid|unshaded|constant|đồng nhất|màu phẳng|đơn sắc|đồng màu",why,re.I):
        return "identify the flat or uniform coloring visible in the source"
    return None


def outlines(objects, views, folder, reasons, steps):
    rows, problems = {}, []
    for view in views:
        place = folder / f"outline-{view.name}"
        found = compare(objects, view, place)
        rows[view.name] = row = {k: found[k] for k in ("overlap", "edge_px", "best_fit", "worst")}
        if found["overlap"] >= GOOD:
            continue
        why = reasons.get(view.name)
        no = refused(why,steps.outline_tried(view.name,found["overlap"]),decisions=approval(steps,view.name,why)) if why else None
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
    if not stays:
        lines.append("No unresolved difference was recorded within the measured views and tolerances. The sheet cannot establish all hidden surfaces.")
    if framed:
        lines += ["Each pair shows the sheet and then the model. The pink frames were set by measurement, not by the one who built the model.", "", "![What still differs](differences.png)", ""]
    if stays:
        lines += ["| Place | What differs | Why it stays |", "| --- | --- | --- |", *(f"| {cell(line['name'])} in {line['picture']} | {cell(line['said'])} | {cell(line['why'])} |" for line in stays)]
    lines += ["", "## Also tell the user", "", *(f"- {line}" for line in others or ["nothing else"])]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def reopened(path,args):
    bpy.ops.wm.open_mainfile(filepath=str(path.resolve()),load_ui=False,use_scripts=False)
    meshes = character_objects(bpy.context.scene,args)[0]
    pictures = [image for image in bpy.data.images if image.source in {"FILE", "TILED"} and image.users]
    return {
        "file": str(path.resolve()),
        "sha256": fingerprint(path),
        "meshes": len(meshes),
        "coverage":mesh_coverage(meshes,args.collection),
        "faces": sum(len(obj.data.polygons) for obj in meshes),
        "without_material": [obj.name for obj in meshes if not any(slot.material for slot in obj.material_slots)],
        "pictures": {image.name: {"size": list(image.size), "packed": bool(image.packed_files)} for image in pictures},
        "armatures": len(bpy.data.armatures),
        "linked_libraries": len(bpy.data.libraries),
    }


def main():
    args = parse_args()
    steps, views = Steps(args.study), open_study(args.study)[0]
    steps.new_run(args.out)
    reasons = dict(args.explain)
    objects, _ = character_objects(bpy.context.scene, args)
    deps = bpy.context.evaluated_depsgraph_get()
    counts = {obj.name: audit(obj, obj.evaluated_get(deps)) for obj in objects}
    empty=[obj.name for obj in objects if not counts[obj.name]]
    if empty:
        raise ValueError(f"Cannot certify unevaluated or empty meshes: {empty}")
    if not objects:
        raise ValueError("No visible mesh in the requested scope")
    model, free = fingerprint(bpy.data.filepath), hanging(objects)
    unknown = set(reasons) - {view.name for view in views} - {"colors", *free}
    if unknown:
        raise ValueError(f"--explain knows the views of the study, colors and the parts that hang free: {', '.join(free) or 'none here'}. Not {sorted(unknown)}")
    for name in {"colors", *free} & set(reasons):
        if no := technique(steps,name,reasons[name]):
            raise ValueError(f"--explain {name}: {no}")
    problems = steps.before_look([obj.name for obj in objects]) + bald_head(objects, steps)
    if problems:
        raise ValueError("NOT READY. "+numbered(problems))
    if args.exclude_modifier!="^(Outline|Subdivision)$":
        raise ValueError("Use the standard modifier policy for delivery")
    stamp=validate_live(steps,objects,views,"delivery")
    flow=Flow(steps)
    plan=flow.plan
    problems+=topology(objects,plan["topology"],plan["rules"])
    problems+=construction(objects,plan["rules"],steps.items.parent)
    original=mesh_summary(objects)
    if original["missing"]:
        problems.append("Missing material images")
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
    # The master exception list is checked face by face above. Crossing and quad faults still apply.
    verdict_rows=audited if plan["topology"]=="HIGH" else [{**r,"edge_flow":{**r["edge_flow"],"other_faces":0}} for r in audited]
    passed, lines = verdict(verdict_rows)
    if not passed:
        problems.append(f"Step 13, mesh: {lines[0]}. Bad quads are red in {args.out / 'wireframe'}")
    heavy = sorted(objects, key=lambda obj: -counts[obj.name]["evaluated_triangles"])[:5]
    found = steps.looked()
    report = {
        "ready": not problems,
        "coverage":mesh_coverage(objects,args.collection),
        "model": bpy.data.filepath,
        "sha256": model,
        "problems": problems,
        "outlines": rows,
        "regional": stamp["results"],
        "measurement_board": flow.latest["board"]["board"],
        "trace_board": str(Path(flow.latest["board"]["board"]).with_name("profiles.json")),
        "reviewed_joins":plan.get("joins",[]),
        "region_owners":flow.owners(),
        "absent":plan.get("absent",{}),
        "absence_views":plan.get("absence_views",{}),
        "other_borders":plan.get("other_borders",{}),
        "cameras": stamp["cameras"],
        "turned_color":stamp["turned_color"],
        "visible_features":{k:{a:r[a] for a in ("visible_color","diameter") if r.get(a)}
                            for k,r in stamp["results"].items() if r.get("visible_color") or r.get("diameter")},
        "mesh_kind":plan["topology"],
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
    turns=stamp["turned_color"]
    others.append("Checked interior color at "+", ".join(map(str,turns["angles"]))+" degrees. Small or concealed regions still need visual inspection.")
    if turns["insufficient"]:
        others.append("Too few reference pixels for a separate rotation palette on "+", ".join(turns["insufficient"]))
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
    measurements=load(steps.folder/"measurements.json")
    others += [f"{key} {r['source']}: {r.get('why','')}" for key,r in measurements.items() if r["source"] in ("unknown","inferred")]
    limited=[k for k,r in stamp["results"].items() if r["resolution_limited"]]
    if limited:
        others.append(f"Resolution limited to the source pixels. Percentage precision is unverified for {', '.join(limited)}")
    others += [f"{key}: {reason}" for key,reason in plan.get("absent",{}).items()]
    others += [f"{view} edge {idx}: {data}" for view,edges in plan.get("other_borders",{}).items() for idx,data in edges.items()]
    others += [f"Absence evidence for {key}: {evidence}" for key,evidence in plan.get("absence_views",{}).items()]
    others += [f"Intentional contact: {item}" for item in plan.get("joins",[])]
    others += [f"Step {n} outside scope. User request: {steps.said(TASK)['asked']}" for n in range(14,22) if n not in plan["requested"]]
    if any(view.entry.get("perspective") for view in views):
        others.append("Perspective agreement is projected in fitted cameras. Hidden depth remains unverified")
    framed = differences(steps, found["stays"], args.out / "differences.png")
    args.save.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(bpy.data.filepath, args.save)
    others.append(f"Checked all {len(objects)}/{len(objects)} renderable meshes. See coverage in report.json for the complete list")
    handover(steps, args.out / "handover.md", args.save.resolve(), found["stays"], others, framed)
    triangles = report["triangles"]
    again = reopened(args.save,args)
    with (args.out / "reopened.json").open("x", encoding="utf-8") as fp:
        json.dump(again, fp, indent=1, ensure_ascii=False)
        fp.write("\n")
    reopened_objects=character_objects(bpy.context.scene,args)[0]
    reopen_issues=compare_export(original,mesh_summary(reopened_objects))
    if reopen_issues or again["sha256"]!=model or again["without_material"]:
        raise ValueError(f"NOT READY. Reopened file differs: {reopen_issues}, {again['without_material']}")
    reviewed=files([*pictures,*(args.out/"wireframe"/f"{name}.png" for name in AROUND)])
    receipt=dict(delivered=str(args.save.resolve()),sha256=model,page=str((args.out/"handover.md").resolve()),
                 final_views=reviewed,reopened=hash_file(args.out/"reopened.json"),look_key=steps.look_key())
    proof=[args.save,args.out/"handover.md",args.out/"report.json"]
    if not plan["requested"] and not plan["exports"]:
        seals={}
        for i,raw in enumerate(reviewed,1):
            name=f"review-{i:02d}-{Path(raw).name}"
            seals[name]=seal(f"{args.out.name} {name}",coded(pixels(Path(raw))[...,:3],args.out/name))
        steps.record_run(args.out,seals,proof,**receipt)
    else:
        steps.note(files=files(proof),**receipt)
    init_finish(steps.items.parent,steps,str(args.save.resolve()))
    print(f"HIGH CHECKED: {args.save.resolve()}. Run steps.py --check for the complete request")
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
