import argparse
import re
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import soundness
from blender_review import array, select_objects
from head_check import Shape, Studio, aligned, head_marks, labelled_row, middle_of, over_ground, snapshot
from overlay import Stage, Turned, without_ink
from sheet_view import open_study, pixels, read_others, save_picture
from steps import Steps, fingerprint, listed, numbered, printed_number
from study_sheet import LABEL, WIDE, layout, paint, ruled, side_by_side, with_number

LOOSE = 0.001
CHANGED = 0.1, 0.0005
ROWS, SIZE = 2, 620


def painted(objects):
    surfaces = {slot.material for obj in objects for slot in obj.material_slots if slot.material and slot.material.node_tree}
    return sorted(s.name for s in surfaces if any(node.type == "TEX_IMAGE" and node.image for node in s.node_tree.nodes))


def hanging(objects):
    with without_ink(objects) as deps:
        shapes = [soundness.geometry(obj.evaluated_get(deps), array) for obj in objects]
    tall = float(np.ptp(np.concatenate([points[:, 2] for points, *_ in shapes])))
    found = {}
    for parts, own, other, gap in soundness.adrift(shapes, LOOSE * tall):
        row = found.setdefault(re.sub(r"\.[LR]$", "", objects[own].name), {"gap": 0.0, "nearest": objects[other].name, "parts": []})
        row["gap"] = round(max(row["gap"], gap), 4)
        row["parts"] += [objects[i].name for i in parts]
    return found


def told(name, row):
    more = len({re.sub(r"\.[LR]$", "", part) for part in row["parts"]}) - 1
    return f"{name}{f' with {more} more' if more else ''}, {row['gap']:.4f} from {row['nearest']}"


class Colored:
    spot = Studio.spot

    def __init__(self, stage, middle, wide):
        self.stage, self.middle, self.wide = stage, Vector(middle), wide

    def shoot(self, turn, path):
        view = Turned(turn, self.wide / SIZE)
        x, y = round(self.middle.dot(view.right) / view.unit - SIZE / 2), round(-self.middle.z / view.unit - SIZE / 2)
        return self.stage.shoot(view, (x, y, x + SIZE, y + SIZE), 1, path)


def over_white(rgba):
    return rgba[..., :3] * rgba[..., 3:] + (1 - rgba[..., 3:])


def photographed(stage, rows, folder):
    groups, found = {}, {}
    for view, zoom, box in (tile for row in rows for tile in row):
        groups.setdefault((view.name, zoom), (view, []))[1].append(box)
    for (name, zoom), (view, boxes) in groups.items():
        (a, b), (c, d) = np.min(boxes, axis=0)[:2].tolist(), np.max(boxes, axis=0)[2:].tolist()
        x0, y0 = view.box[:2]
        found[name, zoom] = a, b, over_white(stage.shoot(view, (x0 + a, y0 + b, x0 + c, y0 + d), zoom, folder / "part.png"))
    return found


def compared(row, shots):
    drawn, model = [], []
    for view, zoom, box in row:
        a, b, whole = shots[view.name, zoom]
        x0, y0, x1, y1 = (zoom * n for n in (box[0] - a, box[1] - b, box[2] - a, box[3] - b))
        drawn.append(ruled(paint(view, {}, zoom, box, False), view, zoom, box))
        model.append(ruled(whole[y0:y1, x0:x1].copy(), view, zoom, box))
    above, below = side_by_side(drawn), side_by_side(model)
    if above.shape[1] * 2 + 10 <= WIDE:
        return side_by_side([above, below])
    return np.concatenate([above, np.full((10, above.shape[1], 3), 0.1), below])


def frames(stage, head, levels):
    corners = np.array([list(corner) for corner in stage.corners])
    low, high = corners.min(axis=0), corners.max(axis=0)
    whole = Colored(stage, (low + high) / 2, 1.04 * float((high - low).max()))
    if not head or not levels:
        return whole, None, None
    points, faces = snapshot([head])
    tall = levels["eye"] - levels["chin"]
    wide = min(1.3 * (float(high[2]) - levels["chin"]), 6 * tall)
    near = Colored(stage, (0, float(points[:, 1].min()) + 1.05 * tall, levels["chin"] + 0.3 * wide), wide)
    return whole, near, middle_of(Shape(points, faces), levels)


