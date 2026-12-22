import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_review import array, select_objects, suppress_modifiers

EXAMPLES = 6
COUNTS = (3, 4, 5)


def frame_range(text):
    parts = text.split(":")
    if not 1 <= len(parts) <= 3:
        raise argparse.ArgumentTypeError("Expected FRAME, FIRST:LAST or FIRST:LAST:STEP")
    first, last, step = (*map(int, parts), *(int(parts[0]), 1)[len(parts) - 1 :])
    if step < 1 or first > last:
        raise argparse.ArgumentTypeError("Expected FIRST <= LAST and a positive STEP")
    return range(first, last + 1, step)


def parse_args():
    p = argparse.ArgumentParser(description="Compare a light mesh with its detailed source while the joints bend.")
    p.add_argument("--high", required=True, help="Collection holding the detailed mesh")
    p.add_argument("--low", required=True, help="Collection holding the light mesh")
    p.add_argument("--joints", type=Path, help="JSON of limbs to bend on meshes without a rig")
    p.add_argument("--frames", type=frame_range, action="append", default=[], help="Compare the animated meshes at these frames")
    p.add_argument("--out", type=Path, required=True, help="New directory")
    p.add_argument("--include")
    p.add_argument("--exclude")
    p.add_argument("--exclude-modifier")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:
        p.error("Open a .blend in a separate background Blender process")
    if bool(args.joints) == bool(args.frames):
        p.error("Give --joints for unrigged meshes or --frames for animated ones")
    if args.out.exists() or args.out.is_symlink():
        p.error("--out must be a new directory")
    return args


def read_joints(path):
    with path.open(encoding="utf-8") as fp:
        joints = json.load(fp)
    if not isinstance(joints, list) or not joints:
        raise ValueError("--joints holds a list with at least one joint")
    for joint in joints:
        extra = set(joint) - {"name", "from", "at", "to", "axis", "degrees", "zone", "parts"}
        if extra or not {"name", "from", "at", "to", "axis", "degrees"} <= set(joint):
            raise ValueError(f"A joint needs name, from, at, to, axis and degrees, check {joint}")
        for key in ("from", "at", "to", "axis"):
            joint[key] = np.array(joint[key], dtype=float)
            if joint[key].shape != (3,) or not np.isfinite(joint[key]).all():
                raise ValueError(f"{joint['name']}: {key} expects XYZ")
        if np.linalg.norm(joint["axis"]) < 1e-9 or min(np.linalg.norm(joint["at"] - joint[k]) for k in ("from", "to")) < 1e-9:
            raise ValueError(f"{joint['name']}: the axis or a segment has no length")
        joint["axis"] /= np.linalg.norm(joint["axis"])
    return joints


def surface(objects, names=None):
    deps = bpy.context.evaluated_depsgraph_get()
    points, triangles, owner, count = [], [], [], 0
    for obj in objects:
        if names and obj.name.removeprefix("LOW ") not in names:
            continue
        evaluated = obj.evaluated_get(deps)
        mesh = evaluated.to_mesh()
        mesh.calc_loop_triangles()
        matrix = np.array(evaluated.matrix_world)
        points.append(array(mesh.vertices, "co", 3, np.float32) @ matrix[:3, :3].T + matrix[:3, 3])
        triangles.append(array(mesh.loop_triangles, "vertices", 3, np.int32) + count)
        owner += [obj.name] * len(points[-1])
        count += len(points[-1])
        evaluated.to_mesh_clear()
    if not points:
        raise ValueError(f"No visible mesh for {names}")
    return np.concatenate(points), np.concatenate(triangles), owner


def smooth(x):
    t = np.clip(x, 0, 1)
    return t * t * (3 - 2 * t)


