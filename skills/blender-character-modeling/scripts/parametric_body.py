import argparse
import hashlib
import json
import math
import sys
from functools import cached_property
from pathlib import Path

import numpy as np

NOTICE = (
    "Built with GNM Body 4.0 (https://github.com/google/GNM), Copyright 2026 Google LLC, "
    "licensed under the Apache License, Version 2.0. parametric_body.py rewrites the numpy forward pass "
    "of commit 69a73d4 and adds JSON input, a T pose, joint scaling, part cuts and Blender output. "
    "License text: references/parametric-body/GNM-LICENSE.txt"
)
WEIGHTS_SHA256 = "262c7a3ff1a3b28926b3b251324a58c465eace7a8d1950c9da28f41db3556353"
REGIONS = ("skel", "body", "face", "teeth", "hand", "eyes")
SPEC_KEYS = {*REGIONS, "pose", "joint_scale", "symmetric", "height"}
SIDES = {"left_": ".L", "right_": ".R"}
CUT_EDGES = {
    "head": (20090, 20092),
    "arm": (146, 1391),
    "hand": (120, 1210),
    "leg": (4002, 4019),
    "foot": (4304, 5937),
}
INNER_PARTS = {
    "left_eye": "Eye.L",
    "right_eye": "Eye.R",
    "upper_teeth_and_gums": "Teeth upper",
    "lower_teeth_and_gums": "Teeth lower",
    "tongue": "Tongue",
}
UV_TILES = {
    ("left_eye", "eye_interiors"): 1,
    ("left_eye", "eye_exteriors"): 2,
    ("right_eye", "eye_interiors"): 3,
    ("right_eye", "eye_exteriors"): 4,
    ("upper_teeth_and_gums",): 5,
    ("lower_teeth_and_gums",): 5,
    ("tongue",): 6,
}
CLAVICLE_SHARE = 0.15
BONE_TIPS = {
    "hips": "spine_1",
    "spine_3": "neck",
    "left_hand": "left_hand_middle_1",
    "right_hand": "right_hand_middle_1",
}


def rotation_matrices(vectors):
    r = np.asarray(vectors, dtype=np.float64)
    angle = np.linalg.norm(r, axis=-1)
    x, y, z = np.moveaxis(r / np.where(angle > 0, angle, 1.0)[..., None], -1, 0)
    o = np.zeros_like(x)
    k = np.stack([o, -z, y, z, o, -x, -y, x, o], axis=-1).reshape(*r.shape, 3)
    s, c = np.sin(angle)[..., None, None], np.cos(angle)[..., None, None]
    return np.eye(3) + s * k + (1 - c) * (k @ k)


def twist_angles(vectors, axes):
    half = np.linalg.norm(vectors, axis=-1) / 2
    along = np.sinc(half / np.pi) / 2 * np.sum(vectors * axes, axis=-1)
    return 2 * np.arctan2(along, np.cos(half))


def rotation_between(source, target):
    a, b = source / np.linalg.norm(source), target / np.linalg.norm(target)
    cross = np.cross(a, b)
    sine = np.linalg.norm(cross)
    return cross / sine * np.arctan2(sine, a @ b) if sine > 1e-12 else np.zeros(3)


def quad_normals(vertices, quads):
    p = vertices[quads]
    return np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1])


def matches(table, key, prefix=""):
    found = [n for n in (prefix + key, *(prefix + side + key for side in SIDES)) if n in table]
    if not found:
        valid = sorted({n.removeprefix(prefix) for n in table if n.startswith(prefix)})
        raise ValueError(f"Unknown name {key!r}. Valid names: {', '.join(valid)}")
    return found


def number(value, label):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{label} needs a finite number, got {value!r}")
    return float(value)


