import argparse
import copy
import re
import shutil
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import edge_flow
import soundness
from blender_review import Clay, array, poor_quads, character_objects, mesh_coverage, suppress_modifiers
from head_check import Shape, Studio, aligned, bald_head, base_mesh, head_marks, labelled_row, middle_of, on_face, over_ground, snapshot
from marks import coarse, coded, differing, heat_of, glyphs, label_spot, on_empty, outline_box, overlapping, size_for, surface_of, touched, write_code
from overlay import Stage, Turned, without_ink
from sheet_view import open_study, pixels, read_others
from steps import Steps, fingerprint, fresh_code, listed, numbered, seal
from contract import load
from metrology import ref_bounds
from workflow import Flow
from study_sheet import WIDE, bands, layout, paint, ruled, side_by_side

LOOSE = 0.001
ROWS, SIZE = 2, 620
FINE = 3
BARE = "^(Outline|Subdivision)$"
FACE_TURNS, TURNS = (0, 40), (45, 225)
FACE_LINES = "loops round the eyes", "loops round the mouth", "the rest of the face"
LINE = 3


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


def posed(view):
    if view.entry.get("perspective") or "turn" not in view.entry:
        return view
    own, side = copy.copy(view), Turned(view.entry["turn"], view.unit)
    own.right, own.toward = side.right, side.toward
    return own


def photographed(stage, rows, folder):
    groups, found = {}, {}
    for view, zoom, box in (tile for row in rows for tile in row):
        groups.setdefault((view.name, zoom), (posed(view), []))[1].append(box)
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
    starts = np.cumsum([0] + [tile.shape[1] + 10 for tile in drawn[:-1]]).tolist()
    above, below = side_by_side(drawn), side_by_side(model)
    if above.shape[1] * 2 + 10 <= WIDE:
        return side_by_side([above, below]), [((x, 0), (x + above.shape[1] + 10, 0)) for x in starts]
    return np.concatenate([above, np.full((10, above.shape[1], 3), 0.1), below]), [((x, 0), (x, above.shape[0] + 10)) for x in starts]


def frames_of(stage, head, levels):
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
    whole, near, middle = frames_of(stage, head, levels)
    for first in range(0, len(others), ROWS):
        some, rows = others[first : first + ROWS], []
        for other in some:
            close = bool(near and other.anchors)
            frame = near if close else whole
            spots = [frame.spot(other.turn, middle[name], SIZE) for name in ("eye", "chin")] if close else None
            row = labelled_row([aligned(other, spots, SIZE), over_ground(frame.shoot(other.turn, folder / "part.png"))], [other.turn] * 2)
            rows += [row, np.full((6, row.shape[1], 3), 0.8)]
        yield f"angles-{first // ROWS + 1}.png", [other.name for other in some], np.concatenate(rows[:-1])


def stacked(tiles):
    wide = max(tile.shape[1] for tile in tiles)
    above, below = (np.pad(tile, ((0, 0), (0, wide - tile.shape[1]), (0, 0)), constant_values=1.0) for tile in tiles)
    return np.concatenate([above, np.full((10, wide, 3), 0.35), below])


