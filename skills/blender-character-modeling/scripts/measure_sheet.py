import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from line_art import enlarged
from sheet_view import add_options, check_options, save_picture, view_of
from steps import Steps,seal
from workflow import reasons

FONT = {
    "0": (7, 5, 5, 5, 7),
    "1": (2, 6, 2, 2, 7),
    "2": (7, 1, 7, 4, 7),
    "3": (7, 1, 7, 1, 7),
    "4": (5, 5, 7, 1, 1),
    "5": (7, 4, 7, 1, 7),
    "6": (7, 4, 7, 5, 7),
    "7": (7, 1, 2, 2, 2),
    "8": (7, 5, 7, 5, 7),
    "9": (7, 5, 7, 1, 7),
    "-": (0, 0, 7, 0, 0),
    ".": (0, 0, 0, 0, 2),
}
JUMP = 0.3


def stops(text):
    parts = text.split(":")
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("Expected FIRST:LAST:STEP in pixels")
    first, last, step = map(int, parts)
    if step < 1 or first > last or first < 0:
        raise argparse.ArgumentTypeError("Expected FIRST <= LAST and a positive STEP")
    return range(first, last + 1, step)


def parse_args():
    p = argparse.ArgumentParser(description="Measure the figure on one reference view, row by row.")
    p.add_argument("--out", type=Path, required=True, help="New directory")
    add_options(p)
    p.add_argument("--rows", type=stops, action="append", default=[], metavar="FIRST:LAST:STEP")
    p.add_argument("--columns", type=stops, action="append", default=[], metavar="FIRST:LAST:STEP")
    p.add_argument("--along", type=float, nargs=5, metavar=("X0", "Y0", "X1", "Y1", "STEP"), help="Measure across a slanted limb")
    p.add_argument("--grid", type=float, metavar="STEP", help="Draw the view enlarged under a grid of Blender units")
    p.add_argument("--split", type=float, help="Also cut a run where the color changes by this much, 0 to 1")
    p.add_argument("--trace", nargs=2, action="append", default=[], metavar=("NAME", "AT"), help="Follow one run from the first line")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    if not bpy.app.background:
        p.error("Run in a background Blender process")
    if sum(map(bool, (args.rows, args.columns, args.along, args.grid))) != 1:
        p.error("Give one of --rows, --columns, --along and --grid")
    if args.grid is not None and not args.grid > 0:
        p.error("--grid must be positive")
    if args.split is not None and not 0 < args.split < 1:
        p.error("--split must lie between 0 and 1")
    if args.trace and not all(at.lstrip("-").replace(".", "", 1).isdigit() for _, at in args.trace):
        p.error("--trace takes a name and a pixel position")
    check_options(p, args)
    return args


def runs_of(line):
    f = np.concatenate([[0.0], line, [0.0]]) - 0.5
    change = np.flatnonzero((f[:-1] > 0) != (f[1:] > 0))
    edges = change + f[change] / (f[change] - f[change + 1]) - 0.5
    return np.clip(edges, 0, len(line)).reshape(-1, 2).tolist()


def color_runs(colors, start, end, limit, thin):
    cuts = [start]
    first = int(round(start))
    for i in range(first + 1, int(round(end))):
        if np.linalg.norm(colors[i] - colors[first:i].mean(axis=0)) > limit:
            cuts.append(i)
            first = i
    pieces = [[a, b] for a, b in zip(cuts, cuts[1:] + [end])]
    kept = []
    pending = None
    for piece in pieces:
        if piece[1] - piece[0] <= thin and len(pieces) > 1:
            pending = [pending[0] if pending else piece[0], piece[1]]
            continue
        if pending:
            middle = (pending[0] + pending[1]) / 2 if kept else pending[0]
            if kept:
                kept[-1][1] = middle
            piece[0] = middle
            pending = None
        kept.append(piece)
    if pending:
        if not kept:
            return [[start, end]]
        kept[-1][1] = pending[1]
    return kept


def hexadecimal(color):
    return "#" + "".join(f"{int(round(float(c) * 255)):02x}" for c in np.clip(color, 0, 1))


def measure(mask, colors, split, thin):
    found = []
    for start, end in runs_of(mask):
        pieces = [[start, end]] if split is None else color_runs(colors, start, end, split, thin)
        for a, b in pieces:
            inside = colors[int(np.floor(a)) : max(int(np.ceil(b)), int(np.floor(a)) + 1)]
            found.append((float(a), float(b), hexadecimal(np.median(inside, axis=0))))
    return found


def follow(lines, at):
    rows, jumps, last = [], [], None
    for line in lines:
        choice = None
        for low, high, start, end in line["spans"]:
            shared = min(high, last[1]) - max(low, last[0]) if last else 0.5 - max(low - at, at - high, 0)
            if shared > 0 and (choice is None or shared > choice[0]):
                choice = shared, low, high, start, end
        if choice is None:
            if last:
                break
            continue
        _, low, high, start, end = choice
        if last and abs((high - low) / (last[1] - last[0]) - 1) > JUMP:
            jumps.append(line["station"])
        rows.append([line["station"], start, end])
        last = low, high
    return rows, jumps


