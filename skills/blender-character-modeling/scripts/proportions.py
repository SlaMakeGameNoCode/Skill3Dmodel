import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from head_check import human_skull
from sheet_view import open_study
from trace_sheet import enlarge

EYES = {"woman": 0.44, "man": 0.47}
SIDE = {
    "Ear": [
        [0.571, 0.362], [0.581, 0.412], [0.570, 0.456], [0.542, 0.489], [0.505, 0.500], [0.470, 0.482], [0.449, 0.440], [0.444, 0.390],
        [0.449, 0.335], [0.452, 0.285], [0.456, 0.262], [0.470, 0.250], [0.495, 0.254], [0.520, 0.277], [0.547, 0.316],
    ],
    "Jawline": [[0.240, 0.042], [0.287, 0.066], [0.328, 0.088], [0.364, 0.116], [0.400, 0.156], [0.434, 0.206], [0.458, 0.255]],
    "Throat": [[0.150, 0.010], [0.220, 0.026], [0.297, 0.045], [0.338, 0.030], [0.364, -0.004], [0.382, -0.033], [0.405, -0.074], [0.419, -0.114], [0.450, -0.180]],
    "Nape": [[0.770, -0.080], [0.735, 0.000], [0.713, 0.049], [0.694, 0.090], [0.680, 0.130], [0.670, 0.170], [0.670, 0.210]],
    "Hairline": [
        [0.030, 0.800], [0.110, 0.797], [0.185, 0.779], [0.258, 0.738], [0.298, 0.698], [0.335, 0.617], [0.363, 0.495], [0.391, 0.385],
        [0.440, 0.440], [0.500, 0.300], [0.525, 0.264], [0.571, 0.223], [0.610, 0.200], [0.668, 0.185],
    ],
}
FRONT = {
    "Ear front": [[0.312, 0.268], [0.338, 0.306], [0.356, 0.340], [0.371, 0.375], [0.382, 0.420], [0.379, 0.460], [0.366, 0.490], [0.345, 0.500]],
    "Neck": [[0.150, -0.130], [0.144, -0.080], [0.143, 0.000], [0.143, 0.090]],
}
CLOSED = {"Ear", "Trunk"}
MARKS = {"knee": 0.303, "crotch": 0.556, "waist": 0.766, "shoulder": 0.925}
TRUNK = {
    "woman": [
        [0.558, 0.113, -0.056, 0.044], [0.600, 0.108, -0.060, 0.062], [0.660, 0.097, -0.079, 0.053], [0.710, 0.085, -0.081, 0.032], [0.766, 0.070, -0.071, 0.020],
        [0.811, 0.075, -0.070, 0.028], [0.845, 0.085, -0.086, 0.037], [0.900, 0.092, -0.064, 0.048], [0.930, 0.100, -0.049, 0.043], [0.948, 0.080, -0.041, 0.038], [0.980, 0.037, -0.046, 0.015],
    ],
    "man": [
        [0.578, 0.096, -0.051, 0.036], [0.620, 0.092, -0.062, 0.052], [0.680, 0.085, -0.072, 0.051], [0.725, 0.077, -0.079, 0.029], [0.766, 0.075, -0.082, 0.024],
        [0.811, 0.083, -0.079, 0.034], [0.850, 0.093, -0.079, 0.043], [0.900, 0.097, -0.062, 0.048], [0.932, 0.104, -0.052, 0.046], [0.950, 0.085, -0.046, 0.042], [0.980, 0.045, -0.046, 0.022],
    ],
}
LEG = {
    "woman": [[0.051, 0.017, -0.021, 0.029], [0.110, 0.019, -0.015, 0.032], [0.206, 0.032, -0.021, 0.044], [0.303, 0.031, -0.040, 0.030], [0.420, 0.040, -0.059, 0.029], [0.544, 0.054, -0.066, 0.039]],
    "man": [[0.049, 0.017, -0.021, 0.027], [0.110, 0.018, -0.012, 0.030], [0.212, 0.030, -0.019, 0.041], [0.320, 0.030, -0.041, 0.028], [0.440, 0.036, -0.049, 0.028], [0.564, 0.046, -0.057, 0.032]],
}
HIP = {"woman": 0.057, "man": 0.050}
HAIR = 0.05, 0.08
FACE = 0.33
BREADTH = 0.70
TALLEST = 0.40


