import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_review import array
from contract import files,parts_of
from workflow import Flow
from geometry_check import fingerprint_mesh
from line_art import contours, draw
from marks import coded
from measure_sheet import write
from overlay import RED, without_ink
from sheet_view import pixels, read_others
from steps import BUNDLED, HEAD, numbered, require, seal

TURNS = 0, 20, 40, 60, 90
LEVELS = "chin", "mouth", "nose", "eye", "brow"
CHEEK = 0.01, 0.06
DENTS = 1.5
BIGGER = 0.03
SKULL = {"eye": (0.39, 0.57), "breadth": (0.60, 0.80), "length": (0.78, 0.95)}
CUT = 0.08
BEHIND = np.linspace(0.25, 0.60, 8)
UP = np.concatenate([np.linspace(0.58, 0.96, 20), 1 - np.geomspace(0.03, 0.001, 8)])
DOWN = np.concatenate([UP[::-1], np.linspace(0.56, 0.22, 18)])
ROUND = 5.0, 0.33
GROUND = 0.36, 0.41, 0.47
FRAME = -0.52, 2.48


class Shape:
    def __init__(self, points, faces):
        self.points, self.faces = np.asarray(points, float), faces
        self.tree = BVHTree.FromPolygons(self.points.tolist(), faces)
        pairs = np.concatenate([np.stack([f, np.roll(f, -1)], axis=1) for f in map(np.asarray, faces)])
        self.edges = np.unique(np.sort(pairs, axis=1), axis=0)

    def cut(self, z):
        a, b = self.points[self.edges[:, 0]], self.points[self.edges[:, 1]]
        over = ((a[:, 2] - z) * (b[:, 2] - z) <= 0) & (a[:, 2] != b[:, 2])
        a, b = a[over], b[over]
        if not len(a):
            raise ValueError(f"The head has no surface at the height {z:.4f}. Check the levels")
        return a + (b - a) * ((z - a[:, 2]) / (b[:, 2] - a[:, 2]))[:, None]

    def outline(self, turn, z):
        a, p = np.radians(turn), self.cut(z)
        return float((np.abs(p[:, 0]) * np.cos(a) - p[:, 1] * np.sin(a)).max())


def cheek_over_socket(shape, levels, turn=40):
    chin, tall = levels["chin"], levels["eye"] - levels["chin"]
    low, high = (np.mean([shape.outline(turn, chin + t * tall) for t in shares]) for shares in ((0.65, 0.70, 0.75), (0.95, 1.0, 1.05)))
    return float(low - high) / tall


def dents(shape, levels, count=28):
    chin, tall = levels["chin"], levels["eye"] - levels["chin"]
    p = shape.points
    face = p[(p[:, 2] > chin + 0.4 * tall) & (p[:, 2] < levels["eye"])]
    axis = float(face[:, 1].min()) + 0.88 * tall
    heights = chin + tall * np.linspace(0.18, 0.74, count)
    grid = np.full((count, count), np.nan)
    for j, a in enumerate(np.radians(np.linspace(18, 66, count))):
        way = np.array([np.sin(a), -np.cos(a), 0])
        for i, z in enumerate(heights):
            hit = shape.tree.ray_cast((np.array([0, axis, z]) + way * 6 * tall).tolist(), (-way).tolist())[0]
            if hit:
                grid[i, j] = np.hypot(hit.x, hit.y - axis)
    bend = (grid[6:] - 2 * grid[3:-3] + grid[:-6]) / (heights[3] - heights[0]) ** 2 * tall
    return float(np.nanpercentile(bend, 95))


