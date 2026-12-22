import argparse
import hashlib
import json

import bpy
import numpy as np
from mathutils import Matrix, Vector

import edge_flow
import soundness
from blender_review import array, clay_views, framing
from outline_match import without_ink
from section_loft import Cage

FLOW = {
    "other_faces": "faces without four sides",
    "skewed_quads": "quads with a corner under 20 or over 160 degrees",
    "stretched_quads": "quads over 12 times longer than wide",
    "high_poles": "points where six or more edges meet",
}
SOUND = {"crossing_pairs": "pairs of faces that cut through each other", "inside_out_shells": "shells that face inward"}
RIMS = {"eye": 3, "mouth": 3, "ear": 2}
LOOKS = {"front": (0, -1, 0), "three-quarter": (1, -1, 0.25), "side": (1, 0, 0), "back": (-0.35, 1, 0.2)}
CLOSE = {"eye": (0.25, -1, 0), "mouth": (0, -1, 0), "ear": (1, -0.15, 0)}


def check_mesh(made, accepted, path, group, around=()):
    objects = [obj for _, obj, _ in made]
    matrices = [np.array(obj.matrix_world, dtype=np.float64) for obj in objects]
    flows = [edge_flow.inspect(obj.data, matrix, array) for obj, matrix in zip(objects, matrices)]
    with without_ink([*objects, *around]) as deps:
        shapes, beside = ([soundness.geometry(obj.evaluated_get(deps), array) for obj in group] for group in (objects, around))
        sound = soundness.inspect(shapes, beside)
    rows, wrong, seen, rings = [], [], set(), []
    for (part, obj, cage), matrix, flow, found in zip(made, matrices, flows, sound):
        faults = {}
        for words, source in ((FLOW, flow), (SOUND, found)):
            faults |= {key: source[key] for key in words if source[key]}
        rims = {}
        if cage.rims and part not in seen:
            walk = edge_flow.Flow(obj.data, matrix, array)
            rims = {name: {"points": len(rim), "rings": walk.rings(rim)} for name, rim in cage.rims.items()}
            rings += [f"{part}: {row['rings']} closed rings of {row['points']} points round the {name}" for name, row in rims.items()]
            wrong += [f"{part}: only {row['rings']} closed rings round the {name}, it needs {RIMS[name]}" for name, row in rims.items() if row["rings"] < RIMS[name]]
        rows.append({"name": obj.name, "faults": faults, "rims": rims, "edge_flow": flow, "soundness": found})
        for key, count in faults.items():
            if key in accepted.get(part, {}) or (part, key) in seen:
                continue
            seen.add((part, key))
            source = flow if key in FLOW else found
            where = next((e["world"] for e in source["examples"].get(key, []) if "world" in e), None)
            wrong.append(f"{part}: {count} {(FLOW | SOUND)[key]}" + (f", first at {where}" if where else ""))
        seen.add(part)
    with path.open("x", encoding="utf-8") as fp:
        json.dump(rows, fp, indent=1, ensure_ascii=False)
        fp.write("\n")
    quads, crowded = (sum(flow[key] for flow in flows) for key in ("quads", "crowded_quads"))
    print("\n".join([f"{group}: {len(made)} meshes, {quads} quads, {len(wrong)} mesh faults, {crowded} crowded quads", *rings]))
    return wrong


def topology(objects):
    code = hashlib.sha256()
    for obj in sorted(objects, key=lambda o: o.name):
        code.update(obj.name.encode())
        code.update(array(obj.data.loops, "vertex_index", 1, np.int32).tobytes())
    return code.hexdigest()[:8]


def show_mesh(made, folder, group, size=1000):
    snapshots, marks, corners = [], [], []
    views = {f"mesh-{group}-{name}": way for name, way in LOOKS.items()}
    frames = {}
    for _, obj, cage in made:
        matrix = obj.matrix_world.copy()
        flow = edge_flow.Flow(obj.data, np.array(matrix, dtype=np.float64), array)
        marks.append(np.flatnonzero(flow.other | flow.skewed | flow.stretched))
        snapshots.append((obj.data.copy(), matrix))
        corners += [matrix @ Vector(c) for c in obj.bound_box]
        for name, rim in cage.rims.items():
            spots = flow.points[rim]
            view = f"mesh-{group}-{name}"
            if view not in views:
                views[view] = CLOSE[name]
                frames[view] = {"center": spots.mean(axis=0).tolist(), "ortho_scale": float(np.ptp(spots, axis=0).max() * 2.4)}
    points = np.array(corners)
    frame = framing(np.stack([points.min(axis=0), points.max(axis=0)]), None)
    clay_views(snapshots, argparse.Namespace(out=folder, size=size, wire=True), frame, views, frames, marks)