def pair(text):
    y, z = map(float, text.split(","))
    return y, z


def pinned(text):
    name, _, z = text.partition("=")
    if name not in MARKS or not z:
        raise argparse.ArgumentTypeError(f"Expected NAME=Z with one of {', '.join(MARKS)}")
    return name, float(z)


def parse_args():
    p = argparse.ArgumentParser(description="Lay an average drawn skull and body over the sheet, for what hair and clothes hide, and write the lines as curves.")
    p.add_argument("--study", type=Path, required=True, help="Directory written by study_sheet.py")
    p.add_argument("--out", type=Path, required=True, help="New directory")
    p.add_argument("--chin", type=pair, required=True, metavar="Y,Z", help="Tip of the chin in the side view, as --chin=Y,Z")
    p.add_argument("--eye", type=float, required=True, metavar="Z", help="Height of the middle of the open eye")
    p.add_argument("--forehead", type=float, required=True, metavar="Y", help="Front of the forehead in the side view, or the bridge of the nose when the fringe hides it")
    p.add_argument("--cheek", type=float, default=0, metavar="X", help="Half width of the face at the height of the eyes in the front view. A wide face widens the skull and moves the ears out")
    p.add_argument("--figure", choices=sorted(TRUNK), default="woman")
    p.add_argument("--eyes", type=float, help="Height of the eye as a share of chin to crown. Defaults to 0.44 for a woman and 0.47 for a man")
    p.add_argument("--at", type=pinned, action="append", default=[], metavar="NAME=Z", help=f"Height of a mark the sheet shows: {', '.join(MARKS)}")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    args.eyes = args.eyes or EYES[args.figure]
    if not bpy.app.background:
        p.error("Run in a background Blender process")
    if args.out.exists() or args.out.is_symlink():
        p.error("--out must be a new directory")
    if not 0.2 < args.eyes < 0.7:
        p.error("--eyes is a share of chin to crown, such as 0.44")
    if not args.chin[1] < args.eye:
        p.error("The eye lies above the chin")
    return args


def head_curves(chin, eye, forehead, eyes, cheek):
    y, z = chin
    tall = (eye - z) / eyes
    wide = max(1.0, cheek / (FACE * tall))
    side, front = human_skull()
    placed = lambda points: [[forehead + d * tall, z + h * tall] for d, h in points]
    curves = {name: placed(points) for name, points in SIDE.items()}
    curves["Throat"] = [[y, z]] + [p for p in curves["Throat"] if p[0] > y + 0.03 * tall]
    seen = {name: [[w * tall * (1 if name == "Neck" else wide), z + h * tall] for w, h in points] for name, points in {"Skull": front, **FRONT}.items()}
    return tall, wide, {"y": {"Skull": placed(side), **curves}, "x": seen}


def body_rows(figure, chin, marks):
    names = sorted(marks, key=MARKS.get)
    heights = [marks[name] for name in names]
    if sorted(heights) != heights or not all(0 < h < chin for h in heights):
        raise ValueError(f"--at: the marks rise from the ground to the chin in the order {', '.join(MARKS)}")
    level = lambda share: float(np.interp(share, [0, *(MARKS[name] for name in names), 1], [0, *heights, chin]))
    hip = HIP[figure]
    scaled = lambda rows: [[round(level(z), 4), *(round(v * chin, 4) for v in rest)] for z, *rest in rows]
    return scaled(TRUNK[figure]), scaled([[z, hip - w, hip + w, *deep] for z, w, *deep in LEG[figure]])


