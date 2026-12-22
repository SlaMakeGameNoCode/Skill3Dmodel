import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

SPINE = [("hips", 0.0), ("spine_1", 0.2), ("spine_2", 0.35), ("spine_3", 0.5), ("neck", 0.7), ("head", 0.8)]
ARM = [("shoulder", (0.03, 0.72)), ("arm", (0.18, 0.7)), ("elbow", (0.38, 0.5)), ("hand", (0.58, 0.3)), ("hand_middle_1", (0.63, 0.25))]
INNER = ("left_eye", "right_eye", "upper_teeth_and_gums", "lower_teeth_and_gums", "tongue")
POSE = {"left_elbow": [0, 70, 0], "head": [0, 25, 0], "right_arm": [-30, 0, 0]}
GOLDEN = {
    "spec": {
        "symmetric": False,
        "skel": {"left_elbow": 0.12, "right_knee": -0.08, "spine_2": 0.1, "neck": -0.1, "shoulder": -0.1},
        "body": {"000": 1.5, "004": -1.0},
        "face": {"003": 2.0},
        "hand": {"001": -1.0},
        "pose": {
            "left_elbow": [0, 70, 20], "left_hand": [15, 10, 60], "right_leg": [20, -50, 35],
            "spine_3": [5, 15, -25], "head": [0, 10, 30],
        },
    },
    "vertices": {
        100: [0.35525, 1.19353, 0.25656], 1300: [0.30887, 1.15408, 0.34206], 4100: [0.15124, 0.0864, -0.01074],
        9000: [0.28038, 1.15923, 0.50197], 15000: [-0.22658, 0.6381, 0.21009], 20090: [-0.0132, 1.43533, 0.1378],
        26000: [-0.05127, 1.50531, 0.04017], 31000: [-0.14725, 1.55545, 0.188], 33000: [-0.05562, 1.44376, 0.20046],
    },
    "joints": {
        "left_hand": [0.3286, 1.14431, 0.36993], "left_hand_middle_3": [0.26711, 1.15361, 0.51967],
        "right_foot": [-0.57387, 0.39723, 0.41276], "head": [-0.06167, 1.48911, 0.09768],
    },
}


def frame(direction):
    z = np.array(direction, dtype=float) / np.linalg.norm(direction)
    y = np.cross(z, [0.0, 1.0, 0.0] if abs(z[2]) > 0.9 else [0.0, 0.0, 1.0])
    y /= np.linalg.norm(y)
    return np.stack([np.cross(y, z), y, z], axis=1)


def tube(shell, start, end, radius, bands):
    start, end = np.array(start, dtype=float), np.array(end, dtype=float)
    axes = frame(end - start)
    turns = [math.tau * i / 8 for i in range(8)]
    rings = [
        [tuple(start + (end - start) * k / bands + radius * (math.cos(t) * axes[:, 0] + math.sin(t) * axes[:, 1])) for t in turns]
        for k in range(bands + 1)
    ]
    tip = radius * 0.4 * axes[:, 2]
    points, faces = shell(rings, poles=(tuple(start - tip), tuple(end + tip)))
    return np.array(points), np.array(faces)