def write(paint, text, x, y, size, color):
    for k, char in enumerate(text):
        for i, bits in enumerate(FONT[char]):
            for j in range(3):
                if bits >> (2 - j) & 1:
                    a, b = y + i * size, x + (k * 4 + j) * size
                    paint[max(a, 0) : max(a + size, 0), max(b, 0) : max(b + size, 0)] = color


def picture(view, lines, path, save=save_picture):
    height, width = view.mask.shape
    zoom = int(np.clip(round(1500 / max(height, width)), 1, 8))
    left = 60
    paint = np.ones((height * zoom, width * zoom + left, 3), dtype=np.float32)
    base = view.picture[..., :3] * 0.6 + 0.4
    base[~view.mask] = 0.5 + base[~view.mask] / 2
    paint[:, left:] = base.repeat(zoom, axis=0).repeat(zoom, axis=1)
    blue, red = (0.1, 0.35, 0.85), (0.85, 0.12, 0.1)
    shown = -100
    for line in lines:
        for start, end in line["ends"]:
            path_x = np.linspace(start[0], end[0], 400) * zoom + left
            path_y = np.linspace(start[1], end[1], 400) * zoom
            paint[path_y.astype(int).clip(0, len(paint) - 1), path_x.astype(int).clip(0, paint.shape[1] - 1)] = blue
            for x, y in (start, end):
                a, b = int(y * zoom), int(x * zoom) + left
                paint[max(a - 4, 0) : a + 5, max(b - 1, 0) : b + 1] = red
        if line["label"] is not None and line["ends"]:
            y = int(line["label"][1] * zoom) - 5
            if abs(y - shown) >= 13:
                write(paint, str(line["label"][0]), 4, y, 2, (0.1, 0.1, 0.1))
                shown = y
    save(paint, path)


def grid_lines(paint, view, step, zoom, corner):
    if step / view.unit * zoom < 12:
        raise ValueError("The grid is finer than the picture. Use a larger step or a smaller area")
    x0, y0 = corner
    height, width = paint.shape[0] / zoom, paint.shape[1] / zoom
    digits = max(0, int(np.ceil(-np.log10(step) - 1e-9)))
    every = int(np.ceil(4 * (digits + 4) * 2 / (step / view.unit * zoom)))
    corners = [view.to_world(x, y) for x, y in ((x0, y0 + height), (x0 + width, y0))]
    for key, tint in ((view.axis, (0.85, 0.12, 0.1)), ("z", (0.1, 0.25, 0.85))):
        low, high = sorted(c[key] for c in corners)
        for count in range(int(np.ceil(low / step)), int(np.floor(high / step)) + 1):
            across, up = view.to_pixel(count * step, count * step)
            at = int(((up - y0) if key == "z" else (across - x0)) * zoom)
            line = paint[at : at + 1] if key == "z" else paint[:, at : at + 1]
            line[:] = line * (0.3 if count == 0 else 0.7) + np.array(tint) * (0.7 if count == 0 else 0.3)
            if key == "z":
                write(paint, f"{count * step:.{digits}f}", 3, at + 3, 2, tint)
            elif count % every == 0:
                write(paint, f"{count * step:.{digits}f}", at + 3, 3, 2, tint)


def grid(view, step, path):
    height, width = view.mask.shape
    zoom = int(np.clip(round(1500 / max(height, width)), 1, 12))
    paint = np.clip(enlarged(view.picture[..., :3], zoom), 0, 1)
    grid_lines(paint, view, step, zoom, view.box[:2])
    save_picture(paint, path)


def straight(view, args):
    x0, y0, x1, y1 = view.box
    mask, color = np.where(view.ignored, 0, view.field), view.picture[..., :3]
    padded = np.pad(color, ((1, 1), (0, 0), (0, 0)), mode="edge")
    soft = (padded[:-2] + padded[1:-1] + padded[2:]) / 3
    thin = max(2, round((view.sheet["ground_y"] - view.sheet["top_y"]) * 0.003))
    lines = []
    if args.rows:
        for y in sorted({y for stop in args.rows for y in stop if y0 <= y < y1}):
            spans, ends = [], []
            for a, b, tint in measure(mask[y - y0], soft[y - y0], args.split, thin):
                edges = sorted(view.to_world(x + x0, y + 0.5)[view.axis] for x in (a, b))
                spans.append((a + x0, b + x0, *edges, tint))
                ends.append(((a, y - y0 + 0.5), (b, y - y0 + 0.5)))
            lines.append({"at": y, "station": view.to_world(0, y + 0.5)["z"], "found": spans, "ends": ends, "label": (y, y - y0)})
        return lines, "row", "z", view.axis
    turned = np.pad(color, ((0, 0), (1, 1), (0, 0)), mode="edge")
    soft = (turned[:, :-2] + turned[:, 1:-1] + turned[:, 2:]) / 3
    for x in sorted({x for stop in args.columns for x in stop if x0 <= x < x1}):
        spans, ends = [], []
        for a, b, tint in measure(mask[:, x - x0], soft[:, x - x0], args.split, thin):
            edges = sorted(view.to_world(x + 0.5, y + y0)["z"] for y in (a, b))
            spans.append((a + y0, b + y0, *edges, tint))
            ends.append(((x - x0 + 0.5, a), (x - x0 + 0.5, b)))
        lines.append({"at": x, "station": view.to_world(x + 0.5, 0)[view.axis], "found": spans, "ends": ends, "label": None})
    return lines, "column", view.axis, "z"


