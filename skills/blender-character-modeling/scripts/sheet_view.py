import argparse
import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_review import VIEWS
from line_art import area, color_edges, contours, difference, enlarged, labelled, outer_pixels, tidy, widest
from reference_stage import read_sheet

SIDES = ("front", "back", "side_pos_x", "side_neg_x")
VIEW_KEYS = {"name", "view", "sheet", "image", "crop", "ignore", "solid", "gaps", "shadow", "guide_rows", "tolerance", "mask", "check_only", "perspective", "turn", "camera", "origin"}
OTHER_KEYS = {"name", "view", "image", "crop", "turn", "eye", "chin"}
SHADOW = {"depth": 0.045, "dark": 0.55, "tint": 0.035}
UNSURE = {"wide": 0.02, "off": 0.012}


def span(text):
    first, _, last = text.partition(":")
    pair = int(first), int(last or first)
    if not 0 < pair[0] <= pair[1]:
        raise argparse.ArgumentTypeError("Expected FIRST:LAST pixel rows")
    return pair


def add_options(p):
    p.add_argument("--study", type=Path, help="Directory written by study_sheet.py. It carries every option below except --view")
    p.add_argument("--view", required=True, help=f"Name of a view of the study, or without --study one of {', '.join(SIDES)}")
    p.add_argument("--sheet", type=Path, help="View JSON used for the reference stage")
    p.add_argument("--image", type=Path, help="Reference image on a plain or transparent background")
    p.add_argument("--height", type=float, default=1.0, help="Blender units between top_y and ground_y")
    p.add_argument("--crop", type=int, nargs=4, metavar=("X0", "Y0", "X1", "Y1"), help="Pixels holding this view")
    p.add_argument("--ignore", type=int, nargs=4, action="append", default=[], metavar=("X0", "Y0", "X1", "Y1"))
    p.add_argument(
        "--solid", type=int, nargs=4, action="append", default=[], metavar=("X0", "Y0", "X1", "Y1"),
        help="Pixels inside the figure that share the background color, such as a white shirt",
    )
    p.add_argument("--gap", type=int, nargs=2, action="append", default=[], metavar=("X", "Y"), help="Pixel of background that the figure closes in, such as between the legs")
    p.add_argument("--keep-shadow", action="store_true", help="Count soft gray at the ground as part of the figure, for pale shoes without an outline")
    p.add_argument("--guide-rows", type=span, action="append", default=[], metavar="FIRST:LAST")
    p.add_argument("--mask", action="store_true", help="The image is a finished mask, white on black")
    p.add_argument("--tolerance", type=float, default=0.07, help="Color distance from the background, 0 to 1")


def check_options(p, args):
    if args.study and (args.sheet or args.image):
        p.error("Give --study, or --sheet and --image")
    if not args.study and not (args.sheet and args.image and args.view in SIDES):
        p.error(f"Give --study, or --sheet, --image and a --view out of {', '.join(SIDES)}")
    if not args.height > 0 or not 0 < args.tolerance < 1:
        p.error("--height must be positive and --tolerance between 0 and 1")
    if args.out.exists() or args.out.is_symlink():
        p.error("--out must be a new directory")


def pixels(path):
    image = bpy.data.images.load(str(path.resolve()), check_existing=False)
    width, height = image.size
    if not width or not height:
        raise ValueError(f"Could not read {path}")
    data = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(data)
    bpy.data.images.remove(image)
    return data.reshape(height, width, 4)[::-1]


def save_picture(rgb, path, alpha=None):
    height, width = rgb.shape[:2]
    data = np.ones((height, width, 4), dtype=np.float32)
    data[..., :3] = rgb
    if alpha is not None:
        data[..., 3] = alpha
    image = bpy.data.images.new(path.stem, width=width, height=height, alpha=alpha is not None, is_data=True)
    image.pixels.foreach_set(data[::-1].ravel())
    image.filepath_raw = str(path.absolute())
    image.file_format = "PNG"
    image.save()
    bpy.data.images.remove(image)


def spread(mask, combine, outside=0):
    padded = np.pad(mask, 1, constant_values=outside)
    out = mask.copy()
    for y in range(3):
        for x in range(3):
            combine(out, padded[y : y + mask.shape[0], x : x + mask.shape[1]], out=out)
    return out