def small_model(shell):
    joints = [(n, -1 if i == 0 else i - 1, (0.0, y, 0.0), (0, 1, 0)) for i, (n, y) in enumerate(SPINE)]
    index = {n: i for i, (n, *_) in enumerate(joints)}
    for side, sign in (("left_", 1), ("right_", -1)):
        joints.append((side + "eye", index["head"], (0.04 * sign, 0.9, 0.1), (0, 0, 1)))
        for i, (n, (x, y)) in enumerate(ARM):
            parent = index["spine_3"] if i == 0 else len(joints) - 1
            a, b = ARM[max(min(i, 3), 1)][1], ARM[max(min(i, 3), 1) + 1][1]
            joints.append((side + n, parent, (x * sign, y, 0.0), ((b[0] - a[0]) * sign, b[1] - a[1], 0)))
    names = [j[0] for j in joints]
    index = {n: i for i, n in enumerate(names)}
    spots = np.array([j[2] for j in joints], dtype=float)
    frames = np.stack([np.eye(3) if n.endswith("_eye") else frame(d) for n, _, _, d in joints])
    for i, n in enumerate(names):
        if n.startswith("right_") and not n.endswith("_eye"):
            left = frames[index["left_" + n.removeprefix("right_")]]
            frames[i] = left * [[-1], [1], [1]] * [-1, -1, 1]

    points, faces, tags, owners = [], [], [], []

    def add(tag, mesh, owner):
        p, f = mesh
        faces.append(f + sum(map(len, points)))
        points.append(p)
        tags.extend([tag] * len(p))
        owners.extend(owner(q) for q in p)

    add("skin", tube(shell, (0, 0, 0), (0, 1, 0), 0.12, 10), lambda q: "head" if q[1] > 0.75 else "hips")
    left = tube(shell, (0.2, 0.68, 0), (0.62, 0.26, 0), 0.03, 14)
    along = lambda q: (abs(q[0]) - q[1]) / 2
    limb = lambda side: lambda q: side + ("arm" if along(q) < -0.06 else "elbow" if along(q) < 0.14 else "hand")
    add("skin", left, limb("left_"))
    add("skin", (left[0] * [-1, 1, 1], left[1][:, ::-1]), limb("right_"))
    for k, tag in enumerate(INNER):
        x = {"left_eye": 0.04, "right_eye": -0.04}.get(tag, 0.0)
        add(tag, tube(shell, (x, 0.9 - 0.02 * k * (k > 1), 0.08), (x, 0.9 - 0.02 * k * (k > 1), 0.1), 0.01, 3), lambda q: "head")
    points, quads = np.concatenate(points), np.concatenate(faces)
    tags, owners = np.array(tags), np.array(owners)
    far = np.linalg.norm(points[None] * [-1, 1, 1] - points[:, None], axis=2)
    mirror = far.argmin(axis=1)
    assert far.min(axis=1).max() < 1e-9

    basis = {"skel_left_elbow": 1.0, "skel_right_elbow": -1.0}
    identity = [*basis, "body_000", "body_001"]
    shape, moves = np.zeros((4, len(points), 3)), np.zeros((4, len(names), 3))
    for k, sign in enumerate(basis.values()):
        side = "left_" if sign > 0 else "right_"
        bone = spots[index[side + "elbow"]] - spots[index[side + "arm"]]
        for n in ("elbow", "hand", "hand_middle_1"):
            moves[k, index[side + n]] = bone
        shape[k, np.isin(owners, [side + "elbow", side + "hand"])] = bone
    trunk = np.isin(owners, ["hips", "head"]) & (tags == "skin")
    shape[2, trunk] = points[trunk] * [0.1, 0, 0.1]
    shape[3, trunk] = points[trunk] * [-2, 0, 0]

    weights = np.array([owners == n for n in names], dtype=np.float32)
    control, driver = list(range(len(names))), [-1] * len(names)
    fraction, rig = [0.0] * len(names), weights.copy()
    for side in ("left_", "right_"):
        elbow = index[side + "elbow"]
        control.append(elbow)
        driver.append(index[side + "hand"])
        fraction.append(0.5)
        rig = np.vstack([rig, weights[elbow]])
        rig[elbow] = 0
    groups = {
        "skin": tags == "skin",
        "chin_region": (tags == "skin") & trunk & (points[:, 1] > 0.79) & (points[:, 1] < 0.81),
        **{n: tags == n for n in INNER},
        "eye_interiors": np.zeros(len(points), dtype=bool),
        "eye_exteriors": np.isin(tags, INNER[:2]),
    }
    square = np.array([[0.1, 0.1], [0.2, 0.1], [0.2, 0.2], [0.1, 0.2]], dtype=np.float32)
    return {
        "joint_names": np.array(names),
        "identity_names": np.array(identity),
        "vertex_group_names": np.array(list(groups)),
        "vertex_groups": np.array(list(groups.values()), dtype=np.float32),
        "joint_parent_indices": np.array([j[1] for j in joints], dtype=np.int32),
        "template_vertex_positions": points,
        "template_joint_positions": spots,
        "bone_aligned_template_joint_orientations": frames,
        "vertex_identity_basis": shape,
        "joint_identity_basis": moves,
        "mirror_indices": mirror.astype(np.int32),
        "quads": quads.astype(np.int32),
        "quad_uvs": np.broadcast_to(square, (len(quads), 4, 2)),
        "skinning_weights": weights,
        "deformation_rig/skinning_weights": rig,
        "deformation_rig/control_joint_indices": np.array(control, dtype=np.int32),
        "deformation_rig/twist_driver_indices": np.array(driver, dtype=np.int32),
        "deformation_rig/twist_fractions": np.array(fraction, dtype=np.float32),
    }


def turned(points, center, axis, degrees):
    turn = np.array(Matrix.Rotation(math.radians(degrees), 3, Vector(axis)))
    return (points - center) @ turn.T + center