def against_drawing(shape, marks):
    chin, eye = marks["levels"]["chin"], marks["levels"]["eye"]
    found = {}
    jaw = np.array(marks["jaw"])
    # A horizontal cut through the chin tip also intersects the throat. Test the tip in
    # the sagittal plane and start the independent left/right jaw cuts above the throat.
    tall=eye-chin
    line=np.array(marks["profile"])
    a,b=shape.points[shape.edges[:,0]],shape.points[shape.edges[:,1]]
    keep=(a[:,0]*b[:,0]<=0)&(a[:,0]!=b[:,0])
    a,b=a[keep],b[keep]
    middle=a+(b-a)*(a[:,0]/(a[:,0]-b[:,0]))[:,None]
    tip=middle[(middle[:,1]<=line[0,0]+.04*tall)&(middle[:,2]<chin+.35*tall)]
    if not len(tip):
        raise ValueError("No central chin near the profile. Check the source scale, jaw and chin mark")
    tip_z=float(tip[:,2].min())
    found["chin_tip"]=[(tip_z-chin,tip_z)]
    for z in np.linspace(chin+.10*tall, min(jaw[-1, 1], eye), 48):
        p = shape.cut(z)
        front = p[p[:, 1] < marks["ear_front"] - 0.15 * (eye - chin)]
        if len(front):
            for sign in (-1,1):
                width=(sign*front[:,0]).max()
                found.setdefault("front", []).append((float(width - np.interp(z, jaw[:, 1], jaw[:, 0])),float(z)))
    for z in np.linspace(chin, min(line[-1, 1], eye), 48):
        found.setdefault("side", []).append((float(np.interp(z, line[:, 1], line[:, 0]) - shape.cut(z)[:, 1].min()), float(z)))
    return {view: max(rows,key=lambda hit:abs(hit[0])) for view, rows in found.items()}


def middle_of(shape, levels):
    low = levels["chin"] + 0.02 * (levels["eye"] - levels["chin"])
    return {"eye": midline(shape, levels["eye"]), "chin": midline(shape, low)}


def midline(shape, z):
    p = shape.cut(z)
    p = p[np.abs(p[:, 0]) <= max(np.abs(p[:, 0]).min(), 0.02 * np.abs(p[:, 0]).max())]
    return p[np.argmin(p[:, 1])]


def middle_line(shape, z):
    p = shape.cut(z)
    near = p[np.abs(p[:, 0]) <= max(np.abs(p[:, 0]).min(), 0.15 * np.abs(p[:, 0]).max())]
    return float(near[:, 1].min()), float(near[:, 1].max())


def widest_half(shape, z):
    return float(np.abs(shape.cut(z)[:, 0]).max())


def skull(shape, levels):
    chin = levels["chin"]
    tall = float(shape.points[:, 2].max()) - chin
    line = lambda shares: np.array([middle_line(shape, chin + s * tall) for s in shares])
    forehead = line(np.linspace(0.55, 0.80, 11))[:, 0].min()
    length = line(np.linspace(0.45, 0.75, 13))[:, 1].max() - forehead
    return {
        "eye": (levels["eye"] - chin) / tall,
        "breadth": 2 * max(widest_half(shape, chin + s * tall) for s in np.linspace(0.66, 0.85, 8)) / tall,
        "length": length / tall,
        "behind": ((line(BEHIND)[:, 1] - forehead) / length).tolist(),
        "frame": [chin, tall, forehead],
    }


def cut_in(mine, theirs):
    short = np.array(theirs["behind"]) - mine["behind"]
    worst = int(np.argmax(short))
    return float(short[worst]), float(BEHIND[worst])


def human():
    data = np.load(BUNDLED / "human-head.npz")
    return Shape(data["points"], data["faces"].astype(int).tolist()), dict(zip(LEVELS, map(float, data["levels"])))


def human_skull():
    shape, levels = human()
    chin, tall, forehead = skull(shape, levels)["frame"]
    line = lambda share, side: [(middle_line(shape, chin + share * tall)[side] - forehead) / tall, share]
    half = [[widest_half(shape, chin + share * tall) / tall, share] for share in UP]
    return [line(share, 0) for share in UP] + [line(share, 1) for share in DOWN], half + [[-wide, share] for wide, share in half[::-1]]


def skull_over(picture, studio, mine):
    chin, tall, forehead = mine["frame"]
    line = [studio.spot(90, (0, forehead + deep * tall, chin + share * tall), len(picture)) for deep, share in human_skull()[0]]
    draw(picture, np.array(line), RED, 2)
    return picture