class Hinge:
    def __init__(self, joint, high, triangles):
        self.at, self.axis, self.angle = joint["at"], joint["axis"], np.radians(joint["degrees"])
        before, after = self.at - joint["from"], joint["to"] - self.at
        self.reach = np.linalg.norm(before), np.linalg.norm(after)
        self.before, self.after = before / self.reach[0], after / self.reach[1]
        self.along = self.before + self.after
        self.along /= np.linalg.norm(self.along)
        tree = BVHTree.FromPolygons(high.tolist(), triangles.tolist(), all_triangles=True)
        first = np.cross(self.along, [0.0, 0, 1] if abs(self.along[2]) < 0.9 else [1.0, 0, 0])
        first /= np.linalg.norm(first)
        self.around = first, np.cross(self.along, first)
        far = max(self.reach)
        self.tree, self.far = tree, far
        girth = [self.shoot(0.0, angle, far) for angle in np.linspace(0, 2 * np.pi, 24, endpoint=False)]
        girth = [np.linalg.norm(p - self.at) for p in girth if p is not None]
        if len(girth) < 12:
            raise ValueError(f"{joint['name']}: the detailed mesh does not surround the joint at {self.at.tolist()}")
        self.radius = float(np.median(girth))
        self.half = float(joint.get("zone", 2.4 * self.radius)) / 2
        self.limit = min(*self.reach, 6 * self.radius)

    def direction(self, angle):
        return self.around[0] * np.cos(angle) + self.around[1] * np.sin(angle)

    def shoot(self, station, angle, far):
        ray = self.direction(angle)
        hit, *_ = self.tree.ray_cast(Vector(self.at + self.along * station), Vector(ray), far)
        return None if hit is None else np.array(hit)

    def station(self, points):
        return (points - self.at) @ self.along

    def near(self, points, triangles):
        s, r = self.station(points), points - self.at
        side = np.where(s[:, None] > 0, self.after, self.before)
        close = np.linalg.norm(r - (r * side).sum(axis=1)[:, None] * side, axis=1) <= 2 * self.radius
        corners = s[triangles]
        return close[triangles].all(axis=1) & (corners.max(axis=1) >= -self.limit) & (corners.min(axis=1) <= self.limit)

    def bend(self, points, part=1.0):
        weight = smooth((self.station(points) + self.half) / (2 * self.half))[:, None]
        r = points - self.at
        angle = self.angle * part
        turned = r * np.cos(angle) + np.cross(self.axis, r) * np.sin(angle) + self.axis * (r @ self.axis)[:, None] * (1 - np.cos(angle))
        return self.at + r * (1 - weight) + turned * weight

    def strips(self):
        stations = np.linspace(-2.2 * self.half, 2.2 * self.half, 89)
        stations = stations[np.abs(stations) < 0.95 * min(self.reach)]
        lines = []
        for angle in np.linspace(0, 2 * np.pi, 16, endpoint=False):
            hits = [self.shoot(s, angle, 2 * self.radius) for s in stations]
            if all(h is not None for h in hits):
                line = np.array(hits)
                lines.append((stations, line, self.bend(line)))
        return lines


def strip_error(lines, rings):
    worst = 0.0
    for stations, rest, bent in lines:
        knots = np.concatenate([[stations[0]], rings, [stations[-1]]])
        flat = np.stack([np.interp(knots, stations, bent[:, i]) for i in range(3)], axis=1)
        a, step = flat[:-1], np.diff(flat, axis=0)
        t = np.clip(((bent[:, None] - a) * step).sum(axis=2) / np.maximum((step * step).sum(axis=1), 1e-18), 0, 1)
        gap = np.linalg.norm(bent[:, None] - a - t[..., None] * step, axis=2).min(axis=1)
        worst = max(worst, float(gap.max()))
    return worst


def advice(hinge):
    lines = hinge.strips()
    if len(lines) < 8:
        return None
    found = {}
    for count in COUNTS:
        options = []
        for scale in np.arange(0.5, 1.65, 0.1):
            rings = np.linspace(-1, 1, count) * hinge.half * scale
            if rings[-1] < lines[0][0][-1]:
                options.append((strip_error(lines, rings), rings))
        error, rings = min(options, key=lambda o: o[0])
        found[str(count)] = {"offsets": rings.round(4).tolist(), "zone": round(float(rings[-1] - rings[0]), 4), "expected_error": round(error, 5)}
    return found


def rings_found(stations, reach, gap):
    s = np.sort(stations[np.abs(stations) <= reach])
    if not len(s):
        return []
    groups = np.split(s, np.flatnonzero(np.diff(s) > gap) + 1)
    return [round(float(g.mean()), 4) for g in groups]


def gaps(points, other):
    tree = BVHTree.FromPolygons(other[0].tolist(), other[1].tolist(), all_triangles=True)
    return np.array([tree.find_nearest(Vector(p))[3] for p in points.tolist()])