def wired(objects, views, figures, face, folder):
    if any(re.search(BARE, m.name) for obj in objects for m in obj.modifiers):
        suppress_modifiers(objects, BARE)
    deps = bpy.context.evaluated_depsgraph_get()
    shots, marks, points = [], [], []
    for obj in objects:
        ev = obj.evaluated_get(deps)
        marks.append(poor_quads(obj, ev, edge_flow))
        shots.append((bpy.data.meshes.new_from_object(ev, depsgraph=deps), ev.matrix_world.copy()))
        matrix = np.array(ev.matrix_world)
        points.append(array(shots[-1][0].vertices, "co", 3, np.float32) @ matrix[:3, :3].T + matrix[:3, 3])
    clay = Clay(shots, wire=True, marks=marks, samples=6)
    clay.scene.render.use_persistent_data = True
    reach = float(np.ptp(np.concatenate(points), axis=0).max())
    everything, groups = set(range(len(objects))), {}
    for order, (label, low, high) in enumerate(bands(views, figures), 1):
        chosen = face if label == "face" and face else everything
        near = np.concatenate([points[k][(points[k][:, 2] > low) & (points[k][:, 2] < high)] for k in sorted(chosen)])
        if len(near) < 4:
            continue
        shown = []
        for turn in FACE_TURNS if label == "face" else TURNS:
            view = Turned(turn, 1)
            across = near @ np.array(view.right)
            left, right = float(across.min()), float(across.max())
            center = view.right * ((left + right) / 2) + view.toward * float((near @ np.array(view.toward)).mean()) + Vector((0, 0, (low + high) / 2))
            shown.append((view.toward, center, 1.04 * (right - left), high - low))
        groups.setdefault(label == "face", []).append((f"{order:02d}-{label}-wire.png", chosen, shown))
    for close, group in groups.items():
        limit = (WIDE / 2 - 10, 900) if close else (WIDE, 640)
        unit = max(length / most for _, _, shown in group for *_, wide, tall in shown for length, most in zip((wide, tall), limit))
        for name, chosen, shown in group:
            clay.show_only(chosen)
            tiles = []
            for toward, center, wide, tall in shown:
                size, path = (max(8, round(wide / unit)), max(8, round(tall / unit))), folder / "wire.png"
                clay.shoot(toward, center, max(size) * unit, reach, size, path, unit)
                tiles.append(over_white(pixels(path)))
                path.unlink()
            yield name, list(FACE_LINES) if close else ["wireframe"], side_by_side(tiles) if close else stacked(tiles)


class Looks:
    def __init__(self, steps):
        self.folder, notes = steps.folder, steps.notes("look")
        self.first, self.last = (self.load(notes[k]["file"]) if notes else {} for k in (0, -1))
        self.before, self.file, self.now = steps.looks(), f"looks/{len(notes) + 1:02d}.npz", {}
        self.errors={}

    def load(self, file):
        path = self.folder / file
        if not path.is_file():
            return {}
        with np.load(path) as data:
            return {name: data[name] for name in data.files}

    def seen(self, view, model):
        self.now[f"view {view.name}"] = (np.clip(model, 0, 1) * 255).round().astype(np.uint8)

    def earlier(self, view):
        found = self.first.get(f"view {view.name}")
        return None if found is None else found.astype(np.float32) / 255

    def unchanged(self, name, picture, frames):
        blocks = self.now[f"picture {name}"] = coarse(picture)
        last = self.before.get(name)
        if not last or not np.array_equal(blocks, self.last.get(f"picture {name}")) or not Path(last["picture"]).is_file():
            return False
        return len(last["frames"])==len(frames) and all(
            all(own.get(k)==patch[k] for k in ("view","box","identity","pixels","tried","twin"))
            for own,patch in zip(last["frames"],frames))

    def improved(self, row):
        # A mere change in color, pose, or name never counts as a repair.
        residual=[]
        for view,_,box in row:
            previous,current=self.errors[view.name]
            if previous is None:
                return False
            x,y,X,Y=box
            residual.append(float((previous[y:Y,x:X]-current[y:Y,x:X]).mean()))
        return bool(residual) and min(residual)>=-.01 and max(residual)>.01

    def save(self):
        path = self.folder / self.file
        path.parent.mkdir(exist_ok=True)
        np.savez_compressed(path, **self.now)