def snapshot(objects):
    points, faces, start = [], [], 0
    with without_ink(objects) as deps:
        for obj in objects:
            ev = obj.evaluated_get(deps)
            mesh = ev.to_mesh()
            matrix = np.array(ev.matrix_world)
            p = array(mesh.vertices, "co", 3, np.float32).astype(float) @ matrix[:3, :3].T + matrix[:3, 3]
            points.append(p)
            faces += [[start + i for i in f.vertices] for f in mesh.polygons]
            start += len(p)
            ev.to_mesh_clear()
    return np.vstack(points), faces


def base_mesh(obj):
    matrix = np.array(obj.matrix_world)
    points = array(obj.data.vertices, "co", 3, np.float32).astype(float) @ matrix[:3, :3].T + matrix[:3, 3]
    return points, [list(f.vertices) for f in obj.data.polygons]


def moved(points, saved):
    data = np.load(saved)
    before, points = data["points"].astype(float), np.asarray(points, float)
    tree = BVHTree.FromPolygons(before.tolist(), data["faces"].tolist())
    shifts = np.zeros(3), before.mean(axis=0) - points.mean(axis=0)
    return min(max(tree.find_nearest(p)[3] for p in (points + shift).tolist()) for shift in shifts) / float(data["tall"])


def on_face(points, marks):
    levels = marks["levels"]
    tall = levels["eye"] - levels["chin"]
    low, high = points[:, 2].min(), points[:, 2].max()
    return bool(np.median(points[:, 1]) < marks["ear_front"] and low > levels["chin"] - 0.1 * tall and high < levels["brow"] + 0.35 * tall)


def run_round(points, tall):
    out = points[:, 0] * np.sign(points[:, 0].max() + points[:, 0].min() or 1)
    end = points[out > out.max() - 0.15 * np.ptp(out)]
    wide, deep = np.ptp(end[:, 0]), np.ptp(end[:, 1])
    return float(deep) if deep > max(ROUND[0] * wide, ROUND[1] * tall) else 0.0


class Studio:
    def __init__(self, points, faces, levels, size=500, frame=FRAME):
        self.tall = levels["eye"] - levels["chin"]
        self.middle = Vector((0, float(points[:, 1].min()) + 1.05 * self.tall, levels["chin"] + sum(frame) / 2 * self.tall))
        self.wide = (frame[1] - frame[0]) * self.tall
        scene = self.scene = bpy.data.scenes.new("Head check")
        mesh = bpy.data.meshes.new("Head check")
        mesh.from_pydata(points.tolist(), [], faces)
        mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), dtype=bool))
        clay = bpy.data.materials.new("Head clay")
        if clay.node_tree is None:
            clay.use_nodes = True
        shade = clay.node_tree.nodes["Principled BSDF"]
        shade.inputs["Base Color"].default_value = (0.62, 0.55, 0.50, 1)
        shade.inputs["Roughness"].default_value = 0.75
        mesh.materials.append(clay)
        self.link(mesh)
        self.camera = scene.camera = self.link(bpy.data.cameras.new("Head check"))
        self.camera.data.type = "ORTHO"
        self.camera.data.clip_start, self.camera.data.clip_end = 0.1 * self.tall, 60 * self.tall
        self.lamps = [self.link(self.lamp(power * (self.tall / 0.085) ** 2, wide)) for power, wide in ((14, 4.7), (3, 9.4))]
        scene.world = bpy.data.worlds.new("Head check")
        scene.world.color = (0.02, 0.025, 0.03)
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 24
        scene.cycles.use_denoising = False
        scene.cycles.max_bounces = 2
        scene.view_settings.view_transform = "Standard"
        scene.render.film_transparent = True
        scene.render.resolution_percentage = 100
        scene.render.resolution_x = scene.render.resolution_y = size
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"

    def link(self, data):
        obj = bpy.data.objects.new(data.name, data)
        self.scene.collection.objects.link(obj)
        return obj

    def lamp(self, power, wide):
        light = bpy.data.lights.new("Head check", "AREA")
        light.energy, light.size = power, wide * self.tall
        return light

    def shoot(self, turn, path):
        def way(degrees):
            a = np.radians(degrees)
            return Vector((np.sin(a), -np.cos(a), 0))

        off = turn if turn <= 180 else turn - 360
        side, far = (1 if off >= 0 else -1), abs(off)
        around = (far + 55, far - 60) if far < 50 else (far - 50, far + 50)
        for lamp, degrees, up in zip(self.lamps, (side * a for a in around), (0.7, 0.1)):
            lamp.location = self.middle + (way(degrees) + Vector((0, 0, up))) * 13 * self.tall
            lamp.rotation_euler = (self.middle - lamp.location).to_track_quat("-Z", "Y").to_euler()
        self.camera.data.ortho_scale = self.wide
        self.camera.location = self.middle + way(turn) * 20 * self.tall
        self.camera.rotation_euler = (-way(turn)).to_track_quat("-Z", "Y").to_euler()
        self.scene.render.filepath = str(path.absolute())
        if "FINISHED" not in bpy.ops.render.render(scene=self.scene.name, write_still=True):
            raise RuntimeError("Render failed")
        found = pixels(path)
        path.unlink()
        return found

    def spot(self, turn, point, size):
        a = np.radians(turn)
        right = np.array([np.cos(a), np.sin(a), 0])
        across = (np.asarray(point, float) - np.array(self.middle)) @ right
        return size / 2 + across / self.wide * size, size / 2 - (point[2] - self.middle.z) / self.wide * size