class ParametricBody:
    def __init__(self, path):
        file = np.load(path, allow_pickle=False)
        rig = "deformation_rig/"
        self.joint_names = [str(n) for n in file["joint_names"]]
        self.joint_index = {n: i for i, n in enumerate(self.joint_names)}
        self.identity_index = {str(n): i for i, n in enumerate(file["identity_names"])}
        self.group_index = {str(n): i for i, n in enumerate(file["vertex_group_names"])}
        self.groups = file["vertex_groups"]
        self.parents = file["joint_parent_indices"]
        self.template = file["template_vertex_positions"].astype(np.float64)
        self.template_joints = file["template_joint_positions"].astype(np.float64)
        self.frames = file["bone_aligned_template_joint_orientations"].astype(np.float64)
        self.vertex_basis = file["vertex_identity_basis"]
        self.joint_basis = file["joint_identity_basis"].astype(np.float64)
        self.mirror = file["mirror_indices"]
        self.quads = file["quads"]
        self.quad_uvs = file["quad_uvs"]
        self.weights = file["skinning_weights"]
        self.rig_weights = file[rig + "skinning_weights"].T.astype(np.float64)
        self.rig_control = file[rig + "control_joint_indices"]
        self.rig_driver = file[rig + "twist_driver_indices"]
        self.rig_fraction = file[rig + "twist_fractions"].astype(np.float64)

    def group(self, name):
        return self.groups[self.group_index[name]] > 1e-4

    def faces_in(self, name):
        return np.flatnonzero(self.group(name)[self.quads].all(axis=1))

    @cached_property
    def corners(self):
        out = {}
        faces = self.faces_in("skin")
        for face, q in zip(faces.tolist(), self.quads[faces].tolist()):
            for i in range(4):
                out[q[i], q[(i + 1) % 4]] = face, q[(i + 2) % 4]
        return out

    def identity(self, spec):
        out = np.zeros(len(self.identity_index))
        for region in REGIONS:
            for key, value in spec.get(region, {}).items():
                for name in matches(self.identity_index, key, region + "_"):
                    out[self.identity_index[name]] = number(value, f"{region}.{key}")
        return out

    def rest(self, spec):
        values = self.identity(spec)
        used = np.flatnonzero(values)
        vertices = self.template + np.tensordot(values[used], self.vertex_basis[used].astype(np.float64), 1)
        joints = self.template_joints + np.tensordot(values, self.joint_basis, 1)
        if spec.get("symmetric", True):
            flip = np.array([-1.0, 1.0, 1.0])
            other = {"left_": "right_", "right_": "left_"}
            swap = [
                self.joint_index[next((other[s] + n.removeprefix(s) for s in SIDES if n.startswith(s)), n)]
                for n in self.joint_names
            ]
            vertices = (vertices + vertices[self.mirror] * flip) / 2
            joints = (joints + joints[swap] * flip) / 2
        return vertices, joints

    def t_pose(self, joints):
        world = np.zeros_like(joints)
        for side, x in (("left_", 1.0), ("right_", -1.0)):
            target = np.array([x, 0.0, 0.0])
            clavicle = self.joint_index[side + "shoulder"]
            chain = [self.joint_index[side + n] for n in ("arm", "elbow", "hand", "hand_middle_1")]
            world[clavicle] = CLAVICLE_SHARE * rotation_between(joints[chain[1]] - joints[chain[0]], target)
            turn = rotation_matrices(world[clavicle])
            for joint, child in zip(chain, chain[1:]):
                world[joint] = rotation_between(joints[child] - joints[joint], turn.T @ target)
                turn = turn @ rotation_matrices(world[joint])
        return np.einsum("jnm,jn->jm", self.frames, world)

    def pose(self, spec, joints):
        wanted = spec.get("pose", "A")
        wanted = {"preset": wanted} if isinstance(wanted, str) else dict(wanted)
        preset = wanted.pop("preset", "A")
        if preset not in ("A", "T"):
            raise ValueError(f"Unknown pose preset {preset!r}. Use 'A' or 'T'")
        out = self.t_pose(joints) if preset == "T" else np.zeros_like(joints)
        for key, angles in wanted.items():
            if not isinstance(angles, list) or len(angles) != 3:
                raise ValueError(f"pose.{key} expects [x, y, z] in degrees")
            for name in matches(self.joint_index, key):
                out[self.joint_index[name]] = np.radians([number(a, f"pose.{key}") for a in angles])
        return out

    def sizes(self, spec):
        out = np.ones(len(self.joint_names))
        for key, value in spec.get("joint_scale", {}).items():
            for name in matches(self.joint_index, key):
                out[self.joint_index[name]] = number(value, f"joint_scale.{key}")
        return out

    def forward(self, vertices, joints, rotations, sizes):
        world = np.einsum("jmn,jn->jm", self.frames, rotations)
        turn = rotation_matrices(world) * sizes[:, None, None]
        place = joints.copy()
        for j in range(1, len(joints)):
            p = self.parents[j]
            turn[j] = turn[p] @ turn[j]
            place[j] = place[p] + turn[p] @ (joints[j] - joints[p])
        control, driver = self.rig_control, self.rig_driver
        axes = self.frames[control, :, 2]
        share = np.where(driver >= 0, self.rig_fraction - (driver == control), 0.0)
        angle = share * twist_angles(world[driver], axes)
        rig_turn = turn[control] @ rotation_matrices(axes * angle[:, None])
        rig_shift = place[control] - np.einsum("dmn,dn->dm", rig_turn, joints[control])
        blend = (self.rig_weights @ rig_turn.reshape(-1, 9)).reshape(-1, 3, 3)
        posed = np.einsum("vmn,vn->vm", blend, vertices) + self.rig_weights @ rig_shift
        return posed, place, turn / np.cbrt(np.linalg.det(turn))[:, None, None] @ self.frames, blend

    def generate(self, spec):
        unknown = spec.keys() - SPEC_KEYS
        if unknown:
            raise ValueError(f"Unknown spec fields {sorted(unknown)}. Valid: {sorted(SPEC_KEYS)}")
        vertices, joints = self.rest(spec)
        sizes = self.sizes(spec)
        standing = self.forward(vertices, joints, np.zeros_like(joints), sizes)[0][:, 1]
        crown, sole = standing[self.group("skin")].max(), standing[self.group("skin")].min()
        scale = number(spec["height"], "height") / (crown - sole) if "height" in spec else 1.0
        if scale <= 0:
            raise ValueError("height must be positive")
        posed, place, frames, blend = self.forward(vertices, joints, self.pose(spec, joints), sizes)
        before = quad_normals(vertices, self.quads)
        turned = np.einsum("qmn,qn->qm", blend[self.quads].mean(axis=1), before)
        folded = np.sum(quad_normals(posed, self.quads) * turned, axis=1) <= 0
        crushed = np.sum(before * quad_normals(self.template, self.quads), axis=1) <= 0
        return {
            "vertices": posed * scale,
            "joints": place * scale,
            "frames": frames,
            "flipped": folded | crushed,
            "height": (crown - sole) * scale,
            "heads": (crown - sole) / (crown - standing[self.group("chin_region")].min()),
        }

    def part(self, name, side=""):
        a, b = CUT_EDGES[name]
        if side == "right_":
            a, b = int(self.mirror[b]), int(self.mirror[a])
        loop = [a, b]
        while True:
            across = self.corners[loop[-2], loop[-1]][1]
            ahead = self.corners[across, loop[-1]][1]
            if ahead == a:
                break
            if ahead in loop:
                raise ValueError(f"The {name} cut is not a closed edge loop in these weights")
            loop.append(ahead)
        walls = {frozenset(edge) for edge in zip(loop, loop[1:] + loop[:1])}
        first = self.corners[a, b][0]
        inside, queue = {first}, [first]
        while queue:
            q = self.quads[queue.pop()].tolist()
            for u, v in zip(q, q[1:] + q[:1]):
                beyond = self.corners[v, u][0]
                if beyond not in inside and frozenset((u, v)) not in walls:
                    inside.add(beyond)
                    queue.append(beyond)
        return np.array(sorted(inside)), loop

    def pieces(self, keep=(), drop=()):
        cut = {}
        for name in keep or drop:
            for side, suffix in {"": ""}.items() if name == "head" else SIDES.items():
                cut[name.capitalize() + suffix] = self.part(name, side)
        if keep:
            return {label: (faces, {label: loop}) for label, (faces, loop) in cut.items()}
        removed = np.concatenate([faces for faces, _ in cut.values()]) if cut else np.array([], dtype=int)
        body = np.setdiff1d(self.faces_in("skin"), removed)
        left = set(np.unique(self.quads[body]).tolist())
        out = {"Body": (body, {label: loop for label, (_, loop) in cut.items() if left.issuperset(loop)})}
        if "head" not in drop:
            out |= {label: (self.faces_in(name), {}) for name, label in INNER_PARTS.items()}
        return out

    def uv(self):
        out = self.quad_uvs.copy()
        for names, tile in UV_TILES.items():
            mask = np.logical_and.reduce([self.group(n) for n in names])
            out[mask[self.quads].all(axis=1), :, 0] += tile
        return out