def measured(stage, views, looks, folder, steps):
    flow=Flow(steps)
    head=next(n for n,role in flow.plan["parts"].items() if role=="head")
    curves=load(Path(flow.latest["curves"]["run"])/"curves.json")["views"]
    chin = [view.place(*view.sheet["landmarks"]["Chin"])[1] for view in views if "Chin" in view.sheet["landmarks"]]
    found = []
    for view in views:
        x0, y0, x1, y1 = view.box
        shot = stage.shoot(view, view.box, FINE, folder / "part.png")
        rgba=shot.reshape(y1 - y0, FINE, x1 - x0, FINE, 4).mean(axis=(1, 3))
        correction=getattr(view,"correction",None)
        if correction is not None:
            from copy import copy
            view=copy(view)
            matches=(rgba[...,3]>=.5)==correction.expected
            view.ignored=view.ignored|(matches&correction.difference)
        model = on_empty(rgba)
        looks.seen(view, model)
        before = looks.earlier(view)
        current=heat_of(view,model)
        previous=heat_of(view,before) if before is not None and before.shape==model.shape else None
        looks.errors[view.name]=previous,current
        bounds=ref_bounds(flow.plan,curves,head,view.name)[1]
        for patch in differing(view,model,float(np.mean(chin)) if chin else None,current):
            boxes=[b for b in (patch["box"],patch["twin"]) if b]
            full=[[x+x0,y+y0,X+x0,Y+y0] for x,y,X,Y in boxes]
            identity=bool(bounds and any(overlapping(box,bounds)>0 for box in full))
            tried=all(touched({"box":box},model,before,view,previous,current) for box in boxes)
            found.append({**patch,"view":view.name,"pixels":full[0],"identity":identity,"tried":tried})
    return found


def tile_for(box, view, seen):
    best = None
    for name, row in seen:
        for place, (own, zoom, tile) in enumerate(row):
            share = overlapping(box, tile) / surface_of(box) if own.name == view else 0
            if share and (best is None or (round(share, 1), zoom) > best[0]):
                best = (round(share, 1), zoom), name, place
    return best and best[1:]


def on_picture(box, tile, corner):
    _, zoom, own = tile
    (x0, y0), (x1, y1) = (np.clip(np.array(p) - own[:2], 0, np.array(own[2:]) - own[:2]) * zoom + corner for p in (box[:2], box[2:]))
    return [int(x0), int(y0), int(x1), int(y1)]


def framed(picture, name, row, places, chosen):
    size = size_for(picture)
    height, width = glyphs("C" * 5, size).shape
    frames, taken, labels = [], [], []
    for number, (patch, place) in enumerate(chosen, 1):
        pairs = [[on_picture(patch["box"], row[place], corner) for corner in places[place]]]
        if patch["twin"]:
            for k, tile in enumerate(row):
                if tile[0].name == patch["view"] and overlapping(patch["twin"], tile[2]) > 0.5 * surface_of(patch["twin"]):
                    pairs.append([on_picture(patch["twin"], tile, corner) for corner in places[k]])
                    break
        taken += [box for pair in pairs for box in pair]
        labels.append(pairs[0][1])
        frames.append({"number": number, "view": patch["view"], "box": patch["box"], "worth": round(patch["worth"], 1), "tried": patch["tried"], "spots": pairs[0],
                       "identity":patch["identity"],"pixels":patch["pixels"],"twin":patch["twin"]})
    for box in taken:
        outline_box(picture, box, LINE)
    for frame, box in zip(frames, labels):
        code = fresh_code()
        x, y = label_spot(picture, box, height, width, taken)
        write_code(picture, code, x, y, size)
        taken.append([x, y, x + width, y + height])
        frame["seal"] = seal(f"{name} {frame['number']}", code)
    return frames, taken


def beside_the_sheet(stage, steps, views, study, folder):
    seen = []
    for name, label, row in layout(views, study["figures"]):
        if any(label != "face" or (view.side != "back" and not view.entry.get("check_only")) for view, *_ in row):
            seen.append((name, row))
    return seen, photographed(stage, [row for _, row in seen], folder) if seen else {}


def on_the_face(objects, steps):
    head, levels = head_marks(objects, steps)
    if not head or not levels:
        return None
    marks = {"levels": levels, "ear_front": float(base_mesh(head)[0][:, 1].mean())}
    return {number for number, obj in enumerate(objects) if obj is head or on_face(base_mesh(obj)[0], marks)}