def dense(points, triangles, used):
    a, b, c = points[triangles[used]].transpose(1, 0, 2)
    return np.concatenate([a, b, c, (a + b) / 2, (b + c) / 2, (c + a) / 2, (a + b + c) / 3])


def compare(low, high, low_used, high_used, rest_low, rest_high):
    first = gaps(dense(low[0], low[1], low_used), high)
    second = gaps(dense(high[0], high[1], high_used), low)
    where = np.concatenate([dense(rest_low[0], low[1], low_used), dense(rest_high[0], high[1], high_used)])
    error = np.concatenate([first, second])
    order, spots = np.argsort(-error), []
    for i in order:
        if all(np.linalg.norm(where[i] - where[j]) > 0.03 * np.ptp(rest_high[0], axis=0).max() for j in spots):
            spots.append(i)
        if len(spots) == EXAMPLES or error[i] <= 0:
            break
    return {
        "max": round(float(error.max()), 5),
        "p95": round(float(np.percentile(error, 95)), 5),
        "worst": [{"rest_position": where[i].round(4).tolist(), "gap": round(float(error[i]), 5)} for i in spots],
    }


def thin(used, limit=6000):
    ids = np.flatnonzero(used)
    return ids if len(ids) <= limit else ids[np.linspace(0, len(ids) - 1, limit).astype(int)]


def bend_joints(joints, high_objects, low_objects):
    rows = []
    for joint in joints:
        names = set(joint["parts"]) if joint.get("parts") else None
        high, low = surface(high_objects, names)[:2], surface(low_objects, names)[:2]
        hinge = Hinge(joint, *high)
        used = [hinge.near(*m) for m in (low, high)]
        if not all(u.any() for u in used):
            raise ValueError(f"{joint['name']}: a mesh has no face near the joint")
        ids = [thin(u) for u in used]
        row = {"name": joint["name"], "degrees": joint["degrees"], "limb_radius": round(hinge.radius, 4), "zone": round(2 * hinge.half, 4)}
        row["straight"] = compare(low, high, *ids, low, high)["max"]
        for label, part in (("half", 0.5), ("full", 1.0)):
            moved = [(hinge.bend(m[0], part), m[1]) for m in (low, high)]
            row[label] = compare(*moved, *ids, low, high)
        near = np.unique(low[1][used[0]])
        row["rings_now"] = rings_found(hinge.station(low[0][near]), 1.6 * hinge.half, 0.08 * hinge.half)
        row["rings_advised"] = advice(hinge)
        rows.append(row)
    return rows


def play_frames(frames, scene, high_objects, low_objects):
    rows, rest = [], None
    for frame in sorted({f for r in frames for f in r}):
        scene.frame_set(frame)
        high, low = surface(high_objects), surface(low_objects)
        if rest is None:
            rest = low[:2], high[:2]
        ids = [thin(np.ones(len(m[1]), dtype=bool)) for m in (low, high)]
        rows.append({"frame": frame, **compare(low[:2], high[:2], *ids, *rest)})
    return rows


def main():
    args = parse_args()
    scene = bpy.context.scene
    groups = []
    for collection in (args.high, args.low):
        scope = argparse.Namespace(frame=None, include=args.include, exclude=args.exclude, collection=collection)
        objects, _ = select_objects(scene, scope)
        if not objects:
            raise ValueError(f"No visible mesh in collection {collection}")
        groups.append(objects)
    if args.exclude_modifier:
        suppress_modifiers([obj for objects in groups for obj in objects], args.exclude_modifier)
    if args.joints:
        report = {"joints": bend_joints(read_joints(args.joints), *groups)}
    else:
        report = {"frames": play_frames(args.frames, scene, *groups)}
    args.out.mkdir(parents=True)
    with (args.out / "report.json").open("x", encoding="utf-8") as fp:
        json.dump(report, fp, indent=2, allow_nan=False, ensure_ascii=False)
        fp.write("\n")
    for row in report.get("joints", []):
        brief = {k: row[k] for k in ("name", "straight", "rings_now", "rings_advised")}
        print(json.dumps({**brief, "half": row["half"]["max"], "full": row["full"]["max"]}, ensure_ascii=False))
    for row in report.get("frames", []):
        print(json.dumps({k: row[k] for k in ("frame", "max", "p95")}))


if __name__ == "__main__":
    main()