def to_blender(points):
    return np.stack([points[..., 0], -points[..., 2], points[..., 1]], axis=-1)


def add_mesh(name, body, result, faces, cuts, collection):
    import bpy

    quads = body.quads[faces]
    used = np.unique(quads)
    local = np.full(len(body.template), -1)
    local[used] = np.arange(len(used))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(to_blender(result["vertices"][used]).tolist(), [], local[quads].tolist())
    layer = mesh.uv_layers.new(name="GNM")
    layer.uv.foreach_set("vector", body.uv()[faces].astype(np.float32).ravel())
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    for label, loop in cuts.items():
        obj.vertex_groups.new(name="Cut " + label).add(local[loop].tolist(), 1.0, "REPLACE")
    return obj, used


def add_rig(body, result, collection):
    import bpy
    from mathutils import Vector

    heads = to_blender(result["joints"])
    side_axes = to_blender(result["frames"][:, :, 0])
    long_axes = to_blender(result["frames"][:, :, 2])
    rig = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
    collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for j, name in enumerate(body.joint_names):
        parent = body.parents[j]
        children = np.flatnonzero(body.parents == j)
        if name in BONE_TIPS:
            tail = heads[body.joint_index[BONE_TIPS[name]]]
        elif len(children) == 1:
            tail = heads[children[0]]
        elif name == "head":
            tail = heads[j] + [0, 0, 0.6 * (result["vertices"][:, 1].max() - heads[j][2])]
        elif name.endswith("_eye"):
            tail = heads[j] + [0, -0.02 * result["height"], 0]
        else:
            tail = heads[j] + 0.6 * (heads[j] - heads[parent])
        bone = rig.data.edit_bones.new(name)
        bone.head, bone.tail = heads[j], tail
        bone.align_roll(Vector(side_axes[j] * (1 if long_axes[j] @ (tail - heads[j]) > 0 else -1)))
        if parent >= 0:
            bone.parent = rig.data.edit_bones[body.joint_names[parent]]
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def bind(obj, used, rig, body):
    for joint, name in enumerate(body.joint_names):
        weights = body.weights[joint, used]
        touched = np.flatnonzero(weights > 0)
        if len(touched):
            group = obj.vertex_groups.new(name=name)
            for vertex, weight in zip(touched.tolist(), weights[touched].tolist()):
                group.add([vertex], weight, "REPLACE")
    obj.parent = rig
    obj.modifiers.new("Rig", "ARMATURE").object = rig


