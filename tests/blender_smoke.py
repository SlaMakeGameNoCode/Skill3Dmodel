"""Exercise both Blender entry points in disposable background sessions."""

import csv
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "skills" / "blender-character-modeling"
SCRIPTS = Path(os.environ.get("SKILL_DIR", DEFAULT)).resolve() / "scripts"
FIXTURE = ROOT / "tests" / "blender_fixture.py"
BLENDER = os.environ.get("BLENDER_BIN", "blender")


def blender(script, *args, scene=None, fail=False):
    cmd = [BLENDER, "--background", "--factory-startup", "--disable-autoexec"]
    if scene:
        cmd.append(str(scene))
    cmd.extend(["--python-exit-code", "1", "--python", str(script), "--", *map(str, args)])
    proc = subprocess.run(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False, timeout=180
    )
    if fail != (proc.returncode != 0):
        raise RuntimeError(f"Unexpected Blender status {proc.returncode}\n{proc.stdout[-4000:]}")


def digest(path):
    return hashlib.sha256(path.read_bytes()).digest()


def test(root):
    source = root / "input.blend"
    stage = root / "stage.blend"
    review = root / "review"
    blender(FIXTURE, "create", root, SCRIPTS)
    original = digest(source)
    stage_script = SCRIPTS / "reference_stage.py"
    stage_args = [
        "--front",
        ROOT / "examples/front.json",
        "--profile",
        ROOT / "examples/profile.json",
        "--front-image",
        root / "front.png",
        "--profile-facing",
        "right",
        "--out",
        stage,
    ]
    blender(stage_script, *stage_args)
    saved_stage = digest(stage)
    blender(stage_script, *stage_args, fail=True)
    assert digest(stage) == saved_stage
    blender(
        stage_script,
        "--front",
        ROOT / "examples/front.json",
        "--out",
        root / "blocked.blend",
        scene=source,
        fail=True,
    )
    assert not (root / "blocked.blend").exists()
    (root / "front.png").unlink()

    review_script = SCRIPTS / "blender_review.py"
    scope = ["--scene", "Model", "--collection", "Character"]
    blender(
        review_script,
        *scope,
        "--out",
        review,
        "--frame",
        "1",
        "--clay",
        "--size",
        "96",
        "--uv-domain",
        "^Skin$",
        "--uv-layer",
        "Atlas",
        "--bake-mask",
        root / "hits.png",
        "--target-tris",
        "50",
        scene=source,
    )
    report = json.loads((review / "report.json").read_text(encoding="utf-8"))
    assert len(report["clay_views"]) == 5
    assert sorted(report["clay_views"]) == sorted(p.name for p in review.glob("*.png"))
    assert not report["framing"]["possible_crop"]
    assert [row["name"] for row in report["objects"]] == ["Cage", "Panel", "Stack"]
    assert report["objects"][0]["shape_keys"]["Lift"] == 0.5
    totals = report["totals"]
    assert totals["meshes"] == 3 and totals["without_base_render_uv"] == 1
    assert totals["base_triangles"] == 15 and totals["evaluated_triangles"] == 51
    assert totals["base_uv_negative_orientation"] == 1 and totals["boundary_edges"] == 7
    assert all(abs(a - b) < 1e-5 for a, b in zip(report["world_bounds"][1], [1.0, 0.75, 2.5]))
    assert totals["different_modifier_settings"] == 1
    assert report["uv_overlap"]["positive_area_pairs"] == 1
    assert sorted(e["object"] for e in report["uv_overlap"]["examples"][0]) == ["Panel", "Stack"]
    low = report["low_poly"]
    assert low["delta_triangles"] == 1 and low["objects_without_base_uv"] == ["Cage"]
    assert low["totals"]["base_quads"] == 6 and low["totals"]["evaluated_quads"] == 24
    assert low["totals"]["evaluated_tri_faces"] == 3 and low["totals"]["non_manifold_edges"] == 7
    assert low["totals"]["base_uv_islands"] == 2
    with (review / "parts.csv").open(encoding="utf-8-sig", newline="") as fp:
        parts = list(csv.DictReader(fp))
    assert len(parts) == 3 and sum(int(row["evaluated_triangles"]) for row in parts) == 51
    hits = report["uv_overlap"]["bake_coverage"]
    assert hits["resolution"] == [8, 4] and hits["hit_texels"] == 31
    assert hits["missed_texels"] == 1 and hits["hits_outside_uv"] == 0
    assert hits["objects"] == [
        {"name": "Panel", "expected_texels": 32, "missed_texels": 1},
        {"name": "Stack", "expected_texels": 16, "missed_texels": 1},
    ]

    rerun = root / "moved"
    blender(
        review_script,
        *scope,
        "--frame",
        "2",
        "--include",
        "Cage|Panel",
        "--exclude",
        "Panel",
        "--exclude-modifier",
        "^Preview$",
        "--framing",
        review / "report.json",
        "--out",
        rerun,
        scene=source,
    )
    moved = json.loads((rerun / "report.json").read_text(encoding="utf-8"))
    assert "low_poly" not in moved and not (rerun / "parts.csv").exists()
    assert moved["totals"]["meshes"] == 1 and moved["framing"]["possible_crop"]
    assert moved["totals"]["evaluated_triangles"] == 12
    assert moved["suppressed"]["muted_visibility_drivers"] == 1
    assert moved["framing"]["center"] == report["framing"]["center"]
    assert moved["framing"]["ortho_scale"] == report["framing"]["ortho_scale"]
    assert abs(moved["world_bounds"][1][0] - 5.0) < 1e-5
    blender(review_script, *scope, "--out", review, scene=source, fail=True)
    rejected = root / "invalid"
    blender(review_script, *scope, "--out", rejected, "--target-tris", "0", scene=source, fail=True)
    blender(review_script, *scope, "--out", rejected, "--bake-mask", root / "hits.png", scene=source, fail=True)
    assert not rejected.exists()
    blender(
        review_script, *scope, "--out", root / "empty", "--include", "^Missing$", scene=source, fail=True
    )
    assert digest(source) == original
    blender(FIXTURE, "verify", root, SCRIPTS, scene=stage)
    print(
        f"Blender {report['blender_version']} passed stage, mesh, UV, bake mask, quad loop, "
        "clay and source integrity checks."
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run tests with Python assertions enabled.")
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".smoke-") as temporary:
        test(Path(temporary))