def over_ground(rgba):
    return rgba[..., :3] * rgba[..., 3:] + (1 - rgba[..., 3:]) * np.array(GROUND)


def labelled_row(pictures, turns):
    out = []
    for picture, turn in zip(pictures, turns):
        picture = picture.copy()
        write(picture, f"{turn:g}", 12, 12, 5, (1.0, 1.0, 1.0))
        out += [picture, np.full((len(picture), 6, 3), 0.8)]
    return np.concatenate(out[:-1], axis=1)


def laid_over(picture, size, origin, start, factor):
    v, u = np.mgrid[0:size, 0:size] + 0.5
    at = complex(*origin) + factor * ((u + 1j * v) - complex(*start))
    x, y = at.real - 0.5, at.imag - 0.5
    height, width = picture.shape[:2]
    ok = (x > -0.5) & (y > -0.5) & (x < width - 0.5) & (y < height - 0.5)
    x, y = np.clip(x, 0, width - 1), np.clip(y, 0, height - 1)
    i, j = np.minimum(y.astype(int), height - 2), np.minimum(x.astype(int), width - 2)
    t, w = (y - i)[..., None], (x - j)[..., None]
    out = (picture[i, j] * (1 - w) + picture[i, j + 1] * w) * (1 - t) + (picture[i + 1, j] * (1 - w) + picture[i + 1, j + 1] * w) * t
    return np.where(ok[..., None], out, 0.9)


def aligned(other, spots, size):
    drawn = other.picture()
    if not other.anchors or not spots:
        height, width = drawn.shape[:2]
        return laid_over(drawn, size, (width / 2, height / 2), (size / 2, size / 2), max(height, width) / size)
    eye, chin = spots
    factor = (complex(*other.anchors[0]) - complex(*other.anchors[1])) / (complex(*eye) - complex(*chin))
    return laid_over(drawn, size, other.anchors[1], chin, factor)


def beside(other, studio, folder, middle, size):
    drawn = aligned(other, [studio.spot(other.turn, middle[name], size) for name in ("eye", "chin")], size)
    model = studio.shoot(other.turn, folder / "beside.png")
    if other.anchors is None:
        return labelled_row([drawn, over_ground(model)], [other.turn] * 2)
    lined = drawn * 0.75 + 0.25
    for line in contours(np.pad(model[..., 3], 1)):
        if len(line) > size / 4:
            draw(lined, line - 1, RED, 3)
    return labelled_row([drawn, over_ground(model), lined], [other.turn] * 3)