def check(root, weights):
    from quad_loops import shell
    import parametric_body as pb

    path = root / "small.npz"
    np.savez(path, **small_model(shell))
    body = pb.ParametricBody(path)
    joint = body.joint_index
    owner = np.array(body.joint_names)[body.weights.argmax(axis=0)]
    near = lambda a, b, limit=1e-6: np.abs(np.asarray(a) - np.asarray(b)).max() < limit

    rest = body.generate({})
    assert near(rest["vertices"], body.template) and near(rest["joints"], body.template_joints)
    assert not rest["flipped"].any() and abs(rest["height"] - 1.096) < 1e-6 and abs(rest["heads"] - 1.096 / 0.248) < 0.01

    elbow, hand = joint["left_elbow"], joint["left_hand"]
    lower = np.isin(owner, ["left_elbow", "left_hand"])
    bent = body.generate({"pose": {"left_elbow": [0, 70, 0]}})
    axis = body.frames[elbow][:, 1]
    assert near(bent["vertices"][lower], turned(body.template[lower], body.template_joints[elbow], axis, 70))
    assert near(bent["vertices"][~lower], body.template[~lower])
    assert near(bent["joints"][hand], turned(body.template_joints[hand], body.template_joints[elbow], axis, 70))

    twisted = body.generate({"pose": {"left_hand": [0, 0, 80]}})["vertices"]
    axis = body.frames[hand][:, 2]
    for part, degrees in (("left_elbow", 40), ("left_hand", 80)):
        assert near(twisted[owner == part], turned(body.template[owner == part], body.template_joints[hand], axis, degrees))

    level = body.generate({"pose": "T"})["joints"]
    for side in ("left_", "right_"):
        chain = [joint[side + n] for n in ("arm", "elbow", "hand", "hand_middle_1")]
        assert np.ptp(level[chain], axis=0)[1:].max() < 1e-9
        spans = lambda p: np.linalg.norm(np.diff(p[chain], axis=0), axis=1)
        assert near(spans(level), spans(body.template_joints))

    longer = body.generate({"skel": {"elbow": 0.25}})["joints"]
    for side in ("left_", "right_"):
        a, b, c = (joint[side + n] for n in ("arm", "elbow", "hand"))
        old = body.template_joints
        assert near(longer[b] - longer[a], 1.25 * (old[b] - old[a])) and near(longer[c] - longer[b], old[c] - old[b])
    one = body.generate({"skel": {"left_elbow": 0.2}, "symmetric": False})["joints"]
    assert near(one[joint["right_hand"]], old[joint["right_hand"]]) and not near(one[hand], old[hand])

    even = body.generate({"skel": {"left_elbow": 0.2}})
    assert near(even["vertices"][body.mirror] * [-1, 1, 1], even["vertices"])
    assert near(even["joints"][hand] - old[hand], 0.1 * (old[elbow] - old[joint["left_arm"]]))

    big = body.generate({"joint_scale": {"head": 1.5}})["vertices"]
    skull = owner == "head"
    pivot = body.template_joints[joint["head"]]
    assert near(big[skull], pivot + 1.5 * (body.template[skull] - pivot)) and near(big[~skull], body.template[~skull])
    tall = body.generate({"height": 1.6, "pose": POSE})
    assert abs(tall["height"] - 1.6) < 1e-9
    assert near(tall["joints"] * 1.096 / 1.6, body.generate({"pose": POSE})["joints"])
    inverted = body.generate({"body": {"001": 1.0}})["flipped"]
    assert inverted[body.faces_in("skin")].any() and not inverted[body.faces_in("tongue")].any()

    wrist = [i for i in np.flatnonzero(owner == "left_hand") if (owner[np.unique(body.quads[(body.quads == i).any(axis=1)])] == "left_elbow").any()]
    edge = next((u, v) for (u, v), (face, _) in body.corners.items() if u in wrist and v in wrist and (owner[body.quads[face]] == "left_hand").all())
    pb.CUT_EDGES = {**pb.CUT_EDGES, "hand": tuple(map(int, edge))}
    kept = body.pieces(keep=["hand"])
    assert sorted(kept) == ["Hand.L", "Hand.R"]
    for side, (name, (faces, cuts)) in zip(("left_", "right_"), sorted(kept.items())):
        assert sorted(cuts[name]) == sorted(np.flatnonzero(owner == side + "hand")[np.isin(np.flatnonzero(owner == side + "hand"), wrist + body.mirror[wrist].tolist())])
        assert (owner[body.quads[faces]] == side + "hand").all() and len(cuts[name]) == 8
    rest_faces, cuts = body.pieces(drop=["hand"])["Body"]
    removed = np.concatenate([faces for faces, _ in kept.values()])
    assert sorted([*rest_faces, *removed]) == body.faces_in("skin").tolist() and len(cuts) == 2

    for bad in (
        {"size": 1}, {"skel": {"elbows": 0.1}}, {"body": {"000": math.nan}}, {"body": {"000": True}}, {"pose": "Z"},
        {"pose": {"left_elbow": [0, 90]}}, {"pose": {"left_elbow": [0, "90", 0]}}, {"height": 0}, {"joint_scale": {"skull": 1.1}},
    ):
        try:
            body.generate(bad)
        except ValueError:
            continue
        raise AssertionError(f"Accepted {bad}")
    (root / "body.json").write_text(json.dumps({"skel": {"elbow": 0.25}, "pose": POSE, "height": 1.6}), encoding="utf-8")
    (root / "body.sha256").write_text(hashlib.sha256(path.read_bytes()).hexdigest(), encoding="utf-8")
    if weights:
        check_weights(weights)


