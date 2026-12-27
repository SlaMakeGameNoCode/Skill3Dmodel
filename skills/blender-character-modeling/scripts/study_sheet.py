import argparse
import json
import os
import time
import sys
from itertools import combinations


from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from line_art import draw, enlarged, labelled, simplified
from measure_sheet import grid_lines, write
from marks import coded
from sheet_view import fingerprint, level_marks, pixels, read_others, read_views, spread
from steps import HOW, PICTURES, VERSION, Steps, listed, numbered, seal, sheets
from contract import source_keys, files, create
from contour_check import catalog_lines
from regions import catalogue

COLORS = ((0.0, 0.62, 0.25), (0.85, 0.1, 0.75), (0.95, 0.5, 0.0), (0.0, 0.6, 0.75), (0.5, 0.25, 0.9))
RED, BLUE = (0.9, 0.05, 0.05), (0.05, 0.25, 0.85)
SAME = 0.006
WIDE = 1900
STRIP = 34, 160
PLAIN, ASIDE = 0.1, 0.5
PICTURE_FILES = {".png", ".jpg", ".jpeg", ".webp"}


def parse_args():
    p = argparse.ArgumentParser(description="Study a sheet: hold the views against each other, draw every line, enlarge every area.")
    p.add_argument("--views", type=Path, required=True, help="JSON list of views")
    p.add_argument("--height", type=float, required=True, help="Blender units between top_y and ground_y")
    p.add_argument("--only-sheet", action="store_true", help="You were given no other picture of this character")
    p.add_argument("--out", type=Path, required=True, help="New directory")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    if not bpy.app.background:
        p.error("Run in a background Blender process")
    if args.out.exists() or args.out.is_symlink():
        p.error("--out must be a new directory")
    if not args.height > 0:
        p.error("--height must be positive")
    return args


def extent(view):
    mask = view.mask & ~view.ignored
    rows, columns = np.flatnonzero(mask.any(axis=1)), np.flatnonzero(mask.any(axis=0))
    if not len(rows):
        raise ValueError(f"{view.name}: no figure stands out from the background. Check crop, tolerance and mask")
    x0, y0 = view.box[:2]
    box = [int(columns[0]) + x0, int(rows[0]) + y0, int(columns[-1]) + 1 + x0, int(rows[-1]) + 1 + y0]
    across = sorted(float(view.exact(u, 0)[0]) for u in (box[0], box[2]))
    return {"px": box, "across": across, "z": [float(view.place(0, v)[1]) for v in (box[3], box[1])]}


def settled(views):
    unsure = [f"{view.name} {spot}, {count} px" for view in views for spot, count in view.unsure]
    if unsure:
        raise ValueError(
            "The figure closes in areas that have the color of the background, round these pixels: " + "; ".join(unsure) + ". "
            'Look at each one on the sheet. Background seen between two parts, such as the legs: add its pixel to "gaps" of that view. '
            'A part of the figure, such as a white shirt: put a "solid" box over it'
        )


def check_cameras(views):
    for view in views:
        if view.entry.get("perspective") and not view.entry.get("camera"):
            raise ValueError(f"{view.name}: specify the name of a fitted Blender perspective camera")