def framed(own, levels):
    return FRAME[0], max(FRAME[1], own["frame"][1] / (levels["eye"] - levels["chin"]) + 0.1)


def picture_of(points, faces, levels, others, folder, middle, own, size=500):
    frame = framed(own, levels)
    mine = Studio(points, faces, levels, size, frame)
    shape, human_levels = human()
    theirs = Studio(shape.points, shape.faces, human_levels, size, frame)
    turned = [[over_ground(studio.shoot(turn, folder / "turn.png")) for turn in TURNS] for studio in (mine, theirs)]
    turned[0][TURNS.index(90)] = skull_over(turned[0][TURNS.index(90)], mine, own)
    rows = [labelled_row(row, TURNS) for row in turned]
    rows += [beside(other, mine, folder, middle, size) for other in others]
    wide = max(row.shape[1] for row in rows)
    parts = []
    for row in rows:
        parts += [np.pad(row, ((0, 0), (0, wide - row.shape[1]), (0, 0)), constant_values=1.0), np.full((6, wide, 3), 0.8)]
    path = folder / "head.png"
    return path, coded(np.concatenate(parts[:-1]), path)


def measured(shape, marks):
    levels = marks["levels"]
    found = {"cheek_over_socket": cheek_over_socket(shape, levels), "dents": dents(shape, levels), "skull": skull(shape, levels)}
    if "jaw" in marks:
        found["bigger"] = against_drawing(shape, marks)
    return found


def skull_problems(mine, theirs):
    out = []
    low, high = SKULL["eye"]
    if mine["eye"] < low:
        out.append(
            f"The eyes sit {mine['eye']:.0%} of the way from the chin to the crown, {low:.0%} is the least: the dome is too tall for a head. "
            "Pass a larger eyes= to Face, 0.44 is the average of a drawn girl, and leave the rest of the height to the hair"
        )
    if mine["eye"] > high:
        out.append(f"The eyes sit {mine['eye']:.0%} of the way from the chin to the crown, {high:.0%} is the most: the dome is too low. Pass a smaller eyes= to Face")
    for name in ("breadth", "length"):
        low, high = SKULL[name]
        if not low <= mine[name] <= high:
            out.append(f"The {name} of the skull is {mine[name]:.0%} of its height, wanted {low:.0%} to {high:.0%}. Pass {name}={theirs[name]:.2f} to Face, the value of a human head")
    short, share = cut_in(mine, theirs)
    if short > CUT:
        chin, tall, _ = mine["frame"]
        out.append(
            f"The back of the head is cut in at z {chin + share * tall:.3f}: it ends {short:.0%} of the length of the skull before a human one, {CUT:.0%} is the most. "
            "The Nape line stops too low or lies too far in front. Run it up to the base of the skull, level with the ear lobe, or take it from proportions.py"
        )
    return out


def problems_of(found, tall, strays=(), theirs=None):
    out = skull_problems(found["skull"], theirs) if theirs else []
    low, high = CHEEK
    if found["cheek_over_socket"] < low:
        out.append(
            f"From 40 degrees the cheek reaches {found['cheek_over_socket']:+.1%} of the way from chin to eye past the eye socket, {low:.0%} is the least. "
            "It looks hollow. Raise 15 and 30 in the row nose, or lower them in the row eye"
        )
    if found["cheek_over_socket"] > high:
        out.append(
            f"From 40 degrees the cheek stands {found['cheek_over_socket']:+.1%} past the eye socket, {high:.0%} is the most. "
            "The lower face is too big. Lower 15 and 30 in the rows nose and mouth"
        )
    if found["dents"] > DENTS:
        out.append(
            f"The cheek has a hollow or a ridge: {found['dents']:.1f}, {DENTS} is the most. "
            "Let every column of the cheek table rise or fall evenly from row to row"
        )
    for view, (much, z) in found.get("bigger", {}).items():
        if abs(much) > BIGGER * tall:
            line = {"front":"Jaw","side":"Profile","chin_tip":"Chin tip"}[view]
            out.append(f"Face offset {much:+.4f} in the {view} view at z {z:.3f}. Check both sides of the {line} line, including the chin tip")
    for name, deep in strays:
        out.append(
            f"{name} runs {deep:.4f} back along the side of the head at its outer end, towards the ear. Its last points lie at the very edge of the face, "
            "where a step outward is a long way back. Take them in until the end stops where the side view draws it"
        )
    return out


