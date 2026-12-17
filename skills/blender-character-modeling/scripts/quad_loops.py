"""Build ordered quad strips and pole caps. Returns (vertices, faces) for Mesh.from_pydata."""

from math import cos, isfinite, pi, sin, tau


def point(xyz):
    coords = tuple(map(float, xyz))
    if len(coords) != 3 or not all(map(isfinite, coords)):
        raise ValueError("Expected a finite XYZ position")
    return coords


def shell(rings, *, poles=None, cyclic=False):
    """Connect matching rings. Viewed from the end, each runs counterclockwise.

    Omit poles for open ends, give two pole points for closed ends or use
    cyclic=True for a closed path. Supply each perimeter and path sample once.
    """
    rows = [[point(v) for v in row] for row in rings]
    if len(rows) < (3 if cyclic else 2):
        raise ValueError("Supply at least two rings, or three for a cyclic path")
    n = len(rows[0])
    if n < 3 or any(len(row) != n or len(set(row)) != n for row in rows):
        raise ValueError("Every ring needs the same count of distinct points, at least three")
    verts = [v for row in rows for v in row]
    count = len(verts)
    faces = []
    for a in range(0, count if cyclic else count - n, n):
        b = (a + n) % count
        for i in range(n):
            j = (i + 1) % n
            faces.append((a + i, a + j, b + j, b + i))
    if poles is not None:
        if cyclic or n % 2 or len(poles) != 2:
            raise ValueError("Two caps need an open path and even ring size")
        for end, pole in enumerate(poles):
            center = len(verts)
            verts.append(point(pole))
            offset, step = (count - n, 1) if end else (0, -1)
            for i in range(0, n, 2):
                # Fixed splits corner 0 to 2. Both resulting triangles share the pole.
                rim = [offset + (step * (i + j)) % n for j in range(3)]
                faces.append((center, *rim))
    for a, b, c, d in faces:
        if len({verts[a], verts[b], verts[c], verts[d]}) != 4:
            raise ValueError("Coincident corners. Check poles, repeated rings and path closure.")
    return verts, faces


def orb(segments=12, bands=6):
    """Unit sphere with bands measured from pole to pole, using paired quad caps."""
    if type(segments) is not int or segments < 4 or segments % 2:
        raise ValueError("Use an even number of segments, at least four")
    if type(bands) is not int or bands < 3:
        raise ValueError("Use at least three latitude bands")
    angles = [tau * i / segments for i in range(segments)]
    rings = []
    for j in range(1, bands):
        phi = pi * (j / bands - 0.5)
        r, z = cos(phi), sin(phi)
        rings.append([(r * cos(a), r * sin(a), z) for a in angles])
    return shell(rings, poles=[(0, 0, -1), (0, 0, 1)])