def main():
    import bpy

    parser = argparse.ArgumentParser(epilog=NOTICE)
    parser.add_argument("--weights", required=True, type=Path)
    parser.add_argument("--sha256", default=WEIGHTS_SHA256)
    parser.add_argument("--spec", type=Path)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--keep", nargs="+", choices=CUT_EDGES, default=[])
    selection.add_argument("--drop", nargs="+", choices=CUT_EDGES, default=[])
    parser.add_argument("--rig", action="store_true")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("Use a fresh background Blender process without an input .blend")
    out = args.out.absolute()
    if out.suffix.lower() != ".blend" or out.exists() or out.is_symlink():
        parser.error("--out must name a new .blend file")
    if hashlib.sha256(args.weights.read_bytes()).hexdigest() != args.sha256:
        parser.error(f"{args.weights} does not match SHA-256 {args.sha256}. Download it again")
    spec = json.loads(args.spec.read_text(encoding="utf-8")) if args.spec else {}
    body = ParametricBody(args.weights)
    result = body.generate(spec)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    collection = bpy.data.collections.new("Parametric body")
    bpy.context.scene.collection.children.link(collection)
    rig = add_rig(body, result, collection) if args.rig else None
    objects = {}
    for name, (faces, cuts) in body.pieces(args.keep, args.drop).items():
        obj, used = add_mesh(name, body, result, faces, cuts, collection)
        if rig:
            bind(obj, used, rig, body)
        objects[name] = {
            "quads": len(faces),
            "flipped_quads": int(result["flipped"][faces].sum()),
            "cut_vertices": {label: len(loop) for label, loop in cuts.items()},
        }
    report = {
        "height_m": round(float(result["height"]), 4),
        "heads": round(float(result["heads"]), 2),
        "objects": objects,
        "joints_m": dict(zip(body.joint_names, to_blender(result["joints"]).round(4).tolist())),
    }
    text = bpy.data.texts.new("Parametric body.json")
    text.write(json.dumps({"spec": spec, "report": report, "notice": NOTICE}, indent=2, ensure_ascii=False))
    out.parent.mkdir(parents=True, exist_ok=True)
    if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(out)):
        raise RuntimeError(f"Could not write {out}")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