def figure_field(rgba, finished, tolerance):
    if finished:
        return rgba[..., 0].astype(float), None
    if rgba[..., 3].min() < 0.5:
        return rgba[..., 3].astype(float), None
    height, width = rgba.shape[:2]
    y, x = np.mgrid[0:1:height * 1j, 0:1:width * 1j]
    basis = np.stack([np.ones_like(x), x, y, x * x, y * y, x * y], axis=-1).reshape(-1, 6)
    color = rgba[..., :3].reshape(-1, 3).astype(np.float64)
    rim = np.ones((height, width), dtype=bool)
    rim[4:-4, 4:-4] = False
    near = np.linalg.norm(color - np.median(color[rim.ravel()], axis=0), axis=1) < tolerance * 2
    background = (basis @ np.linalg.lstsq(basis[near], color[near], rcond=None)[0]).reshape(height, width, 3)
    gap = difference(rgba, background)
    given = gap > tolerance
    mask = spread(spread(given, np.logical_and), np.logical_or)
    for _ in range(3):
        mask = spread(mask, np.logical_or) & given
    core = spread(spread(mask, np.logical_and, 1), np.logical_and, 1)
    edge = np.where(mask, gap, np.minimum(gap, 0.98 * tolerance)) / np.maximum(widest(np.where(mask, gap, 0), 2), 2 * tolerance)
    return np.where(core, 1.0, edge), background


def on_floor(rgba, background, field, first):
    color = rgba[..., :3]
    share = (color * background).sum(axis=2) / (background**2).sum(axis=2)
    soft = (share > SHADOW["dark"]) & (share < 1) & (difference(color, background * share[..., None]) < SHADOW["tint"])
    soft[: max(first, 0)] = False
    return outer_pixels((field < 0.5) | soft) & soft & (field >= 0.5)


def closed_in(field):
    low = field < 0.5
    return np.where(low & ~outer_pixels(low), labelled(low), -1)