def left_aside(views, others):
    crops, tall = {}, {}
    for view in views:
        path = view.source.resolve()
        crops.setdefault(path, []).append(view.box)
        tall[path] = max(tall.get(path, 0), view.sheet["ground_y"] - view.sheet["top_y"])
    for other in others:
        crops.setdefault(other.image.resolve(), []).append(other.crop or (0, 0, 10**6, 10**6))
    found = []
    for path, least in tall.items():
        picture = pixels(path)
        rim = np.concatenate([picture[:4].reshape(-1, 4), picture[-4:].reshape(-1, 4), picture[:, :4].reshape(-1, 4), picture[:, -4:].reshape(-1, 4)])
        ground = np.median(rim, axis=0)
        if (np.abs(rim - ground).max(axis=1) < PLAIN).mean() < 0.9:
            continue
        drawn = np.abs(picture - ground).max(axis=2) > PLAIN
        for x0, y0, x1, y1 in crops[path]:
            drawn[y0:y1, x0:x1] = False
        step = max(1, round(least / 120))
        rows, columns = (n // step * step for n in drawn.shape)
        small = drawn[:rows, :columns].reshape(rows // step, step, columns // step, step).mean(axis=(1, 3)) > 0.25
        names = labelled(spread(small, np.logical_or))
        for name in np.unique(names[names >= 0]):
            y, x = np.nonzero((names == name) & small)
            high, wide = (len(y) and (np.ptp(n) + 1) for n in (y, x))
            if high * step > ASIDE * least and wide * step > 0.08 * least and len(y) > 0.1 * high * wide:
                found.append(f"[{x.min() * step}, {y.min() * step}, {(x.max() + 1) * step}, {(y.max() + 1) * step}] of {path.name}")
    if found:
        raise ValueError(
            f"These drawings stand on the sheet and in no entry: {'; '.join(found)}. Enter each one, a front, side or back view as a view, "
            'anything else as {"name": ..., "view": "other", "image": ..., "crop": [x0, y0, x1, y1]}, so that it is looked at like the rest'
        )
    used = {*crops, *((view.source.parent / view.entry["mask"]).resolve() for view in views if "mask" in view.entry)}
    beside = {path.resolve() for own in crops for path in own.parent.iterdir() if path.suffix.lower() in PICTURE_FILES}
    return sorted(path.name for path in beside - used)


def hold_together(views):
    boxes = {view.name: extent(view) for view in views}
    limit = SAME * views[0].height
    tops = [box["z"][1] for box in boxes.values()]
    if max(tops) - min(tops) > limit:
        listed = ", ".join(f'{box["z"][1]:.3f} in {name}' for name, box in boxes.items())
        raise ValueError(f"The top of the figure sits at {listed}. Correct top_y and ground_y until every view agrees")
    notes = []
    for a, b in combinations(views, 2):
        if a.axis != b.axis:
            continue
        low, high = (boxes[b.name]["across"][k] - boxes[a.name]["across"][k] for k in (0, 1))
        shift, spread = (low + high) / 2, (high - low) / 2
        if abs(shift) > limit and abs(spread) <= limit:
            raise ValueError(
                f"{b.name} sits {abs(shift) / b.unit:.1f} px beside {a.name}. "
                f"Set axis_x of {b.name} to {b.sheet['axis_x'] + shift * b.sign / b.unit:.1f}, or correct {a.name} by the same amount"
            )
        if max(abs(low), abs(high)) > limit:
            notes.append(f"{a.name} and {b.name} differ by {low / b.unit:.0f} px on one side and {high / b.unit:.0f} px on the other")
    marks = level_marks(views)
    if len({view.axis for view in views}) > 1 and len(marks) < 3:
        raise ValueError("Name at least three landmarks, such as Chin, Cuff and Hem, in the front and in the side view, so that their scales can be compared")
    return boxes, marks, notes


def bands(views, boxes):
    top, low = max(b["z"][1] for b in boxes.values()), min(b["z"][0] for b in boxes.values())
    chin = [view.place(*view.sheet["landmarks"]["Chin"])[1] for view in views if "Chin" in view.sheet["landmarks"]]
    if not chin:
        edges = np.linspace(top, low, 9)
        out = []
    else:
        chin = float(np.mean(chin))
        head = top - chin
        out = [("head", chin - 0.16 * head, top + 0.04 * head), ("face", chin - 0.06 * head, chin + 0.66 * head)]
        edges = np.linspace(chin, low, int(np.clip(round((chin - low) / head), 3, 9)) + 1)
    tall = abs(edges[1] - edges[0])
    return out + [("body", b - 0.1 * tall, a + 0.1 * tall) for a, b in zip(edges[:-1], edges[1:])]


def tiles(view, low, high):
    x0, y0 = view.box[:2]
    height, width = view.mask.shape
    a = int(np.clip(np.floor(view.to_pixel(0, high)[1] - y0), 0, height - 1))
    b = int(np.clip(np.ceil(view.to_pixel(0, low)[1] - y0), a + 1, height))
    tall = b - a
    seen = np.flatnonzero((view.mask & ~view.ignored)[a:b].any(axis=0))
    if tall < 4 or not len(seen):
        return []
    runs = np.split(seen, np.flatnonzero(np.diff(seen) > 0.3 * tall) + 1)
    pad = max(2, round(0.05 * tall))
    out = []
    for run in runs:
        c, d = max(run[0] - pad, 0), min(run[-1] + 1 + pad, width)
        if run[-1] - run[0] < 0.05 * tall:
            continue
        cuts = np.linspace(c, d, int(np.ceil((d - c) / (1.6 * tall))) + 1)
        out += [(int(np.floor(p)), a, int(np.ceil(q)), b) for p, q in zip(cuts[:-1], cuts[1:])]
    return out


def paint(view, curves, zoom, box=None, lines=True, detected=True):
    x0, y0, x1, y1 = view.box
    a, b, c, d = box or (0, 0, x1 - x0, y1 - y0)
    base = np.clip(enlarged(view.picture[b:d, a:c, :3], zoom), 0, 1)
    if not lines:
        return base
    base = base * 0.6 + 0.4
    thick = max(1, round(zoom / 4))
    for kind, points in sorted(view.drawing(), key=lambda line: line[0] == "outline") if detected else ():
        draw(base, (points - (a, b)) * zoom, RED if kind == "outline" else BLUE, thick + (kind == "outline"))
    for number, (name, curve) in enumerate(curves.items(), 1):
        points = np.array([view.to_pixel(*p) for p in curve["points"]]) - (x0 + a, y0 + b)
        color = COLORS[number % len(COLORS)]
        draw(base, points * zoom, color, thick + 1)
        u, v = points[len(points) // 2] * zoom
        write(base, str(number), int(u) + 4, int(v) + 2, 2, color)
    return base


def step_for(view, zoom, gap=70):
    step = 10.0 ** np.floor(np.log10(gap * view.unit / zoom))
    return next(float(step * k) for k in (1, 2, 5, 10) if step * k / view.unit * zoom >= gap)


def show_how(folder):
    made = {}
    folder.mkdir()
    for source, own in sheets(7, 8, 9, 10, must=True).items():
        picture = pixels(PICTURES / source)[..., :3].copy()
        picture[: STRIP[0], -STRIP[1] :] = picture[STRIP[0] // 2, -STRIP[1] - 2]
        name = f"{Path(source).stem}.png"
        made[name] = {"steps": own["steps"], "seal": seal(name, coded(picture, folder / name))}
    return made


def enlarge_others(others, folder, first):
    made = {}
    for order, other in enumerate(others, first):
        picture = other.picture()
        zoom = int(np.clip(round(min(1100 / picture.shape[0], WIDE / picture.shape[1])), 1, 12))
        name = f"{order:02d}-other-{other.name}.png"
        made[name] = seal(name, coded(np.clip(enlarged(picture, zoom), 0, 1), folder / name))
    return made


def layout(views, boxes):
    for order, (label, low, high) in enumerate(bands(views, boxes), 1):
        rows, wide = [[]], 0
        for view in views:
            zoom = int(np.clip(round((900 if label == "face" else 700) / ((high - low) / view.unit)), 2, 16))
            found = tiles(view, low, high)
            for number, box in enumerate(found, 1):
                across = (box[2] - box[0]) * zoom
                if rows[-1] and wide + across > WIDE:
                    rows.append([])
                    wide = 0
                rows[-1].append((view, zoom, box, view.name + (f".{number}" if len(found) > 1 else "")))
                wide += across + 10
        for row in filter(None, rows):
            yield f"{order:02d}-{label}-{'+'.join(name for *_, name in row)}.png", label, [tile[:3] for tile in row]


def side_by_side(pictures):
    tall = max(picture.shape[0] for picture in pictures)
    gap = np.full((tall, 10, 3), 0.35)
    parts = []
    for picture in pictures:
        parts += [np.pad(picture, ((0, tall - picture.shape[0]), (0, 0), (0, 0)), constant_values=1.0), gap]
    return np.concatenate(parts[:-1], axis=1)


def ruled(picture, view, zoom, box):
    grid_lines(picture, view, step_for(view, zoom), zoom, np.array(box[:2]) + view.box[:2])
    return picture


def enlarge(views, boxes, folder):
    made = {}
    for name, _, row in layout(views, boxes):
        picture = side_by_side([ruled(paint(view, {}, zoom, box, False), view, zoom, box) for view, zoom, box in row])
        made[name] = seal(name, coded(picture, folder / name))
    return made


def main():
    args = parse_args()
    others = read_others(args.views)
    if not others and not args.only_sheet:
        raise ValueError(
            "Which other pictures of this character were you given? A concept or a three-quarter view shows the cheek, which no front or side view does. Add each one to "
            f'{args.views.name} as {{"name": "concept", "view": "other", "image": "concept.png", "crop": [x0, y0, x1, y1], "turn": 35}}, or pass --only-sheet when there is none'
        )
    if others and args.only_sheet:
        raise ValueError(f"--only-sheet contradicts {args.views.name}, which lists {', '.join(other.name for other in others)}")
    views = read_views(args.views, args.height)
    settled(views)
    check_cameras(views)
    flat=[v for v in views if not v.entry.get("perspective")]
    boxes, marks, notes = hold_together(flat) if flat else ({}, {}, [])
    boxes.update({v.name:extent(v) for v in views if v not in flat})
    keys=source_keys(args.views,pixels_only=True)
    beside = left_aside(views, others)
    args.out.mkdir(parents=True)
    from source_agreement import compare
    from source_info import inspect_sources
    from sheet_view import entries_of
    provenance=inspect_sources(args.views,entries_of(args.views))
    create(args.out/"source-info.json",provenance)
    pairs=compare(views,args.out)
    create(args.out/"view-disagreements.json",pairs)
    comparisons=[args.out/"source-info.json",args.out/"view-disagreements.json",*(args.out/p["overlay"] for p in pairs)]
    for pair in pairs:
        if any(q["over"]["clear"]>.025 for q in pair["directions"]):
            notes.append(f"Check {pair['views']} registration and view-disagreements.json before modeling")
    lines = {}
    for view in views:
        zoom = int(np.clip(round(1500 / max(view.mask.shape)), 1, 8))
        name = f"outline-{view.name}.png"
        lines[name] = seal(name, coded(paint(view, {}, zoom), args.out / name))
        kinds = [kind for kind, _ in view.drawing()]
        box = boxes[view.name]
        print(json.dumps({
            "view": view.name, "figure_px": box["px"], "across": np.round(box["across"], 4).tolist(), "z": np.round(box["z"], 4).tolist(),
            "outlines": kinds.count("outline"), "lines": kinds.count("detail"), "floor_shadow_px": view.shadow_px,
        }))
    made = enlarge(views, boxes, args.out)
    made |= enlarge_others(others, args.out, 1 + max(int(name[:2]) for name in made))
    drawn = {view.name: [[kind, simplified(p, 0.05).round(2).tolist()] for kind, p in view.drawing()] for view in views}
    with (args.out / "lines.json").open("x", encoding="utf-8") as fp:
        json.dump(drawn, fp, separators=(",", ":"))
    create(args.out/"regions.json",{v.name:catalogue(v) for v in views})
    create(args.out/"candidates.json",{v.name:list(catalog_lines(v)) for v in views})
    study = {
        "sources": keys,
        "calibration":source_keys(args.views),
        "version": VERSION,
        "receipts":True,
        "comparison":"view-disagreements.json",
        "provenance":"source-info.json",
        "started_at":time.time(),
        "request_thread":os.environ.get("T3CODE_THREAD_ID"),
        "height": args.height,
        "project_root":str(args.views.resolve().parent),
        "views_file": os.path.relpath(args.views.resolve(), args.out.resolve()),
        "views_sha256": fingerprint(args.views),
        "figures": {view.name: {"view": view.side, "check_only": bool(view.entry.get("check_only")), "perspective": bool(view.entry.get("perspective")), **boxes[view.name]} for view in views},
        "shared_landmarks_differ_by": marks,
        "notes": notes,
        "not_entered": beside,
        "close_ups": made | lines,
        "sheets": show_how(args.out / HOW),
    }
    study["evidence"]=files([*comparisons,args.out/"lines.json",args.out/"candidates.json",args.out/"regions.json",*(args.out/p for p in study["close_ups"]),*(args.out/HOW/p for p in study["sheets"])])
    with (args.out / "study.json").open("x", encoding="utf-8") as fp:
        json.dump(study, fp, indent=1, ensure_ascii=False, allow_nan=False)
        fp.write("\n")
    print(json.dumps({"shared_landmarks_differ_by": marks, "notes": notes}, ensure_ascii=False))
    print(f"Check that the red line runs around the whole figure in {', '.join(f'outline-{view.name}.png' for view in views)}.")
    if beside:
        print(f"Beside the sheet lie pictures that no entry of {args.views.name} names: {listed(beside, 12)}. Enter those that show this character. The user is told of the rest")
    steps = Steps(args.out)
    steps.note(study=len(made) + len(lines), blender=Path(bpy.app.binary_path).as_posix())
    steps.open_list()
    steps.write_progress()
    print("A code of five characters stands somewhere in every picture, also in outline-<view>.png and in the pictures of how it is done. Open each one and look for it")
    print(steps.next_step())
    print("Active character "+steps.where())


if __name__ == "__main__":
    main()