def explained(text):
    key,sep,reason=text.partition("=")
    if not sep or not key.isdigit() or int(key)<1 or len(set(reason.lower().split()))<6:
        raise argparse.ArgumentTypeError("Use --explain NUMBER=reference-specific reason for one anatomical proportion")
    return int(key),reason.strip()


def open_problems(problems,explanations):
    accepted=dict(explanations)
    if len(accepted)!=len(explanations) or len(set(accepted.values()))!=len(accepted):
        raise ValueError("Use a separate, specific reason for each anatomical exception")
    for i in accepted:
        if i<1 or i>len(problems) or problems[i-1].startswith("Face offset "):
            raise ValueError(f"Problem {i} cannot be excused. Correct measured jaw, profile and chin errors")
    return [f"{i}. {message}" for i,message in enumerate(problems,1) if i not in accepted]


def parse_args():
    p = argparse.ArgumentParser(description="Set the bald head beside a human head at five angles, measure the cheek and compare the size of the face with the drawing.")
    p.add_argument("--study", type=Path, required=True, help="Directory written by study_sheet.py")
    p.add_argument("--out", type=Path, required=True, help="New directory")
    p.add_argument("--head", help="Object to check. Defaults to the head that head(face) built")
    p.add_argument("--levels", help="CHIN,MOUTH,NOSE,EYE,BROW heights, for a head that was built another way")
    p.add_argument("--explain", type=explained, action="append", default=[], metavar="NUMBER=WHY", help="Explain one stylized anatomical proportion. Drawing offsets must be fixed")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:
        p.error("Open the saved head in a separate background Blender process")
    if args.out.exists() or args.out.is_symlink():
        p.error("--out must be a new directory")
    return args


def find_head(args):
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH" and not obj.hide_render]
    if args.head:
        found = [obj for obj in meshes if obj.name == args.head]
        if not found:
            raise ValueError(f"No mesh is named {args.head!r}. Meshes: {', '.join(obj.name for obj in meshes)}")
    else:
        found = [obj for obj in meshes if "head" in obj]
        if not found:
            raise ValueError("No head built by head(face) is in this file. Name it with --head and give --levels CHIN,MOUTH,NOSE,EYE,BROW")
    marks = json.loads(found[0]["head"]) if "head" in found[0] else {}
    if args.levels:
        heights = [float(v) for v in args.levels.split(",")]
        if len(heights) != 5 or sorted(heights) != heights:
            raise ValueError("--levels takes five rising heights: CHIN,MOUTH,NOSE,EYE,BROW")
        marks = {"levels": dict(zip(LEVELS, heights))}
    if not marks:
        raise ValueError(f"{found[0].name}: give --levels CHIN,MOUTH,NOSE,EYE,BROW")
    return found[0], marks, meshes


def head_marks(objects, steps):
    own = next((obj for obj in objects if "head" in obj), None)
    if own:
        return own, json.loads(own["head"])["levels"]
    last = (steps.notes("head") or [{}])[-1]
    return next((obj for obj in objects if obj.name == last.get("object")), None), last.get("levels")


def bald_head(objects, steps):
    if steps.no_human_head() or steps.before_hair():
        return []
    head, last = head_marks(objects, steps)[0], steps.notes("head")[-1]
    again = "Run head_check.py on this file again, with --head and --levels for a head that head(face) did not build"
    if not head:
        return [f"Step 7, bald head: {last['object']}, the head that was checked, is not in this file. {again}"]
    with without_ink(objects) as deps:
        same=fingerprint_mesh(head,deps)==last["shape"]
    return [] if same else [f"Step 7, bald head: the accepted shape changed. {again}"]