def middle(area):
    runs = [(int(b - a), int(a), y) for y in np.flatnonzero(area.any(axis=1)).tolist() for a, b in np.flatnonzero(np.diff(np.pad(area[y].astype(int), 1))).reshape(-1, 2)]
    widest_runs = [run for run in runs if run[0] == max(runs)[0]]
    count, start, y = widest_runs[len(widest_runs) // 2]
    return start + count // 2, y


def frame_of(frame):
    if set(frame) - {"axis_x", "top_y", "ground_y", "landmarks"} or not {"axis_x", "top_y", "ground_y"} <= set(frame):
        raise ValueError(f"A view needs axis_x, top_y and ground_y, and may add landmarks as [x, y] pixels. Check {frame}")
    if not frame["top_y"] < frame["ground_y"]:
        raise ValueError("top_y lies above ground_y")
    return {"landmarks": {}, **frame}


def level_marks(views, limit=0.006):
    heights = {}
    for view in views:
        for name, (_, y) in view.sheet["landmarks"].items():
            heights.setdefault(name, []).append((view.name, view.place(0, y)[1]))
    shared = {name: found for name, found in heights.items() if len({view for view, _ in found}) > 1}
    for name, found in shared.items():
        low, high = min(z for _, z in found), max(z for _, z in found)
        if high - low > limit * views[0].height:
            raise ValueError(
                f"{name} sits at " + ", ".join(f"{z:.3f} in {view}" for view, z in found) + ". The views do not share one scale: "
                "correct top_y and ground_y until every shared landmark agrees"
            )
    return {name: round(max(z for _, z in found) - min(z for _, z in found), 4) for name, found in shared.items()}


class Other:
    def __init__(self, entry, folder):
        if set(entry) - OTHER_KEYS or not {"name", "image"} <= set(entry):
            raise ValueError(f"Check this picture: {entry}. It needs name and image, and may add {', '.join(sorted(OTHER_KEYS - {'name', 'image', 'view'}))}")
        self.name, self.image, self.crop, self.turn = entry["name"], folder / entry["image"], entry.get("crop"), entry.get("turn")
        if ("eye" in entry) != ("chin" in entry) or ("eye" in entry and self.turn is None):
            raise ValueError(f"{self.name}: eye and chin are pixels [x, y] and go together with turn")
        if self.turn is not None and not 0 <= self.turn < 360:
            raise ValueError(f"{self.name}: turn runs from 0 to 360 degrees. 45 shows the front left of the character, whose nose points to screen left")
        x0, y0 = (self.crop or (0, 0))[:2]
        self.anchors = [(entry[key][0] - x0, entry[key][1] - y0) for key in ("eye", "chin")] if "eye" in entry else None
        if self.anchors and self.anchors[0][1] >= self.anchors[1][1]:
            raise ValueError(f"{self.name}: the eye lies above the chin")

    def picture(self):
        rgba = pixels(self.image)
        height, width = rgba.shape[:2]
        x0, y0, x1, y1 = self.crop or (0, 0, width, height)
        if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
            raise ValueError(f"{self.name}: crop must lie within {width}x{height}")
        rgba = rgba[y0:y1, x0:x1]
        return rgba[..., :3] * rgba[..., 3:] + (1 - rgba[..., 3:])


def entries_of(path,original=None):
    from evidence_paths import view_paths
    with path.open(encoding="utf-8") as fp:
        entries = json.load(fp)
    if not isinstance(entries, list) or not entries:
        raise ValueError(f"{path.name} holds a list with at least one view")
    return [view_paths(row,original,path.parent.resolve()) for row in entries]


def read_others(path,original=None):
    others = [Other(entry, path.parent) for entry in entries_of(path,original) if entry.get("view") == "other"]
    if len({other.name for other in others}) < len(others):
        raise ValueError("Two pictures share a name. Give each its own name")
    return others


def read_views(path, height, extra=(),original=None):
    entries = [entry for entry in entries_of(path,original) if entry.get("view") != "other"]
    if not entries:
        raise ValueError(f"{path.name} holds no front or side view")
    known = VIEW_KEYS | set(extra)
    views = []
    for entry in entries:
        if set(entry) - known or entry.get("view") not in SIDES or not {"sheet", "image"} <= set(entry):
            raise ValueError(f"Check this view: {entry}. Known keys: {sorted(known)}, sides: {SIDES}")
        if entry.get("origin","original")!="original":
            raise ValueError("Only original sources are measurement views. Put generated guides in other views and label estimates inferred")
        if "turn" in entry and not (entry.get("perspective") and 0 <= entry["turn"] < 360):
            raise ValueError(f"{entry.get('name', entry['view'])}: turn, from 0 to 360 degrees, goes with \"perspective\": true. 45 shows the front left of the character, whose nose points to screen left")
        options = argparse.Namespace(
            view=entry["view"],
            sheet=frame_of(entry["sheet"]) if isinstance(entry["sheet"], dict) else path.parent / entry["sheet"],
            image=path.parent / entry["image"],
            height=height,
            crop=entry.get("crop"),
            ignore=entry.get("ignore", []),
            solid=entry.get("solid", []),
            gap=entry.get("gaps", []),
            keep_shadow=not entry.get("shadow", True),
            guide_rows=entry.get("guide_rows", []),
            mask=False,
            tolerance=entry.get("tolerance", 0.07),
        )
        view = SheetView(options)
        if "mask" in entry:
            options.image, options.mask = path.parent / entry["mask"], True
            finished = SheetView(options)
            view.field, view.mask, view.unsure, view.shadow_px = finished.field, finished.mask, [], 0
        view.source = path.parent / entry["image"]
        view.name = entry.get("name", entry["view"])
        view.entry = entry
        views.append(view)
    if len({view.name for view in views}) < len(views):
        raise ValueError("Two views share a name. Give each its own name")
    for axis in {view.axis for view in views}:
        if all(view.entry.get("check_only") for view in views if view.axis == axis):
            raise ValueError("check_only suits a view that repeats another one. Outline at least one view of each direction in full")
    return views


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def open_study(folder):
    path = folder / "study.json"
    if not path.is_file():
        raise ValueError(f"{folder} holds no study. Run study_sheet.py on the views first")
    with path.open(encoding="utf-8") as fp:
        study = json.load(fp)
    source = folder / study["views_file"]
    if study.get("sources"):
        from contract import source_keys
        now=source_keys(source,pixels_only="calibration" in study,original=study.get("project_root"))
        changed=[n for n in set(now)|set(study["sources"]) if now.get(n)!=study["sources"].get(n)]
        if changed:
            raise ValueError(f"Re-study the changed source views {sorted(changed)}")
    elif fingerprint(source) != study["views_sha256"]:
        raise ValueError(f"{source.name} changed after the study. Run study_sheet.py again")
    views = read_views(source, study["height"],original=study.get("project_root"))
    with (folder / "lines.json").open(encoding="utf-8") as fp:
        drawn = json.load(fp)
    for view in views:
        view.drawn = [(kind, np.array(points)) for kind, points in drawn[view.name]]
    if study.get("comparison") and (folder/"plan.json").is_file():
        from contract import load
        from source_agreement import activate
        from steps import Steps
        plan=load(folder/"plan.json")
        if plan.get("primary_views"):
            activate(views,load(folder/study["comparison"]),plan,Steps(folder).approved)
    return views, study


def view_of(args):
    if not args.study:
        return SheetView(args)
    views = {view.name: view for view in open_study(args.study)[0]}
    if args.view not in views:
        raise ValueError(f"The study has no view named {args.view!r}. Views: {sorted(views)}")
    return views[args.view]


class SheetView:
    def __init__(self, args):
        picture = pixels(args.image)
        height, width = picture.shape[:2]
        self.sheet = {"image_size": [width, height], **args.sheet} if isinstance(args.sheet, dict) else read_sheet(args.sheet)
        if [width, height] != self.sheet["image_size"]:
            raise ValueError(f"Image is {width}x{height}, the sheet says {self.sheet['image_size']}")
        self.box = x0, y0, x1, y1 = args.crop or (0, 0, width, height)
        if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
            raise ValueError("--crop must lie within the image")
        self.name = self.side = args.view
        self.height = args.height
        self.unit = args.height / (self.sheet["ground_y"] - self.sheet["top_y"])
        self.toward = Vector(VIEWS[args.view])
        self.right = Vector((0, 0, 1)).cross(self.toward)
        self.axis = "x" if self.right.x else "y"
        self.sign = self.right.x or self.right.y
        self.picture = picture[y0:y1, x0:x1]
        self.field, background = figure_field(self.picture, args.mask, args.tolerance)
        for first, last in args.guide_rows:
            top, bottom = first - 1 - y0, last + 1 - y0
            if top < 0 or bottom >= len(self.field):
                raise ValueError("--guide-rows must leave one clean row on each side inside the crop")
            self.field[top + 1 : bottom] = np.minimum(self.field[top], self.field[bottom])
        self.ignored = np.zeros(self.field.shape, dtype=bool)
        self.drawn, self.unsure, self.shadow_px = None, [], 0
        if background is not None and not args.keep_shadow:
            first = round(self.sheet["ground_y"] - SHADOW["depth"] * (self.sheet["ground_y"] - self.sheet["top_y"])) - y0
            shadow = on_floor(self.picture, background, self.field, first)
            self.field[shadow], self.shadow_px = 0, int(shadow.sum())
        for target, boxes in ((self.field, args.solid), (self.ignored, args.ignore)):
            for a, b, c, d in boxes:
                target[max(b - y0, 0) : max(d - y0, 0), max(a - x0, 0) : max(c - x0, 0)] = True
        if background is not None:
            self.close(args.gap, background)
        self.mask = self.field >= 0.5

    def close(self, gaps, background):
        x0, y0 = self.box[:2]
        areas = closed_in(self.field)
        height, width = areas.shape
        for x, y in gaps:
            if not (0 <= x - x0 < width and 0 <= y - y0 < height) or self.field[y - y0, x - x0] >= 0.5:
                raise ValueError(f"{self.name}: the gap [{x}, {y}] lies on the figure or outside the crop. Give a pixel of the background you see through it")
            if areas[y - y0, x - x0] >= 0:
                areas[areas == areas[y - y0, x - x0]] = -1
        off = difference(self.picture, background)
        same = max(UNSURE["off"], 2 * float(np.percentile(off[outer_pixels(self.field < 0.5)], 90)))
        self.field[areas >= 0] = 1
        least = (UNSURE["wide"] * (self.sheet["ground_y"] - self.sheet["top_y"])) ** 2
        for name, count in zip(*np.unique(areas[(areas >= 0) & ~self.ignored], return_counts=True)):
            area = areas == name
            core = spread(area, np.logical_and)
            if count > least and core.any() and np.median(off[core]) < same:
                x, y = middle(area)
                self.unsure.append(([x + x0, y + y0], int(count)))

    def place(self, u, v):
        return (u - self.sheet["axis_x"]) * self.unit, (self.sheet["ground_y"] - v) * self.unit

    def to_world(self, u, v):
        across, up = self.place(u, v)
        return {self.axis: round(float(across * self.sign), 4), "z": round(float(up), 4)}

    def exact(self, u, v):
        across, up = self.place(u, v)
        return across * self.sign, up

    def to_pixel(self, across, up):
        return across * self.sign / self.unit + self.sheet["axis_x"], self.sheet["ground_y"] - up / self.unit

    def kept(self, points, zoom=1):
        y, x = (np.clip((points[:, i] / zoom).astype(int), 0, n - 1) for i, n in ((1, self.ignored.shape[0]), (0, self.ignored.shape[1])))
        return ~self.ignored[y, x]

    def drawing(self):
        if self.drawn is None:
            zoom = int(np.clip(round(1000 / max(self.field.shape)), 3, 8))
            speck = (0.004 * (self.sheet["ground_y"] - self.sheet["top_y"])) ** 2
            outer = [p - 1 for p in contours(np.pad(self.field, 1)) if abs(area(p)) > speck]
            inside = enlarged(self.field, zoom) > 0.5
            for _ in range(zoom // 2):
                inside = spread(inside, np.logical_or)
            large = enlarged(self.picture[..., :3], zoom)
            edges = color_edges(large, 0.55 * zoom, 0.02 / zoom, 0.05 / zoom, 3 * zoom, inside)
            lines = [("outline", p) for p in outer] + [("detail", tidy(p, 2.0) / zoom) for p in edges]
            self.drawn = [(kind, p) for kind, p in lines if self.kept(p).any()]
        return self.drawn