def angled(stage, others, head, levels, folder):
    whole, near, middle = frames(stage, head, levels)
    for first in range(0, len(others), ROWS):
        some, rows = others[first : first + ROWS], []
        for other in some:
            close = bool(near and other.anchors)
            frame = near if close else whole
            spots = [frame.spot(other.turn, middle[name], SIZE) for name in ("eye", "chin")] if close else None
            row = labelled_row([aligned(other, spots, SIZE), over_ground(frame.shoot(other.turn, folder / "part.png"))], [other.turn] * 2)
            rows += [row, np.full((6, row.shape[1], 3), 0.8)]
        yield f"angles-{first // ROWS + 1}.png", [other.name for other in some], np.concatenate(rows[:-1])


def pictures_of(stage, objects, steps, views, study, folder):
    seen = []
    for name, label, row in layout(views, study["figures"]):
        row = [tile for tile in row if not tile[0].entry.get("perspective")]
        if any(label != "face" or (view.side != "back" and not view.entry.get("check_only")) for view, *_ in row):
            seen.append((name, row))
    shots = photographed(stage, [row for _, row in seen], folder)
    for name, row in seen:
        yield name, steps.items_of(name), compared(row, shots)
    others = [other for other in read_others(steps.folder / study["views_file"]) if other.turn is not None]
    if others:
        yield from angled(stage, others, *head_marks(objects, steps), folder)


def same_picture(path, picture):
    if not path.is_file():
        return False
    before = pixels(path)[LABEL:, :, :3]
    height, width = picture.shape[:2]
    if before.shape[0] != height or before.shape[1] < width:
        return False
    return bool((np.abs(before[:, :width] - picture).max(axis=2) > CHANGED[0]).mean() < CHANGED[1])


def parse_args():
    p = argparse.ArgumentParser(description="Set every part of the finished figure beside the same part of the sheet, enlarged, and open a line for each item.")
    p.add_argument("--study", type=Path, required=True, help="Directory written by study_sheet.py")
    p.add_argument("--out", type=Path, required=True, help="New directory")
    p.add_argument("--flat", action="store_true", help="The character keeps flat colors, so nothing will be projected")
    p.add_argument("--collection", help="Exact collection name, includes descendants")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    args.frame = args.include = args.exclude = None
    if not bpy.app.background or not bpy.data.filepath:
        p.error("Open the finished .blend in a separate background Blender process")
    if args.out.exists() or args.out.is_symlink():
        p.error("--out must be a new directory")
    return args


def main():
    args = parse_args()
    steps, (views, study) = Steps(args.study), open_study(args.study)
    objects, _ = select_objects(bpy.context.scene, args)
    if not objects:
        raise ValueError("No visible mesh in the requested scope")
    reasons = steps.before_look([obj.name for obj in objects])
    if not painted(objects) and not args.flat:
        reasons.append("Step 12, colors: project the sheet with project_colors.py first, so that you look at the figure the user gets. A character that keeps flat colors takes --flat")
    if reasons:
        raise ValueError(f"Not yet. Compare the parts once the whole figure stands.\n{numbered(reasons)}")
    model = fingerprint(bpy.data.filepath)
    stage = Stage(objects)
    stage.scene.render.use_persistent_data, stage.scene.cycles.samples = True, 4
    args.out.mkdir(parents=True)
    before, areas = steps.looks(), {}
    for name, items, picture in pictures_of(stage, objects, steps, views, study, args.out):
        last = before.get(name)
        kept = bool(last) and same_picture(Path(last["picture"]), picture)
        source = last["from"] if kept else model
        areas[name] = {"picture": str((args.out / name).resolve()), "from": source, "items": items}
        with_number(picture, printed_number(name, [source]), args.out / name)
    fresh = steps.open_looks(model, areas)
    same = [name for name in areas if name not in fresh]
    print(f"{len(areas)} pictures in {args.out}. Each shows the sheet first and the same area of your model below or beside it")
    if same:
        print(f"{len(same)} did not change since you read them, and their lines are kept: {listed(same, 40)}")
    posed = [view.name for view in views if view.entry.get("perspective")]
    if posed:
        print(f"Drawn in perspective: {', '.join(posed)}. Render the model from the source camera and set it beside that picture yourself, area by area")
    loose = hanging(objects)
    if loose:
        print("These parts hang free, nothing touches or surrounds them. Seat each on the part that carries it: " + "; ".join(told(name, row) for name, row in loose.items()))
    print(steps.next_step(), flush=True)


if __name__ == "__main__":
    main()