def body_curves(trunk, leg):
    outline = lambda rows, k: [[row[k], row[0]] for row in rows]
    front = [[w, z] for z, w, *_ in trunk]
    return {
        "x": {
            "Trunk": front + [[-w, z] for w, z in front[::-1]],
            **{f"Leg {side}": [[s * x, z] for x, z in outline(leg, 1) + outline(leg, 2)[::-1]] for side, s in (("left", 1), ("right", -1))},
        },
        "y": {"Trunk": outline(trunk, 2) + outline(trunk, 3)[::-1], "Leg": outline(leg, 3) + outline(leg, 4)[::-1]},
    }


def rounded(points):
    return [[round(float(a), 5), round(float(b), 5)] for a, b in points]


def drawn(lines):
    return {name: {"points": [*points, points[0]] if name in CLOSED else points} for name, points in lines.items()}


def frame(lines, spare):
    points = np.array([p for line in lines.values() for p in line])
    low, high = points.min(axis=0) - spare, points.max(axis=0) + spare
    return low[0], high[0], low[1], high[1]


def top_of_hair(view, tall):
    wide = (view.mask & ~view.ignored).sum(axis=1) * view.unit
    return float(view.place(0, np.flatnonzero(wide > 0.3 * tall)[0] + view.box[1])[1]) + 0.02 * tall


def main():
    args = parse_args()
    views = open_study(args.study)[0]
    chosen = {}
    for view in views:
        if view.side != "back" and not view.entry.get("perspective") and (view.axis not in chosen or chosen[view.axis].entry.get("check_only")):
            chosen[view.axis] = view
    if set(chosen) != {"x", "y"}:
        raise ValueError("The estimate needs one front and one side view in the study")
    tall, wide, head = head_curves(args.chin, args.eye, args.forehead, args.eyes, args.cheek)
    crown = args.chin[1] + tall
    trunk, leg = body_rows(args.figure, args.chin[1], dict(args.at))
    body = body_curves(trunk, leg)
    args.out.mkdir(parents=True)
    hidden = {}
    for axis, view in chosen.items():
        for part, lines, spare in (("head", head[axis], 0.25 * tall), ("body", body[axis], 0.4 * tall)):
            enlarge(view, drawn(lines), frame(lines, spare), None, args.out / f"{part}-{view.name}.png")
            print(f"{part}-{view.name}.png: " + ", ".join(f"{number} {name}" for number, name in enumerate(lines, 1)))
        hidden[view.name] = {
            name: {"points": rounded(points), "snap": "none", **({"closed": True} if name in CLOSED else {}), **({"mirror": True} if axis == "x" else {})}
            for name, points in head[axis].items() if name != "Skull"
        }
    (args.out / "hidden.json").write_text(json.dumps(hidden, indent=1) + "\n", encoding="utf-8")
    top = top_of_hair(chosen["x"], tall)
    thick = (top - crown) / tall
    print(f"Skull: {tall:.4f} from the chin to the crown at z {crown:.4f}. The figure is {crown / tall:.1f} heads tall")
    print(f"Hair stands {top - crown:.4f} over the skull, {thick:.0%} of its height. {HAIR[0]:.0%} to {HAIR[1]:.0%} is the average")
    if thick < 0.02:
        print("The drawn hair leaves no room for this skull. The eyes sit higher than average: pass a larger --eyes, such as 0.48")
    elif thick > 0.2 and args.eyes > TALLEST:
        print(f"The hair is thick because the eyes sit low. Leave it to the hair, or lower --eyes to {TALLEST:.2f} at the least. A taller dome no longer looks like a head")
    print(f"Pass eyes={args.eyes:g}, breadth={BREADTH * wide:.2f} to Face. Copy the lines your picture hides from {args.out / 'hidden.json'} into the curves of the face")
    print(f"Trunk for tube(), as [z, half width, front y, back y]:\n{json.dumps(trunk)}")
    print(f"Left leg for tube(), as [z, inner x, outer x, front y, back y]:\n{json.dumps(leg)}")
    print("Open the pictures. Where the sheet shows a waist, a crotch or a knee at another height, pin it with --at waist=Z and run again")


if __name__ == "__main__":
    main()