def parse_args():
    p = argparse.ArgumentParser(description="Set every part of the finished figure beside the same part of the sheet, enlarged, frame what differs, and open a line for each item.")
    p.add_argument("--study", type=Path, required=True, help="Directory written by study_sheet.py")
    p.add_argument("--out", type=Path, required=True, help="New directory")
    p.add_argument("--flat", action="store_true", help="The character keeps flat colors, so nothing will be projected")
    p.add_argument("--collection", help="Optional collection containing every renderable character mesh")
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
    objects, _ = character_objects(bpy.context.scene, args)
    if not objects:
        raise ValueError("No visible mesh in the requested scope")
    reasons = steps.before_look([obj.name for obj in objects]) + bald_head(objects, steps)
    if not painted(objects) and not args.flat:
        reasons.append("Step 12, colors: project the sheet with project_colors.py first, so that you look at the figure the user gets. A character that keeps flat colors takes --flat")
    if reasons:
        raise ValueError(f"Not yet. Compare the parts once the whole figure stands.\n{numbered(reasons)}")
    from stage_check import validate_live
    validate_live(steps,objects,views,"delivery")
    model, looks = fingerprint(bpy.data.filepath), Looks(steps)
    stage = Stage(objects)
    stage.scene.render.use_persistent_data, stage.scene.cycles.samples = True, 4
    args.out.mkdir(parents=True)
    areas = {}

    def keep(name, items, picture, row=(), places=(), chosen=(), wire=False):
        kept, path = looks.unchanged(name, picture, [patch for patch, _ in chosen]), (args.out / name).resolve()
        own = {"items": items, "tried": looks.improved(row), "wire": wire, "kept": kept, "picture": str(path)}
        if kept:
            shutil.copyfile(looks.before[name]["picture"], path)
            areas[name] = {**own, "seal": looks.before[name]["seal"], "frames": looks.before[name]["frames"]}
            return
        frames, taken = framed(picture, name, row, places, chosen)
        areas[name] = {**own, "seal": seal(name, coded(picture, path, taken)), "frames": frames}

    patches = measured(stage, views, looks, args.out, steps)
    seen, shots = beside_the_sheet(stage, steps, views, study, args.out)
    homes = [(patch, tile_for(patch["box"], patch["view"], seen)) for patch in patches]
    if any(not home for _,home in homes):
        raise ValueError("A measured mismatch has no comparison tile. Check the source crop and view coverage")
    for name, row in seen:
        keep(name, steps.items_of(name), *(lambda made: (made[0], row, made[1]))(compared(row, shots)), [(patch, home[1]) for patch, home in homes if home and home[0] == name])
    others = [other for other in read_others(steps.views,steps.study.get("project_root")) if other.turn is not None]
    if others:
        for name, items, picture in angled(stage, others, *head_marks(objects, steps), args.out):
            keep(name, items, picture)
    loose, face = hanging(objects), on_the_face(objects, steps)
    for name, items, picture in wired(objects, views, study["figures"], face, args.out):
        keep(name, items, picture, wire=True)
    looks.save()
    kept = [name for name, area in areas.items() if area["kept"]]
    before = sum(len(area["frames"]) for area in looks.before.values())
    dropped = steps.open_looks(model, areas, looks.file, coverage=mesh_coverage(objects,args.collection))
    count = sum(len(area["frames"]) for area in areas.values())
    print(f"{len(areas)} pictures in {args.out}. Each shows the sheet first and the same area of your model below or beside it. Those that end in -wire show the mesh from two sides, bad quads red")
    print(f"{count} areas are framed in pink, because color or outline differ there by measurement" + (f". At the last look it was {before}" if looks.before else ""))
    if kept:
        print(f"{len(kept)} pictures did not change since you read them, and their lines are kept: {listed(kept, 40)}")
    if dropped:
        print("These lines belonged to frames that were drawn anew. Write the ones that still hold behind the new codes:\n" + "\n".join(f"- {line}" for line in dropped))
    slanted = [view.name for view in views if view.entry.get("perspective")]
    if slanted:
        print(f"Compared with fitted cameras: {', '.join(slanted)}. Hidden surfaces remain unknown")
    if loose:
        print("These parts hang free, nothing touches or surrounds them. Seat each on the part that carries it: " + "; ".join(told(name, row) for name, row in loose.items()))
    print(steps.closing(), flush=True)


if __name__ == "__main__":
    main()
