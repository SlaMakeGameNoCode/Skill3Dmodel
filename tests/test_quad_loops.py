"""Topology invariants for the low-poly examples, without Blender."""

import math
import os
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "skills" / "blender-character-modeling"
sys.path.insert(0, str(Path(os.environ.get("SKILL_DIR", DEFAULT)) / "scripts"))
from quad_loops import orb, shell


def ring(z):
    return [(math.cos(i * math.pi / 4), math.sin(i * math.pi / 4), z) for i in range(8)]


class Loops(unittest.TestCase):
    def closed(self, verts, faces, characteristic):
        edges = Counter()
        for row in faces:
            self.assertEqual(len(row), 4)
            self.assertEqual(len({verts[i] for i in row}), 4)
            edges.update(zip(row, row[1:] + row[:1]))
        self.assertEqual(len(verts) - len(edges) // 2 + len(faces), characteristic)
        for (u, v), count in edges.items():
            self.assertEqual(count, 1)
            self.assertEqual(edges[v, u], 1)

    def test_orb_budget_and_caps(self):
        for segments, bands, tris in [(12, 6, 120), (10, 5, 80), (8, 5, 64), (8, 3, 32)]:
            verts, faces = orb(segments, bands)
            self.closed(verts, faces, 2)
            self.assertEqual(2 * len(faces), tris)
            for center in (len(verts) - 2, len(verts) - 1):
                caps = [face for face in faces if center in face]
                self.assertEqual(len(caps), segments // 2)
                self.assertTrue(all(face[0] == center for face in caps))
            for point in verts:
                self.assertAlmostEqual(math.dist(point, (0, 0, 0)), 1.0)

    def test_open_and_closed_paths(self):
        verts, faces = shell([ring(0), ring(1)])
        self.assertEqual((len(verts), len(faces)), (16, 8))
        self.assertEqual(faces[-1], (7, 0, 8, 15))
        path = []
        for i in range(10):
            angle = math.tau * i / 10
            path.append([
                ((3 + x) * math.cos(angle), (3 + x) * math.sin(angle), -y) for x, y, _ in ring(0)
            ])
        verts, faces = shell(path, cyclic=True)
        self.closed(verts, faces, 0)
        self.assertEqual(len(faces), 80)

    def test_invalid_strips(self):
        for bad in [[], [ring(0)], [ring(1), ring(0)[:-1]], [ring(1), ring(1)],
                    [ring(0), ring(math.inf)], [ring(0), [ring(1)[0]] * 8]]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                shell(bad)
        with self.assertRaises(ValueError):
            shell([ring(0), ring(1), ring(2)], cyclic=True, poles=[(0, 0, -1), (0, 0, 3)])
        with self.assertRaises(ValueError):
            shell([ring(0), ring(1), ring(0)], cyclic=True)
        for bad in [(7, 6), (8, 2), (8, 4.5), (0, 5)]:
            with self.assertRaises(ValueError):
                orb(*bad)


if __name__ == "__main__":
    unittest.main()
