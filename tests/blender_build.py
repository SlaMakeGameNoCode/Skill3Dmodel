import json
import sys
from pathlib import Path

import bpy
import numpy as np

DOLL = Path(__file__).resolve().parents[1] / "skills/blender-character-modeling/references/doll/curves.json"
SIZE = 240, 320
TOP, GROUND, HEIGHT = 20, 300, 2.0
UNIT = HEIGHT / (GROUND - TOP)
AXES = {"front": 120, "side": 110}
BLUE, RED, SKIN = (0.15, 0.25, 0.6), (0.8, 0.15, 0.12), (0.9, 0.7, 0.5)
LIMB = np.array([[0.42, 0.0, 1.5], [0.78, 0.1, 0.8]])
RADIUS = 0.07
PANEL = {"x": (-0.13, 0.13), "z": (0.9, 1.3), "y": -0.45}
SHOULDER = [
    [0.5, -0.11], [0.24, 0.02], [0.11, 0.04], [0.0, 0.03], [-0.14, -0.03], [-0.27, -0.12], [-0.49, -0.39], [-0.5, -0.29],
    [-0.48, -0.22], [-0.34, -0.02], [-0.34, 0.12], [-0.32, 0.18], [-0.22, 0.29], [-0.04, 0.39], [0.06, 0.37], [0.25, 0.26],
]


def widths(z):
    return np.interp(z, [0.2, 0.8, 1.4, 1.8], [0.2, 0.3, 0.24, 0.12]), np.interp(z, [0.2, 1.0, 1.8], [0.15, 0.25, 0.1])


def save(path, rgb):
    height, width = rgb.shape[:2]
    data = np.ones((height, width, 4), dtype=np.float32)
    data[..., :3] = rgb
    image = bpy.data.images.new(path.stem, width=width, height=height, is_data=True)
    image.pixels.foreach_set(data[::-1].ravel())
    image.filepath_raw = str(path)
    image.file_format = "PNG"
    image.save()