def islands(corners, uvs):
    count = len(corners)
    after, ahead = np.roll(corners, -1, axis=1), np.roll(uvs, -1, axis=1)
    swap = (corners > after)[..., None]
    pair = np.where(swap, np.stack([after, corners], axis=2), np.stack([corners, after], axis=2)).reshape(-1, 2)
    spots = np.where(swap, np.concatenate([ahead, uvs], axis=2), np.concatenate([uvs, ahead], axis=2)).reshape(-1, 4)
    keys = np.unique(np.column_stack([pair, np.rint(spots * 1e5)]), axis=0, return_inverse=True)[1].ravel()
    face = np.repeat(np.arange(count), corners.shape[1])
    order = np.argsort(keys, kind="stable")
    same = keys[order[1:]] == keys[order[:-1]]
    joined = np.stack([face[order[:-1]][same], face[order[1:]][same]], axis=1)
    return soundness.shells(count, joined) if len(joined) else np.arange(count)


def seated(points, faces, seat, turn):
    corners = np.array(faces)
    edges = np.sort(np.stack([corners, np.roll(corners, -1, axis=1)], axis=2).reshape(-1, 2), axis=1)
    edges, uses = np.unique(edges, axis=0, return_counts=True)
    rim = np.unique(edges[uses == 1])
    if not len(rim):
        raise ValueError("seat needs a mesh with one open end, such as the wrist of a hand")
    start = points[rim].mean(axis=0)
    way = Vector(points[np.argmax(np.linalg.norm(points - start, axis=1))] - start)
    root, tip = (Vector(p) for p in seat)
    wanted = tip - root
    spin = Matrix.Rotation(np.radians(turn), 3, wanted) @ way.rotation_difference(wanted).to_matrix()
    return (points - start) @ np.array(spin).T * (wanted.length / way.length) + np.array(root)


def bring(path, object, seat=None, turn=0.0):
    with bpy.data.libraries.load(str(path.resolve()), link=False) as (source, target):
        if object not in source.objects:
            raise ValueError(f"{path.name} holds no object {object!r}. It has {sorted(source.objects)}")
        target.objects = [object]
    obj = target.objects[0]
    if obj.type != "MESH" or obj.modifiers or obj.parent:
        raise ValueError(f"{object}: apply its modifiers and clear its parent, so that the mesh stands as it is seen")
    mesh = obj.data
    if len(mesh.polygons) * 4 != len(mesh.loops) or (array(mesh.polygons, "loop_total", 1, np.int32) != 4).any():
        raise ValueError(f"{object}: every face needs four sides. Retopologize it first")
    if not mesh.uv_layers:
        raise ValueError(f"{object}: give it a UV layer")
    matrix = np.array(obj.matrix_basis)
    points = array(mesh.vertices, "co", 3, np.float32).astype(float) @ matrix[:3, :3].T + matrix[:3, 3]
    corners = array(mesh.loops, "vertex_index", 1, np.int32).reshape(-1, 4)
    layer = next((uv for uv in mesh.uv_layers if uv.active_render), mesh.uv_layers[0])
    uvs = array(layer.uv, "vector", 2, np.float32).astype(float).reshape(-1, 4, 2)
    faces = [tuple(int(i) for i in f) for f in corners]
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(mesh)
    if seat:
        points = seated(points, faces, seat, turn)
    label = islands(corners, uvs)
    p = points[corners]
    real = np.linalg.norm(np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1]), axis=1) / 2
    a, b = uvs[:, 2] - uvs[:, 0], uvs[:, 3] - uvs[:, 1]
    flat = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2
    groups = []
    for island in range(label.max() + 1):
        own = np.flatnonzero(label == island)
        uvs[own] *= np.sqrt(real[own].sum() / max(flat[own].sum(), 1e-12))
        groups.append(own.tolist())
    return Cage(points, faces, list(uvs), groups)