def main():
    args = parse_args()
    steps = require(args.study)
    flow=Flow(steps)
    if flow.plan["profile"]!="human":
        raise ValueError("For nonhuman anatomy use Structure and the measured identity cycle")
    flow.active(parts_of(flow.plan,7)[0])
    head, marks, meshes = find_head(args)
    with without_ink(meshes) as deps:
        shape_stamp=fingerprint_mesh(head,deps)
    points, faces = snapshot([head])
    shape = Shape(points, faces)
    levels = marks["levels"]
    tall = levels["eye"] - levels["chin"]
    found, theirs = measured(shape, marks), measured(human()[0], {"levels": human()[1]})
    marks.setdefault("ear_front", float(points[:, 1].mean()))
    placed = [(obj, snapshot([obj])[0]) for obj in meshes if obj is not head]
    drawn = [(obj, p) for obj, p in placed if on_face(p, marks)]
    parts = [head] + [obj for obj, _ in drawn]
    strays = [(obj.name, deep) for obj, p in drawn if (deep := run_round(p, tall))]
    args.out.mkdir(parents=True)
    others = [other for other in read_others(steps.views,steps.study.get("project_root")) if other.turn is not None]
    path, code = picture_of(*snapshot(parts), levels, others, args.out, middle_of(shape, levels), found["skull"])
    own, own_human = found["skull"], theirs["skull"]
    shares = ", ".join(f"{name} {own[name]:.0%} (human {own_human[name]:.0%}, wanted {low:.0%} to {high:.0%})" for name, (low, high) in SKULL.items())
    print(f"Skull, in shares of chin to crown: {shares}. Drawn heads average eye 44%, breadth 70%, length 86%")
    print(f"Back of the head: {max(cut_in(own, own_human)[0], 0):.0%} of its length short of a human one above the neck, wanted at most {CUT:.0%}")
    print(f"Cheek past the eye socket from 40 degrees: {found['cheek_over_socket']:+.1%} of chin to eye, human {theirs['cheek_over_socket']:+.1%}, wanted {CHEEK[0]:.0%} to {CHEEK[1]:.0%}")
    print(f"Hollows and ridges on the cheek: {found['dents']:.1f}, human {theirs['dents']:.1f}, wanted at most {DENTS}")
    for view, (much, z) in found.get("bigger", {}).items():
        print(f"Against the drawing, {view}: largest signed offset {much:+.4f}, at z {z:.3f}")
    print(f"Open {path}. Top row: your head at {', '.join(map(str, TURNS))} degrees. Second row: a human head at the same angles. The red line at 90 degrees is a human skull of the height of yours")
    if others:
        print("Below: every other picture you were given beside the head at its angle, with the outline of the head in red where eye and chin are marked")
    problems = problems_of(found, tall, strays, theirs["skull"])
    unresolved=open_problems(problems,args.explain)
    if unresolved:
        print("NOT YET. Correct these issues. For one stylized anatomical departure use --explain NUMBER=WHY.\n"+"\n".join(unresolved),flush=True)
        sys.exit(1)
    saved = args.out / "head.npz"
    base, quads = base_mesh(head)
    np.savez_compressed(saved, points=base.astype(np.float32), faces=np.array(quads, dtype=np.int32), tall=tall)
    steps.note(head=str(saved.resolve()), picture=str(path.resolve()), seal=seal("head", code), object=head.name, levels=levels, explained=[{"issue":problems[i-1],"reason":why} for i,why in args.explain],
               key=flow.model_key(),shape=shape_stamp,files=files([saved,path,bpy.data.filepath]))
    again = steps.open_head()
    print(f"HEAD MEASURED. Now compare the rows with your own eyes: under {HEAD} in {steps.items} write the code that stands somewhere in the picture and a line for 20, 40 and 60 degrees")
    if again:
        print("Your lines from the last check are kept there. Correct each one that no longer holds")
    print(f"Show the user {path} and write what they say behind `user:`")
    steps.write_progress()
    print(steps.where(), flush=True)


if __name__ == "__main__":
    main()