def draw(root):
    width, height = SIZE
    v, u = np.mgrid[0:height, 0:width] + 0.5
    z = (GROUND - v) * UNIT
    wide, deep = widths(z)
    tall = (z > 0.2) & (z < 1.8)
    for name, column in (("front", 0), ("side", 1)):
        across = (u - AXES[name]) * UNIT
        rgb = np.full((height, width, 3), (0.92, 0.93, 0.95))
        rgb[tall & (np.abs(across) < (deep if column else wide))] = BLUE
        a, b = LIMB[:, [column, 2]]
        spot = np.stack([across, z], axis=-1) - a
        t = np.clip((spot @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
        rgb[np.linalg.norm(spot - t[..., None] * (b - a), axis=-1) < RADIUS] = SKIN
        inside = (z > PANEL["z"][0]) & (z < PANEL["z"][1])
        rgb[inside & ((np.abs(across - PANEL["y"]) < 0.02) if column else (np.abs(across) < PANEL["x"][1]))] = RED
        save(root / f"{name}.png", rgb)
        sheet = {"image_size": [width, height], "axis_x": AXES[name], "top_y": TOP, "ground_y": GROUND, "landmarks": {"Top": [AXES[name], TOP]}}
        (root / f"{name}.json").write_text(json.dumps(sheet), encoding="utf-8")


def tables(root):
    front, side = (json.loads((root / f"measured-{n}/lines.json").read_text(encoding="utf-8")) for n in ("front", "side"))
    limb, split = (json.loads((root / f"measured-{n}/lines.json").read_text(encoding="utf-8")) for n in ("limb", "colors"))
    for report, k in ((front, 0), (side, 1)):
        table = np.array(report["traces"]["Body"]["table"])
        assert not report["traces"]["Body"]["check"] and len(table) > 20
        assert np.abs(table[:, 2] - widths(table[:, 0])[k]).max() < UNIT * 1.1, report["view"]
        assert np.abs(table[:, 1] + widths(table[:, 0])[k]).max() < UNIT * 1.1, report["view"]
    seen = np.array([[int(r["color"][i : i + 2], 16) / 255 for i in (1, 3, 5)] for line in split["lines"] for r in line["runs"]])
    assert all(np.abs(seen - tint).max(axis=1).min() < 0.01 for tint in (BLUE, RED, SKIN))
    crossed = next(line["runs"] for line in split["lines"] if 1.05 < line["z"] < 1.15)
    assert len(crossed) == 4 and np.abs(np.array(crossed[1]["x"]) - PANEL["x"]).max() < UNIT * 1.1
    across = [line["runs"][0]["offset"] for line in limb["lines"][3:-3]]
    assert np.abs(np.array(across) - [-RADIUS, RADIUS]).max() < UNIT * 1.2
    assert (root / "measured-grid/grid.png").exists()


def usage(cage):
    seen = {}
    for face in cage.faces:
        for edge in zip(face, face[1:] + face[:1]):
            seen[edge] = seen.get(edge, 0) + 1
    assert max(seen.values()) == 1, "two faces run along one edge in the same direction"
    return sum((b, a) not in seen for a, b in seen)


def volume(cage):
    p = cage.points
    return sum(p[f[0]] @ (np.cross(p[f[1]], p[f[2]]) + np.cross(p[f[2]], p[f[3]])) for f in cage.faces) / 6


def spin(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def turned(cage):
    return sum(spin(uv[2] - uv[0], uv[3] - uv[1]) <= 0 for uv in cage.uvs)


def refused(words, act):
    try:
        act()
    except ValueError as error:
        assert words in str(error), (words, str(error))
    else:
        raise AssertionError(f"Accepted what should fail with: {words}")


def square(cage):
    from edge_flow import corner_angles

    angles = corner_angles(cage.points[np.array(cage.faces)])[0]
    return angles.min() > 20 and angles.max() < 160


def locks():
    from section_loft import mirrored
    from surface_parts import Heights, band, two_views, whetted

    def rows(cage, across=4):
        return cage.points[: len(cage.points) // 2].reshape(-1, across + 1, 3)

    def middles(cage):
        line = rows(cage).mean(axis=1)
        return line if line[0, 2] > line[-1, 2] else line[::-1]

    def on(line, heights):
        return np.interp(heights, line[::-1, 1], line[::-1, 0])

    lock = [np.array([[0, 1.0], [-0.03, 0.8], [0.02, 0.5]]), np.array([[0.09, 1.0], [0.08, 0.8], [0.02, 0.5]])]
    flat = {"view": "front", "depth": 0.1, "thickness": 0.01}
    plain = band(lock, **flat)
    assert usage(plain) == 0 and volume(plain) > 0 and square(plain)
    assert len(plain.ink) == len(plain.points) and min(plain.ink) < 0.4 and max(plain.ink) == 1 and mirrored(plain).ink == plain.ink
    refused("cross", lambda: band([lock[0], lock[0][::-1] + [[0.05, 0], [0, 0], [-0.05, 0]]], **flat))

    rooted = band(lock, extend=[0.045, 0.16, 1.05], **flat)
    line, seen = middles(rooted), rows(rooted)
    seen = seen[seen[:, 2, 2] < 0.95]
    assert usage(rooted) == 0 and square(rooted) and (np.diff(line[:, 2]) < 0).all() and np.linalg.norm(line[0] - [0.045, 0.16, 1.05]) < 0.01, line[0]
    sides = sorted((seen[:, 0], seen[:, -1]), key=lambda edge: edge[0, 0])
    assert max(np.abs(edge[:, 0] - on(drawn, edge[:, 2])).max() for edge, drawn in zip(sides, lock)) < 0.003 and np.ptp(seen[..., 1]) < 0.011
    fan = [np.array([[0, 1.0], [-0.02, 0.8], [-0.05, 0.6]]), np.array([[0.03, 1.0], [0.05, 0.8], [0.09, 0.6]])]
    line = middles(band(fan, extend=[0.015, 0.14, 1.05], **flat))
    assert (np.diff(line[:, 2]) < 0).all() and np.linalg.norm(line[0] - [0.015, 0.14, 1.05]) < 0.01 and abs(line[-1, 1] - 0.1) < 0.011, line
    refused("the root point lies", lambda: band(fan, extend=[0.0, 1.9, 1.02], **flat))
    refused("the root point lies", lambda: band(fan, extend=[0.9, 0.1, 1.9], **flat))
    refused("on the end of the lock", lambda: band(fan, extend=[0.0, 0.14, 1.0], **flat))

    near = np.array([[0.05, 1.02], [0.12, 0.5]])
    for depth, shift in (([Heights(near)], (0, 0)), ([Heights(near), Heights(near + [0.03, 0])], (0, 0.03))):
        made = rows(band(lock, view="front", depth=depth, thickness=0.01))
        made = made[made[:, 2, 2] > 0.7]
        sides = sorted((made[:, 0], made[:, -1]), key=lambda edge: edge[0, 0])
        assert max(np.abs(edge[:, 1] - on(near, edge[:, 2]) - add).max() for edge, add in zip(sides, shift)) < 0.01, depth
    refused("has to rise or fall all the way", lambda: Heights([[0, 1], [0.1, 0.5], [0, 0.8]]))
    for view, axis, way in (("front", 1, -1), ("back", 1, 1), ("side_pos_x", 0, 1), ("side_neg_x", 0, -1)):
        still, moved = (band(lock, **{**flat, "view": view}, sweep=amount).points[:, axis].mean() for amount in (0.0, 0.02))
        assert abs(moved - still - 0.02 * way) < 1e-6, view
    wide = [np.interp(0.75, edge[:, 2], edge[:, 0]) for cage in (plain, band(lock, tuck=[0.0, 0.01], **flat)) for edge in np.moveaxis(rows(cage)[::-1][:, [0, -1]], 1, 0)]
    assert np.allclose(np.sort(wide), [-0.0217, -0.0217, 0.07, 0.08], atol=1e-3), wide

    front = [np.array([[0, 1.0], [-0.02, 0.8], [0.03, 0.5]]), np.array([[0.09, 1.0], [0.08, 0.8], [0.03, 0.5]])]
    side = [np.array([[0.02, 0.9], [0.01, 0.7], [0.04, 0.5]]), np.array([[0.06, 0.9], [0.07, 0.7], [0.04, 0.5]])]
    for free, across, deep in zip(two_views(front, side), front, side):
        low = free[free[:, 2] < 0.9]
        assert free[0, 2] == 1.0 and max(np.abs(low[:, 0] - on(across, low[:, 2])).max(), np.abs(low[:, 1] - on(deep, low[:, 2])).max()) < 1e-6
    turned = [[line[::-1] for line in lines] for lines in (front, side)]
    assert all(line[0, 2] == 1.0 for line in two_views(*turned, [0.045, 0.05, 1.1]))
    half = np.append(np.linspace(0.04, 0.002, 30), np.full(10, 0.002))
    blunt = np.stack([np.stack([way * half, np.linspace(1, 0.5, 40)], axis=1) for way in (-1, 1)], axis=1)
    size = np.linalg.norm(np.diff(whetted(blunt, (False, True), 0.004), axis=1), axis=2).ravel()
    assert (np.diff(size) <= 1e-12).all() and abs(size[-1] - 0.2 * 0.004) < 1e-6 and np.allclose(size[:30], 2 * half[:30])


def mitten():
    a, b = np.array([0.182, 0.44]), np.array([0.209, 0.391])
    way = (b - a) / np.linalg.norm(b - a)
    side, turn = np.array([-way[1], way[0]]), np.linspace(0, np.pi, 14)[:, None]
    return np.vstack([[a + side * 0.016], b + 0.016 * (side * np.cos(turn) + way * np.sin(turn)), [a - side * 0.016]])


def kit():
    from shape_kit import cloth, edge_of, hoop, host, loft, raw, strip, swollen, tube

    rows = [[0.0, 0.3, -0.2, 0.2], [1.0, 0.3, -0.2, 0.2], [2.0, 0.3, -0.2, 0.2]]
    spelled = [[[0.3, 0, z], [0, -0.2, z], [-0.3, 0, z], [0, 0.2, z]] for z in (0.0, 1.0, 2.0)]
    for around in (8, 16, 32):
        solid = tube(rows, around, 6, start=True, end=True)
        expected = 0.3 * 0.2 * 2 * around / 2 * np.sin(2 * np.pi / around)
        assert usage(solid) == 0 and abs(volume(solid) - expected) < 1e-3 and not turned(solid) and square(solid), around
    beside = tube([[z, -0.3, 0.3, a, b] for z, _, a, b in rows], 32, 6, start=True, end=True)
    assert np.allclose(solid.points, beside.points) and np.allclose(solid.points, tube(spelled, 32, 6, start=True, end=True).points)
    assert np.allclose(np.sort(solid.points, axis=0), np.sort(tube(rows[::-1], 32, 6, start=True, end=True).points, axis=0), atol=1e-6)
    wall = tube(rows, 16, 6, thickness=0.02)
    assert usage(wall) == 0 and 0.055 < volume(wall) < 0.068, volume(wall)
    assert np.ptp(swollen(tube(rows, 32, 6), 0.05).points[:, 0]) > 0.69
    for end, z in (("start", 0.1), ("end", 1.9), ("bottom", 0.1), ("top", 1.9)):
        assert np.allclose(edge_of(tube(rows, 16, 6), end, 0.1)[:, 2], z)
        assert np.allclose(edge_of(tube(rows[::-1], 16, 6), {"start": "end", "end": "start"}.get(end, end), 0.1)[:, 2], z)
        rim = edge_of(loft([[z, -0.3, 0.3] for z in (0.0, 1.0, 2.0)], [[z, -0.2, 0.2] for z in (0.0, 1.0, 2.0)], thickness=0.02), end, 0.1)
        assert np.allclose(rim[:, 2], z) and np.allclose(rim[0], rim[-1]) and np.ptp(rim[:, 0]) > 0.59
        piping = strip(host(wall), rim, width=0.02, thickness=0.005, closed=True)
        assert usage(piping) == 0 and np.isfinite(piping.points).all() and np.ptp(piping.points[:, 0]) > 0.6
    for axis, order in (("x", [2, 1, 0]), ("y", [0, 2, 1])):
        lying = tube([[at, -0.3, 0.3, -0.2, 0.2] for at in (0.0, 1.0, 2.0)], 32, 6, start=True, end=True, axis=axis)
        assert usage(lying) == 0 and abs(volume(lying) - volume(solid)) < 1e-3 and not turned(lying)
        assert np.allclose(np.ptp(lying.points, axis=0)[order], [0.6, 0.4, 2.0], atol=0.01), axis
    refused("along x is", lambda: tube([[0, 1, 2, 3]] * 3, axis="x"))
    circle = np.array([[np.cos(t), 0.2, np.sin(t)] for t in np.linspace(0, 2 * np.pi, 49)])
    for line in (circle, circle[:-1], circle[::-1]):
        link = hoop(line, 0.1, 16)
        assert len(link.faces) == 48 * 16 and usage(link) == 0 and not turned(link) and abs(volume(link) - 2 * np.pi**2 * 0.01) < 0.01, volume(link)
    refused("rims of a tube", lambda: edge_of(wall, "left"))
    refused("takes a cloth", lambda: edge_of(swollen(wall, 0.01), "top"))
    page = [[[x, -0.2, z] for x in (-0.1, 0, 0.1)] for z in (1.0, 0.5, 0.0)]
    front, back = cloth(page, 5, 4, 0.02), cloth(page, 5, 4, 0.02, flip=True)
    assert usage(front) == 0 and front.points[:, 1].max() > -0.19 and back.points[:, 1].min() < -0.21
    assert np.allclose(edge_of(back, "bottom", 0.25)[:, 2], 0.25)
    own = raw([[0, 0, 0], [2, 0, 0], [2, 1, 0], [0, 1, 0]], [(0, 1, 2, 3)])
    assert np.allclose(own.uvs[0], [[0, 0], [2, 0], [2, 1], [0, 1]])


def check(scripts):
    sys.path.insert(0, scripts)
    from edge_flow import corner_angles
    from line_art import color_edges, enlarged, flowing
    from section_loft import ball, loft, mirrored, ring_stations, sheet
    from surface_parts import disc, fill, grade

    hollow = corner_angles(np.array([[[0, 0, 0], [1, 0, 0], [0.2, 0.2, 0], [0, 1, 0]]], float))[0][0]
    assert abs(hollow.sum() - 360) < 1e-6 and hollow[2] > 240, hollow
    stations = ring_stations(0, 1, 5, [[0.4, 0.3, 4]])
    zone = stations[(stations > 0.24) & (stations < 0.56)]
    assert np.allclose(zone, [0.25, 0.35, 0.45, 0.55]) and stations[0] == 0 and stations[-1] == 1
    straight = [[0, -0.3, 0.3], [2, -0.3, 0.3]], [[0, -0.2, 0.2], [2, -0.2, 0.2]]
    for around in (8, 16, 32):
        closed = loft(*straight, around=around, start="cap", end="cap")
        expected = 0.3 * 0.2 * 2 * around / 2 * np.sin(2 * np.pi / around)
        assert usage(closed) == 0 and abs(volume(closed) - expected) < 1e-3 and not turned(closed), around
        assert usage(loft(*straight, around=around)) == 2 * around
    bent = loft(
        [[0, -0.1, 0.1], [1.4, -0.06, 0.06]], [[0, -0.1, 0.1], [1.4, -0.06, 0.06]], path=[[0, 0, 2], [0.3, 0, 1.4], [0.4, -0.2, 0.7]],
        around=12, round_start=0.08, round_end=0.05,
    )
    assert usage(bent) == 0 and volume(bent) > 0 and not turned(bent)
    solid = ball([0, 0, 0], [0.1, 0.2, 0.3], 12)
    assert usage(solid) == 0 and abs(volume(solid) / (4 / 3 * np.pi * 0.006) - 1) < 0.05
    assert volume(mirrored(bent)) > 0 and turned(mirrored(bent)) == len(bent.faces) and not turned(mirrored(bent, own_uvs=True))
    border = np.array([[-0.2, 0.9], [-0.05, 0.87], [0.04, 0.8], [0.06, 0.7], [0.05, 0.6], [0.09, 0.5], [0.2, 0.46]])
    hung = loft(*straight, around=48, rings=16, lower=(1, border))
    fine = np.stack([np.interp(np.linspace(0, 6, 3000), np.arange(7), border[:, k]) for k in (0, 1)], axis=1)
    off = np.linalg.norm(hung.points[:48, None, 1:] - fine[None], axis=2).min(axis=1).max()
    assert usage(hung) == 96 and off < 1e-3 and square(hung), (off, corner_angles(hung.points[np.array(hung.faces)])[0].min())
    page = [[[x, -0.2, z] for x in (-0.1, 0, 0.1)] for z in (1.0, 0.5, 0.0)]
    flat, thick = sheet(page, 5, 4), sheet(page, 5, 4, 0.02)
    first = flat.points[list(flat.faces[0])]
    assert np.cross(first[2] - first[0], first[3] - first[1])[1] < 0 and usage(flat) == 14
    assert usage(thick) == 0 and abs(volume(thick) - 0.004) < 1e-6 and not turned(thick)

    drawn = json.loads(DOLL.read_text(encoding="utf-8"))["front"]
    eye, lash, brow = (drawn[name]["points"] for name in ("Eye", "Lash", "Brow"))
    for name, outline, corners in (
        ("shoulder", SHOULDER, 2), ("disc", disc([0, 0], 1, 48), 0), ("eye", eye, 2), ("lash", lash, 2), ("brow", brow, 2), ("mitten", mitten(), 2),
        ("triangle", [[0, 0], [1, 0], [0.5, 0.9]], 3), ("square", [[0, 0], [1, 0], [1, 1], [0, 1]], 4), ("house", [[0, 0], [1, 0], [1, 0.7], [0.5, 1.1], [0, 0.7]], 5),
    ):
        outline = np.asarray(outline, float)
        points, faces, _, rim, hard = fill(outline, (0.04 if name == "shoulder" else 0.05) * np.linalg.norm(np.diff(np.vstack([outline, outline[:1]]), axis=0), axis=1).sum(), 30)
        size = sum(spin(points[f[2]] - points[f[0]], points[f[3]] - points[f[1]]) for f in faces) / 2
        whole = spin(outline, np.roll(outline, -1, axis=0)).sum() / 2
        assert grade(points, faces)[0] > 20 and abs(size / abs(whole) - 1) < 0.06 and all(len(f) == 4 for f in faces), (name, grade(points, faces), size, whole)
        assert corners != 0 or not hard.any(), name
    locks()
    kit()

    noise = np.random.default_rng(5).uniform(-0.04, 0.04, (10, 2))
    ring, bent = flowing((disc([0, 0], 1, 10) + noise) * 9, True, None, 0.5)
    assert not len(bent) and np.allclose(ring[0], ring[-1]) and np.abs(np.hypot(*ring.T) / 9 - 1).max() < 0.08
    assert len(flowing([[0, 0], [9, 0], [9, 9], [0, 9]], True, None, 0.5)[1]) == 3
    line = flowing([[0, 0], [0.4, 50], [-1.5, 53], [0, 56], [4, 58], [8, 56]], False, None, 0.5)[0]
    assert np.abs(line[line[:, 1] < 50, 0]).max() < 1.6
    v, u = (np.mgrid[0:112, 0:112] + 0.5) / 4
    small = np.where((np.hypot(u - 14, v - 14) < 2.9)[..., None], (0.1, 0.12, 0.2), np.where((np.hypot(u - 14, v - 14) < 7)[..., None], (0.25, 0.5, 0.7), (0.95, 0.95, 0.96)))
    small = small.reshape(28, 4, 28, 4, 3).mean(axis=(1, 3))
    edges = [np.hypot(*(line / 3 - 14).T) for line in color_edges(enlarged(small, 3), 1.65, 0.007, 0.017, 9)]
    assert sorted(len(r) > 6 and (round(float(r.mean())), np.ptp(r) < 1) for r in edges) == [(3, True), (7, True)], [(len(r), r.mean(), np.ptp(r)) for r in edges]


def column(name, collection, stations, around):
    points = [(0.05 * np.cos(a), 0.05 * np.sin(a), z) for z in stations for a in 2 * np.pi * np.arange(around) / around]
    faces = [
        (i * around + j, i * around + (j + 1) % around, (i + 1) * around + (j + 1) % around, (i + 1) * around + j)
        for i in range(len(stations) - 1) for j in range(around)
    ]
    add(name, collection, points, faces)


def add(name, collection, points, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(map(float, p)) for p in points], [], faces)
    group = bpy.data.collections.get(collection)
    if group is None:
        group = bpy.data.collections.new(collection)
        bpy.context.scene.collection.children.link(group)
    group.objects.link(bpy.data.objects.new(name, mesh))


def scenes(root, scripts):
    sys.path.insert(0, scripts)
    from section_loft import ball, sheet

    column("High", "High", np.linspace(0, 1, 161), 48)
    column("Even", "Even", [0, 0.44, 0.48, 0.52, 0.56, 1], 12)
    column("Shifted", "Shifted", [0, 0.38, 0.42, 0.46, 0.5, 1], 12)
    column("Single", "Single", [0, 0.5, 1], 12)
    joint = {"name": "Elbow", "from": [0, 0, 0], "at": [0, 0, 0.5], "to": [0, 0, 1], "axis": [1, 0, 0], "degrees": 110}
    (root / "joints.json").write_text(json.dumps([joint]), encoding="utf-8")
    good = ball([1, 0, 0], 0.1, 4)
    add("Good", "Sound", good.points, good.faces)
    add("Inward", "Sound", good.points + [0.5, 0, 0], [f[::-1] for f in good.faces])
    flag = sheet([[[x, 0.0, z] for x in (2.0, 2.2)] for z in (0.2, 0.0)], 4, 4)
    add("Flag", "Sound", flag.points, flag.faces)
    fold = np.array([[0, 0, 0], [0.2, 0, 0], [0.2, 0, 0.2], [0, 0, 0.2], [0.1, -0.1, 0.05], [0.1, 0.1, 0.05], [0.1, 0.1, 0.15], [0.1, -0.1, 0.15], [0.3, 0.1, 0.05], [0.3, 0.1, 0.15]])
    add("Folded", "Sound", fold + [2.5, 0, 0], [(0, 1, 2, 3), (4, 5, 6, 7), (5, 8, 9, 6), (1, 8, 9, 2)])
    turn = 2 * np.pi * np.arange(12) / 12
    rings = np.concatenate([np.stack([4 + r * np.cos(turn), 0.02 * np.cos(3 * turn), r * np.sin(turn)], axis=1) for r in (0.04, 0.06, 0.08, 0.1)])
    add("Socket", "Sound", rings, [(12 * k + i, 12 * k + 12 + i, 12 * k + 12 + (i + 1) % 12, 12 * k + (i + 1) % 12) for k in range(3) for i in range(12)])
    add("Fan", "Sound", np.vstack([rings[:12] + [0.5, 0, 0], [[4.5, -0.03, 0]]]), [(i, (i + 1) % 12, 12) for i in range(12)])
    pair = np.concatenate([good.points + [3.2, 0, 0], good.points + [3.32, 0, 0]])
    add("Overlapping", "Sound", pair, good.faces + [tuple(i + len(good.points) for i in f) for f in good.faces])
    bpy.ops.wm.save_as_mainfile(filepath=str(root / "scenes.blend"))


def main():
    mode, root, scripts = sys.argv[sys.argv.index("--") + 1 :][:3]
    root = Path(root)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if mode == "tables":
        return tables(root)
    draw(root)
    check(scripts)
    scenes(root, scripts)


if __name__ == "__main__":
    main()