def check_weights(path):
    import parametric_body as pb

    assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == pb.WEIGHTS_SHA256
    pb.CUT_EDGES = {**pb.CUT_EDGES, "hand": (120, 1210)}
    body = pb.ParametricBody(path)
    out = body.generate(GOLDEN["spec"])
    for i, want in GOLDEN["vertices"].items():
        assert np.linalg.norm(out["vertices"][i] - want) < 2e-5, i
    for name, want in GOLDEN["joints"].items():
        assert np.linalg.norm(out["joints"][body.joint_index[name]] - want) < 2e-5, name
    counts = {"Head": (10320, 110), "Arm": (4681, 36), "Hand": (2917, 36), "Leg": (3032, 36), "Foot": (1448, 36)}
    for name, (faces, cuts) in body.pieces(keep=list(pb.CUT_EDGES)).items():
        assert (len(faces), len(cuts[name])) == counts[name.split(".")[0]], name
    example = Path(pb.__file__).parents[1] / "references/parametric-body/stylized-6.5-heads.json"
    shaped = body.generate(json.loads(example.read_text(encoding="utf-8")))
    assert not shaped["flipped"].any() and abs(shaped["heads"] - 6.5) < 0.01 and abs(shaped["height"] - 1.6) < 1e-6


def verify(root):
    import parametric_body as pb

    body = pb.ParametricBody(root / "small.npz")
    spec = json.loads((root / "body.json").read_text(encoding="utf-8"))
    want = body.generate(spec)
    record = json.loads(bpy.data.texts["Parametric body.json"].as_string())
    assert record["spec"] == spec and record["notice"] == pb.NOTICE and record["report"]["height_m"] == 1.6
    meshes = {o.name: o for o in bpy.data.objects if o.type == "MESH"}
    assert sorted(meshes) == sorted(["Body", *pb.INNER_PARTS.values()])
    skin = meshes["Body"].data
    used = np.unique(body.quads[body.faces_in("skin")])
    got = np.array([v.co for v in skin.vertices])
    assert np.abs(got - pb.to_blender(want["vertices"][used])).max() < 1e-6
    assert all(len(p.vertices) == 4 for p in skin.polygons) and len(skin.polygons) == len(body.faces_in("skin"))
    outward = [p.normal @ (p.center - Vector((0, 0, p.center.z))) for p in skin.polygons if abs(p.center.x) < 0.17 and abs(p.normal.z) < 0.5]
    assert outward and min(outward) > 0
    assert min(uv.vector.x for uv in meshes["Eye.L"].data.uv_layers[0].uv) > 2
    rig = bpy.data.objects["Rig"]
    assert [b.name for b in rig.data.bones] and set(b.name for b in rig.data.bones) == set(body.joint_names)
    for name, i in body.joint_index.items():
        assert (rig.data.bones[name].head_local - Vector(pb.to_blender(want["joints"])[i])).length < 1e-6
    side = rig.data.bones["left_elbow"].matrix_local.to_3x3().col[0]
    pivot, axis = rig.data.bones["left_elbow"].head_local, Vector(side)
    rig.pose.bones["left_elbow"].rotation_mode = "XYZ"
    rig.pose.bones["left_elbow"].rotation_euler.x = math.radians(40)
    bpy.context.view_layer.update()
    moved = meshes["Body"].evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    owner = np.array(body.joint_names)[body.weights.argmax(axis=0)][used]
    turn = Matrix.Rotation(math.radians(40), 3, axis)
    for old, new, name in zip(skin.vertices, moved.vertices, owner):
        target = pivot + turn @ (old.co - pivot) if name in ("left_elbow", "left_hand") else old.co
        assert (new.co - target).length < 1e-5


if __name__ == "__main__":
    mode, root, scripts, *weights = sys.argv[sys.argv.index("--") + 1 :]
    sys.path.insert(0, scripts)
    if mode == "check":
        check(Path(root), weights[0] if weights else None)
    else:
        verify(Path(root))
