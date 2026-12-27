import argparse
import json
import os
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from drawn_curves import draw_over, read_rough
from marks import coded
from measure_sheet import grid_lines
from sheet_view import open_study, save_picture
from steps import Steps, seal
from workflow import Flow, reasons
from contour_check import render_group, validate, unclaimed
from contract import GROUPS, hash_file, digest
from study_sheet import paint, step_for

ON_LINE = 0.7


def close_up(text):
    name, *numbers = text.split(",")
    if len(numbers) not in (4, 5):
        raise argparse.ArgumentTypeError("Expected VIEW,ACROSS0,ACROSS1,Z0,Z1 with an optional STEP for the grid")
    a0, a1, z0, z1, *step = map(float, numbers)
    if not (a0 < a1 and z0 < z1 and min(step, default=1) > 0):
        raise argparse.ArgumentTypeError("Give the smaller edge first and a positive step")
    return name, a0, a1, z0, z1, *(step or [None])


def parse_args():
    p = argparse.ArgumentParser(description="Lay hand-placed curves over the reference picture and pull them onto the drawn lines beside them.")
    p.add_argument("--study", type=Path, required=True, help="Directory written by study_sheet.py")
    p.add_argument("--curves", type=Path, required=True, help="JSON of named curves, by view, as [across, z] points in Blender units")
    p.add_argument("--out", type=Path, required=True, help="New directory")
    p.add_argument("--close", type=close_up, action="append", default=[], metavar="VIEW,A0,A1,Z0,Z1[,STEP]", help="Enlarge one area under a grid in Blender units")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    if not bpy.app.background:
        p.error("Run in a background Blender process")
    if args.out.exists() or args.out.is_symlink():
        p.error("--out must be a new directory")
    return args


def enlarge(view, curves, box, step, path, save=save_picture):
    a0, a1, z0, z1 = box
    corners = [np.array(view.to_pixel(a, z)) - view.box[:2] for a in (a0, a1) for z in (z0, z1)]
    low = np.maximum(np.floor(np.min(corners, axis=0)).astype(int), 0)
    high = np.minimum(np.ceil(np.max(corners, axis=0)).astype(int), view.mask.shape[::-1])
    if (high - low < 4).any():
        raise ValueError(f"--close {view.name}: the area lies outside the view")
    zoom = int(np.clip(round(1300 / (high - low).max()), 2, 24))
    picture = paint(view, curves, zoom, (*low, *high), detected=False)
    grid_lines(picture, view, step or step_for(view, zoom), zoom, low + view.box[:2])
    save(picture, path)


def main():
    args = parse_args()
    steps=Steps(args.study)
    steps.new_run(args.out)
    if waiting:=reasons(steps,"4.1"):
        raise ValueError(waiting[0])
    flow=Flow(steps)
    views, study = open_study(args.study)
    names = {view.name: view for view in views}
    rough = read_rough(args.curves, names)
    for name, *_ in args.close:
        if name not in names:
            raise ValueError(f"--close: no view is named {name!r}. Views: {sorted(names)}")
    result = {view.name: {"view": view.side, "unit": view.unit, "curves": draw_over(view, rough.get(view.name, {}))} for view in views}
    errors=[]
    for view in views:
        info=result[view.name]
        audit=info["audit"]={}
        try:
            info["coverage"]=validate(view,info["curves"],flow.plan,audit)
        except ValueError as exc:
            errors.append(str(exc))
        info.update(ground_y=view.sheet["ground_y"],axis_x=view.sheet["axis_x"],origin="original")
    args.out.mkdir(parents=True)
    if errors:
        steps.note(curves={},errors=errors,reference=flow.reference_key())
        for view in views:
            audit=result[view.name]["audit"]
            if audit:
                save_picture(unclaimed(view,audit),args.out/f"unclaimed-{view.name}.png")
        with (args.out/"unclaimed.json").open("x",encoding="utf-8") as fp:
            json.dump({name:item["audit"] for name,item in result.items()},fp,indent=1,allow_nan=False)
        raise ValueError(" | ".join(errors)+f". See {args.out}/unclaimed.json")
    seals = {}

    def save(picture, path):
        seals[path.name] = seal(f"{args.out.name} {path.name}", coded(picture, path))

    for view in views:
        curves = result[view.name]["curves"]
        zoom = int(np.clip(round(1500 / max(view.mask.shape)), 1, 8))
        for index,group in enumerate(GROUPS,1):
            if any(c["group"]==group for c in curves.values()):
                save(render_group(view,curves,zoom,group),args.out/f"5-{index}-{group}-{view.name}.png")
        save(render_group(view,curves,zoom),args.out/f"combined-{view.name}.png")
        report=result[view.name]["audit"]
        print(f"{view.name} source coverage {report['totals']}")
        if report["totals"]["missed"]:
            save(unclaimed(view,report),args.out/f"gaps-{view.name}.png")
        print(f"{view.name}: " + (", ".join(f"{number} {name}" for number, name in enumerate(curves, 1)) or "no curves"))
        for name, curve in curves.items():
            if curve["on_a_line"] < ON_LINE and curve["snap"] != "none":
                print(f'  look at {name}: {curve["on_a_line"]:.0%} of it lies on a drawn line')
    for count, (name, a0, a1, z0, z1, step) in enumerate(args.close, 1):
        enlarge(names[name], result[name]["curves"], (a0, a1, z0, z1), step, args.out / f"close-{count}-{name}.png", save)
    with (args.out / "curves.json").open("x", encoding="utf-8") as fp:
        json.dump({
            "height": study["height"],
            "study": os.path.relpath(args.study.resolve(), args.out.resolve()),
            "views": result,
        }, fp, indent=1, ensure_ascii=False, allow_nan=False)
        fp.write("\n")
    identity=[n for own in result.values() for n,c in own["curves"].items() if c["group"]=="face" or (flow.plan["profile"]=="nonhuman" and c["group"]=="head")]
    steps.record_run(args.out,seals,[args.out/"curves.json",args.curves],curves={v.name:list(result[v.name]["curves"]) for v in views},
                     trace_hash=hash_file(args.out/"curves.json"),reference=flow.reference_key(),identity=identity,
                     view_keys={v:digest(data) for v,data in result.items()})
    print("EMBED the combined-*.png images in chat before building. Then fill Reviews and Identity / curves")
    print(f"Open every picture in {args.out} and compare each curve with the line under it")
    print(steps.closing())


if __name__ == "__main__":
    main()