def slanted(view, args):
    x0, y0, x1, y1 = view.box
    ax, ay, bx, by, step = args.along
    start = np.array([ax, ay])
    length = np.hypot(bx - ax, by - ay)
    if length < 2 or not 0 < step <= length:
        raise ValueError("--along needs two distant points and a step within their distance")
    forward = np.array([bx - ax, by - ay]) / length
    right = np.array([-forward[1], forward[0]]) * view.sign
    mask, color = np.where(view.ignored, 0, view.field), view.picture[..., :3]
    height, width = mask.shape
    reach = np.arange(-min(width, height) / 2, min(width, height) / 2, 0.5)
    thin = max(4, 2 * round((view.sheet["ground_y"] - view.sheet["top_y"]) * 0.003))
    lines = []
    for travelled in np.arange(0, length + 1e-6, step):
        spot = start + forward * travelled + right * reach[:, None] - [x0, y0]
        cell = np.floor(spot).astype(int)
        inside = ((cell >= 0) & (cell < [width, height])).all(axis=1)
        column, row = cell.clip(0, [width - 1, height - 1]).T
        spans, ends = [], []
        for a, b, tint in measure(mask[row, column] * inside, color[row, column], args.split, thin):
            low, high = (reach[0] + 0.5 * a, reach[0] + 0.5 * b)
            spans.append((low, high, round(low * view.unit, 4), round(high * view.unit, 4), tint))
            ends.append(tuple(tuple(start + forward * travelled + right * e - [x0, y0]) for e in (low, high)))
        at = round(float(travelled), 2)
        lines.append({"at": at, "station": round(at * view.unit, 4), "found": spans, "ends": ends, "label": None})
    return lines, "pixels_along", "distance", "offset"


def main():
    args = parse_args()
    if args.study and args.rows:
        steps=Steps(args.study)
        steps.new_run(args.out)
        if waiting:=reasons(steps,"3"):
            raise ValueError(waiting[0])
    view = view_of(args)
    if args.grid:
        args.out.mkdir(parents=True)
        grid(view, args.grid, args.out / "grid.png")
        print(json.dumps({"grid": str(args.out / "grid.png"), "step": args.grid, "across": view.axis, "up": "z"}))
        return
    lines, line_name, station_name, across_name = slanted(view, args) if args.along else straight(view, args)
    if not any(line["found"] for line in lines):
        raise ValueError("No line crosses the figure. Check the crop, the lines and the background tolerance")
    for line in lines:
        line["spans"] = [f[:4] for f in line["found"]]
    traces = {}
    for name, at in args.trace:
        rows, jumps = follow(lines, float(at))
        if not rows:
            raise ValueError(f"--trace {name}: no run at {at} on any line")
        traces[name] = {"table": sorted(rows), "check": jumps}
    report = {
        "view": args.view,
        "pixels_per_unit": round(1 / view.unit, 3),
        "table_columns": [station_name, across_name + " low", across_name + " high"],
        "traces": traces,
        "lines": [
            {
                line_name: line["at"],
                station_name: line["station"],
                "runs": [{"px": [round(a, 1), round(b, 1)], across_name: [low, high], "color": c} for a, b, low, high, c in line["found"]],
            }
            for line in lines
        ],
    }
    args.out.mkdir(parents=True)
    seals={}
    def capture(picture,path):
        from marks import coded
        seals[path.name]=seal(f"{args.out.name} {path.name}",coded(picture,path))
    picture(view,lines,args.out/"lines.png",capture if args.study and args.rows else save_picture)
    with (args.out / "lines.json").open("x", encoding="utf-8") as fp:
        json.dump(report, fp, indent=1, allow_nan=False, ensure_ascii=False)
        fp.write("\n")
    for line in report["lines"]:
        runs = " | ".join(f"{r[across_name][0]:.4f} {r[across_name][1]:.4f} {r['color']}" for r in line["runs"])
        print(f"{line_name} {line[line_name]} {station_name} {line[station_name]:.4f} | {runs}")
    for name, trace in traces.items():
        print(json.dumps({name: trace["table"], "check": trace["check"]}))
    if args.study and args.rows:
        steps.record_run(args.out,seals,[args.out/"lines.json"],review=False,rows=[[stop.start,stop.stop-1,stop.step] for stop in args.rows],
                         sampled=sorted({line["at"] for line in lines if line["found"]}),view=args.view,source=steps.study["sources"][args.view])
        print(steps.closing())


if __name__ == "__main__":
    main()
