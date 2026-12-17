"""Run with python3 -m unittest discover -s tests -v. No Blender required."""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "skills" / "blender-character-modeling"
SCRIPTS = Path(os.environ.get("SKILL_DIR", DEFAULT)).resolve() / "scripts"
sys.path.insert(0, str(SCRIPTS))
import reference_stage as stage
import view_checks as checks

MEANS = "frame,count,baseline_mae,candidate_mae\n"
POINTS = "frame,point,reference_y,baseline_y,candidate_y\n"


class Partitions(unittest.TestCase):
    def test_guard_wraps_and_deduplicates(self):
        plan = checks.partition(12, ["1:2", "2:3", "10"], 1, True)
        self.assertEqual(plan["holdout"], [1, 2, 3, 10])
        self.assertEqual(plan["buffer"], [4, 9, 11, 12])
        self.assertEqual(plan["fit"], [5, 6, 7, 8])

    def test_boundary_behavior_against_distances(self):
        for n in range(2, 16):
            for loop in (False, True):
                for frame in range(1, n + 1):
                    for guard in range(n):
                        distances = [abs(f - frame) for f in range(1, n + 1)]
                        if loop:
                            distances = [min(d, n - d) for d in distances]
                        expected = [i for i, d in enumerate(distances, 1) if d > guard]
                        if expected:
                            plan = checks.partition(n, [str(frame)], guard, loop)
                            self.assertEqual(plan["fit"], expected)
                            self.assertEqual(len(plan["buffer"]), n - 1 - len(expected))
                        else:
                            with self.assertRaises(ValueError):
                                checks.partition(n, [str(frame)], guard, loop)

    def test_two_reserved_arcs(self):
        plan = checks.partition(360, ["76:106", "236:266"], 6, True)
        self.assertEqual([len(plan[k]) for k in ("fit", "buffer", "holdout")], [274, 24, 62])

    def test_bad_intervals(self):
        for x in ([], ["0"], ["-1"], ["3:2"], ["1:9"], ["1:x"], ["1:8"], "2"):
            with self.subTest(x=x), self.assertRaises(ValueError):
                checks.partition(8, x)
        with self.assertRaises(ValueError):
            checks.partition(8, ["1"], -1)

    def test_cli_and_no_clobber(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "plan.json"
            command = [sys.executable, str(SCRIPTS / "view_checks.py")]
            split = command + [
                "split",
                "--frames",
                "8",
                "--holdout",
                "3:4",
                "--guard",
                "1",
                "--output",
                str(path),
            ]
            subprocess.run(split, check=True, capture_output=True)
            original = path.read_bytes()
            self.assertNotEqual(subprocess.run(split, capture_output=True, check=False).returncode, 0)
            self.assertEqual(original, path.read_bytes())
            score = subprocess.check_output(
                command + ["score", str(ROOT / "examples/contours.csv"), "--plan", str(path)]
            )
            self.assertEqual(json.loads(score)["regressed_frames"], [4])
            obj = checks.read_plan(path)
            obj["fit"].append(3)
            path.write_text(json.dumps(obj), encoding="utf-8")
            with self.assertRaises(ValueError):
                checks.read_plan(path)


class Contours(unittest.TestCase):
    def test_raw_and_means_agree_with_unequal_sample_counts(self):
        plan = checks.partition(8, ["3:4"], 1)
        with (ROOT / "examples/contours.csv").open(encoding="utf-8") as f:
            raw = checks.score(f, plan)
        means = checks.score(io.StringIO(MEANS + "3,3,4,1\n4,1,1,2\n"), plan)
        self.assertEqual(means, raw)
        self.assertEqual((raw["frames"], raw["points"]), (2, 4))
        self.assertEqual((raw["baseline_mae"], raw["candidate_mae"]), (3.25, 1.25))
        self.assertEqual(raw["regressed_frames"], [4])
        self.assertEqual(raw["worst_candidate"]["count"], 1)

    def test_zero_baseline(self):
        result = checks.score(io.StringIO(POINTS + "1,x,1,1,2\n"))
        self.assertIsNone(result["reduction_percent"])
        self.assertEqual(result["regressed_frames"], [1])

    def test_invalid_observations(self):
        for sample in (
            POINTS,
            MEANS + "3,2,-1,0\n",
            MEANS + "3,0,1,0\n",
            MEANS + "3,1,1,nan\n",
            MEANS + "3,1,1,1\n3,2,2,2\n",
            POINTS + "1,x,0,1,2\n1, x ,0,1,1\n",
            POINTS + "1,,0,1,2\n",
            POINTS + "1,x,0,1\n",
            POINTS + "1,x,0,1,2,3\n",
            POINTS + "1,x,inf,1,2\n",
            "frame,point,point,baseline_y,candidate_y\n",
        ):
            with self.subTest(sample=sample), self.assertRaises(ValueError):
                checks.score(io.StringIO(sample))

    def test_incomplete_and_out_of_range(self):
        plan = checks.partition(8, ["3:4"])
        for sample in ("3,1,1,2\n", "3,1,1,2\n4,1,1,2\n9,1,1,2\n"):
            with self.assertRaises(ValueError):
                checks.score(io.StringIO(MEANS + sample), plan)


class Guides(unittest.TestCase):
    def test_proportions_and_inference(self):
        s = stage.read_sheet(ROOT / "examples/front.json")
        self.assertEqual(stage.normalize(s, 400, 1140), (0, 0))
        self.assertEqual(stage.normalize(s, 400, 60), (0, 1))
        result = stage.measurements(s)
        self.assertIn("Crown", result["inferred"])
        self.assertAlmostEqual(result["horizontal_spans_over_height"]["Hair width"], 180 / 1080)
        self.assertAlmostEqual(result["horizontal_spans_over_height"]["Shoulder shell"], 304 / 1080)

    def test_malformed_sheets(self):
        source = stage.read_sheet(ROOT / "examples/front.json")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "sheet.json"
            for changes in (
                {"image_size": [80]},
                {"image_size": [False, 1200]},
                {"ground_y": 60},
                {"axis_x": -1},
                {"axis_x": float("nan")},
                {"missing": []},
                {"landmarks": {"Tip": [801, 60]}},
                {"inferred": ["Unknown"]},
                {"spans": {"Width": ["Chin", "Chin"]}},
                {"spans": {"Width": ["Chin", "Ghost"]}},
            ):
                path.write_text(json.dumps({**source, **changes}), encoding="utf-8")
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    stage.read_sheet(path)


if __name__ == "__main__":
    unittest.main()
