"""Exercise both Blender entry points in disposable background sessions."""

import csv
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
DEFAULT = ROOT / "skills" / "blender-character-modeling"
SCRIPTS = Path(os.environ.get("SKILL_DIR", DEFAULT)).resolve() / "scripts"
FIXTURE = TESTS / "blender_fixture.py"
BODY = TESTS / "blender_body.py"
OUTLINE = TESTS / "blender_outline.py"
BUILD = TESTS / "blender_build.py"
FACES = TESTS / "blender_faces.py"
KNOWN = TESTS / "known_codes.py"
CODES = Path(tempfile.gettempdir()) / f"codes-{os.getpid()}.txt"
DOLL = SCRIPTS.parent / "references" / "doll"
DRESSED = SCRIPTS.parent / "references" / "cheongsam"
FAULTS = ("flow_other_faces", "flow_high_poles", "flow_skewed_quads", "flow_stretched_quads", "crossing_pairs", "inside_out_shells")
BLENDER = os.environ.get("BLENDER_BIN", "blender")
WEIGHTS = os.environ.get("GNM_BODY_WEIGHTS")
sys.path.insert(0, str(SCRIPTS))
import steps


def blender(script, *args, scene=None, fail=False, limit=240):
    cmd = [BLENDER, "--background", "--factory-startup", "--disable-autoexec"]
    if scene:
        cmd.append(str(scene))
    cmd.extend(["--python-exit-code", "1", "--python", str(KNOWN), "--python", str(script), "--", *map(str, args)])
    proc = subprocess.run(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", check=False, timeout=limit,
        env={**os.environ, "SKILL": str(SCRIPTS.parent), "CODES": str(CODES)},
    )
    if fail != (proc.returncode != 0):
        raise RuntimeError(f"Unexpected Blender status {proc.returncode}\n{proc.stdout[-4000:]}")
    return proc.stdout


def tool(root, script, name, *options, scene=None, fail=False):
    out = root / name
    blender(SCRIPTS / f"{script}.py", *options, "--out", out, scene=scene, fail=fail)
    report = out / "report.json"
    return json.loads(report.read_text(encoding="utf-8")) if report.exists() and not fail else None


def together(*jobs):
    with ThreadPoolExecutor(max_workers=4) as pool:
        return [job.result() for job in [pool.submit(job) for job in jobs]]


def digest(path):
    return hashlib.sha256(path.read_bytes()).digest()


def test_review(root):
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
    assert len(report["clay_views"]) == 7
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
    blender(review_script, *scope, "--out", rejected, "--wire", scene=source, fail=True)
    assert not rejected.exists()
    wired = root / "wired"
    options = ["--include", "^Cage$", "--edge-flow", "--clay", "--wire"]
    blender(review_script, *scope, "--frame", "1", "--out", wired, *options, "--size", "96", scene=source)
    flow = json.loads((wired / "report.json").read_text(encoding="utf-8"))
    assert flow["totals"]["flow_quads"] == 6 and flow["totals"]["flow_skewed_quads"] == 0
    assert flow["objects"][0]["edge_flow"]["poles"] == {"3": 8}
    assert digest(source) == original
    blender(FIXTURE, "verify", root, SCRIPTS, scene=stage)
    return report["blender_version"]


def test_outline(root):
    blender(OUTLINE, root)
    scene = root / "outline.blend"
    original = digest(scene)

    def compare(name, *options, view="front", image=None, fail=False):
        out = root / ("outline-" + name)
        request = ["--sheet", root / "outline.json", "--image", root / f"{image or name}.png", "--view", view]
        request += ["--height", "2", "--exclude", "^Stray$", "--out", out, *options]
        blender(SCRIPTS / "silhouette_check.py", *request, scene=scene, fail=fail)
        return None if fail else json.loads((out / "report.json").read_text(encoding="utf-8"))

    for name, options in (
        ("plain", []),
        ("clear", []),
        ("drawn", ["--mask"]),
        ("ruled", ["--guide-rows", "120:123", "--ignore", "165", "265", "200", "300"]),
        ("shadow", []),
    ):
        exact = compare(name, *options)
        assert exact["overlap"] == 1 and not exact["worst"], name
        assert exact["best_fit"]["shift_px"] == [0, 0] and exact["best_fit"]["scale"] == 1, name
        assert exact["bounds_px"]["reference"] == [60, 40, 150, 240], name
    assert compare("kept", "--keep-shadow", image="shadow")["overlap"] < 0.95
    assert compare("handle")["overlap"] < 0.87
    assert compare("opened", "--gap", "135", "175", image="handle")["overlap"] == round(12600 / 13200, 4)
    compare("no-gap", "--gap", "90", "175", image="handle", fail=True)

    def studied(name, **options):
        return blender(SCRIPTS / "study_sheet.py", "--views", root / f"{name}.json", "--height", "2", "--only-sheet", "--out", root / f"study-{name}", **options)

    said = studied("closed", fail=True)
    assert "front [137, 175], 1400 px" in said and not (root / "study-closed").exists(), said
    said = studied("opened")
    assert "Step 1:" in said and (root / "study-opened" / "plan.json").is_file() and (root / "items.md").is_file(), said
    assert compare("back", view="back")["overlap"] == 1
    assert compare("wrong-side", view="back", image="plain")["overlap"] < 0.95
    moved = compare("moved")
    assert moved["overlap"] < 0.9 and moved["edge_px"]["median"] >= 5
    fit = {"shift_px": [5, -7], "scale": 1.0, "overlap": 1.0, "height": 2.0, "axis_x": 95, "ground_y": 233}
    assert moved["best_fit"] == fit
    large = compare("large", "--height", "1.96", image="plain")
    assert large["best_fit"]["scale"] == 0.98 and large["best_fit"]["height"] == 2
    assert large["best_fit"]["overlap"] > large["overlap"] + 0.01
    lump = compare("lump")
    assert 0.97 < lump["overlap"] < 1 and lump["best_fit"]["shift_px"] == [0, 0]
    assert {cell["kind"] for cell in lump["worst"]} == {"missing"}
    assert sum(cell["pixels"] for cell in lump["worst"]) == 240
    assert all(0.3 < cell["model"]["x"] < 0.42 and 0.7 < cell["model"]["z"] < 0.9 for cell in lump["worst"])
    cropped = compare("cropped", "--crop", "50", "30", "200", "300", image="plain")
    assert cropped["overlap"] == 1 and cropped["bounds_px"]["model"] == [60, 40, 150, 240]
    compare("plain", fail=True)
    compare("beyond", "--crop", "50", "30", "201", "300", image="plain", fail=True)
    assert not (root / "outline-beyond").exists() and digest(scene) == original


def test_body(root):
    script = SCRIPTS / "parametric_body.py"
    blender(BODY, "check", root, SCRIPTS, *([WEIGHTS] if WEIGHTS else []))
    checksum = (root / "body.sha256").read_text(encoding="utf-8")
    target = root / "body.blend"
    request = ["--weights", root / "small.npz", "--spec", root / "body.json", "--rig", "--out", target]
    blender(script, *request, fail=True)
    assert not target.exists()
    blender(script, *request, "--sha256", checksum)
    saved = digest(target)
    blender(script, *request, "--sha256", checksum, fail=True)
    assert digest(target) == saved
    blender(BODY, "verify", root, SCRIPTS, scene=target)


def test_build(root):
    def view(name):
        side = "front" if name == "front" else "side_pos_x"
        return ["--sheet", root / f"{name}.json", "--image", root / f"{name}.png", "--view", side, "--height", "2"]

    blender(BUILD, "draw", root, SCRIPTS)
    rows = ["--rows", "48:264:8", "--rows", "271:271:1"]
    limb = ["178.8", "90", "229.2", "188", "7"]
    tool(root, "measure_sheet", "measured-front", *view("front"), *rows, "--trace", "Body", "120")
    tool(root, "measure_sheet", "measured-side", *view("side"), *rows, "--trace", "Body", "110")
    tool(root, "measure_sheet", "measured-colors", *view("front"), "--rows", "51:269:9", "--split", "0.2")
    tool(root, "measure_sheet", "measured-limb", *view("front"), "--along", *limb, "--split", "0.2")
    tool(root, "measure_sheet", "measured-grid", *view("front"), "--grid", "0.2")
    tool(root, "measure_sheet", "rejected", *view("front"), "--rows", "51:269:9", "--grid", "0.2", fail=True)
    blender(BUILD, "tables", root, SCRIPTS)

    stage = root / "scenes.blend"
    found = tool(root, "blender_review", "sound", "--collection", "Sound", "--soundness", "--edge-flow", scene=stage)
    rows = {row["name"]: {k: v for k, v in row["soundness"].items() if k != "examples"} for row in found["objects"]}
    clean = {"shells": 1, "crossing_pairs": 0, "crossing_shells": 0, "inside_out_shells": 0, "one_sided_shells": 0}
    assert rows["Good"] == clean and rows["Inward"] == {**clean, "inside_out_shells": 1}
    assert rows["Flag"] == {**clean, "one_sided_shells": 1}
    assert rows["Folded"]["crossing_pairs"] >= 1 and rows["Folded"]["shells"] == 1
    assert rows["Overlapping"] == {**clean, "shells": 2, "crossing_shells": 1}
    flows = {row["name"]: row["edge_flow"] for row in found["objects"]}
    assert [(rim["points"], rim["rings"]) for rim in flows["Socket"]["openings"]] == [(12, 3), (12, 3)]
    assert flows["Fan"]["high_poles"] == 1 and flows["Fan"]["other_faces"] == 12 and flows["Good"]["high_poles"] == 0
    gaps = {}
    for name in ("Even", "Shifted", "Single"):
        bend = ["--high", "High", "--low", name, "--joints", root / "joints.json"]
        gaps[name] = tool(root, "bend_check", f"bent-{name}", *bend, scene=stage)["joints"][0]
    assert gaps["Even"]["rings_now"] == [-0.06, -0.02, 0.02, 0.06] and gaps["Single"]["rings_now"] == [0]
    assert gaps["Even"]["straight"] == gaps["Shifted"]["straight"] < 0.002
    assert 2 * gaps["Even"]["full"]["max"] < min(gaps["Shifted"]["full"]["max"], gaps["Single"]["full"]["max"])
    advice = gaps["Shifted"]["rings_advised"]
    assert abs(sum(advice["4"]["offsets"])) < 1e-3 and advice["5"]["expected_error"] < advice["3"]["expected_error"]
    still = tool(root, "bend_check", "played", "--high", "High", "--low", "Even", "--frames", "1:2", scene=stage)["frames"]
    assert [row["frame"] for row in still] == [1, 2] and all(row["max"] < 0.002 for row in still)
    tool(root, "bend_check", "unasked", "--high", "High", "--low", "Even", scene=stage, fail=True)


def test_angled(root):
    place = root / "doll"
    shutil.copytree(DOLL, place)
    views = json.loads((place / "views.json").read_text(encoding="utf-8"))
    study = lambda **options: blender(SCRIPTS / "study_sheet.py", "--views", place / "views.json", "--height", "1", "--out", place / "study", **options)
    assert "Which other pictures of this character were you given" in study(fail=True) and not (place / "study").exists()
    views.append({"name": "pose", "view": "other", "image": "front.png", "crop": [60, 20, 360, 260], "turn": 20, "eye": [210, 130], "chin": [216, 198]})
    (place / "views.json").write_text(json.dumps(views), encoding="utf-8")
    said = study()
    name = next(path.name for path in (place / "study").iterdir() if path.name.endswith("-other-pose.png"))
    assert name in (place/"items.md").read_text(encoding="utf-8")
    assert (place/"study"/name).stat().st_size
    said=blender(SCRIPTS/"trace_sheet.py","--study",place/"study","--curves",place/"curves.json","--out",place/"drawing",fail=True)
    assert "Step 1:" in said and not (place/"drawing").exists()


def test_slanted(root):
    place = root / "one"
    place.mkdir()
    for name in ("front.png", "side.png"):
        shutil.copy(DOLL / name, place)
    scene = root / "body.blend"
    script = root / "joined.py"
    script.write_text("\n".join([
        "import sys", "from pathlib import Path", "import bpy", "import numpy as np", f"sys.path.insert(0, {str(SCRIPTS)!r})", "from marks import quiet_spot", "from sheet_view import pixels, save_picture",
        "spots = np.array([quiet_spot(np.ones((900, 1400, 3)), 27, 93, ()) for _ in range(40)])",
        "assert (np.ptp(spots, axis=0) > (700, 450)).all(), 'the codes always stand in one corner'",
        f"place = Path({str(place)!r})", "both = [pixels(place / name)[..., :3] for name in ('front.png', 'side.png')]", "save_picture(np.concatenate(both, axis=1), place / 'sheet.png')",
        "bpy.ops.wm.read_factory_settings(use_empty=True)", "bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, location=(0, 0, 0.5), scale=(0.12, 0.08, 0.5))",
        "bpy.context.object.name = 'Body'", f"bpy.ops.wm.save_as_mainfile(filepath={str(scene)!r})",
    ]), encoding="utf-8")
    blender(script)
    front = {**json.loads((DOLL / "views.json").read_text(encoding="utf-8"))[0], "image": "sheet.png", "crop": [0, 0, 420, 620], "perspective": True, "turn": 20}

    def study(name, *entries, only=("--only-sheet",), fail=False):
        (place / "views.json").write_text(json.dumps(entries), encoding="utf-8")
        return blender(SCRIPTS / "study_sheet.py", "--views", place / "views.json", "--height", "1", *only, "--out", place / name, fail=fail)

    assert "fitted Blender perspective camera" in study("lost",front,fail=True)
    front["camera"]="Fitted"
    said = study("lost", front, fail=True)
    assert "These drawings stand on the sheet and in no entry: [5" in said and "of sheet.png" in said and not (place / "lost").exists(), said
    assert "goes with" in study("lost", {**front, "perspective": False}, fail=True)
    said = study("study", front, {"name": "side", "view": "other", "image": "sheet.png", "crop": [420, 0, 840, 620]}, only=())
    assert "names: front.png, side.png. Enter those" in said, said
    assert steps.Steps(place/"study").study["figures"]["front"]["perspective"]
    assert "Step 1" in blender(SCRIPTS/"part_check.py","--study",place/"study","--flat","--out",root/"parts",scene=scene,fail=True)


def test_hidden(root):
    place, drawing = root / "doll", root / "doll/drawing/curves.json"
    shutil.copytree(DOLL, place)
    study = ["--study", place / "study"]
    blender(SCRIPTS / "study_sheet.py", "--views", place / "views.json", "--height", "1", "--only-sheet", "--out", place / "study")
    numbers = [*study, "--chin=-0.0876,0.6994", "--eye", "0.8257", "--forehead", "-0.1125", "--cheek", "0.1015", "--at", "waist=0.5"]
    said, crossing, *_ = together(
        lambda: blender(SCRIPTS / "proportions.py", *numbers, "--out", root / "hidden"),
        lambda: blender(SCRIPTS / "proportions.py", *numbers, "--at", "knee=0.6", "--out", root / "crossing", fail=True),
    )
    assert "the marks rise from the ground to the chin" in crossing and not (root / "crossing").exists(), crossing
    assert {p.name for p in (root / "hidden").iterdir()} == {"head-front.png", "head-side.png", "body-front.png", "body-side.png", "hidden.json"}
    assert "Pass eyes=0.44, breadth=0.75 to Face" in said and "crown at z 0.98" in said, said
    lines = json.loads((root / "hidden/hidden.json").read_text(encoding="utf-8"))
    assert {view: sorted(own) for view, own in lines.items()} == {"front": ["Ear front", "Neck"], "side": ["Ear", "Hairline", "Jawline", "Nape", "Throat"]}, lines
    trunk, leg = (json.loads(line) for line in said.splitlines() if line.startswith("[["))
    assert {len(row) for row in trunk} == {4} and {len(row) for row in leg} == {5} and trunk[4][0] == 0.5 and min(row[1] for row in trunk[:9]) == trunk[4][1], said

def test_faces(root):
    blender(FACES, DOLL/"curves.json", DOLL/"doll.py", SCRIPTS)


def test_doll(root):
    model = root/"doll.blend"
    assert "UNGRADED" in blender(DOLL/"doll.py",model)
    original=digest(model)
    checked=blender(TESTS/"doll_check.py", SCRIPTS.parent, root/"comparison",scene=model)
    assert checked.count("MUTATED")==5
    assert "HUMAN REGION CHECKS PASS" in blender(TESTS/"human_regions.py",SCRIPTS.parent,"doll",root/"regions",scene=model)
    blender(DOLL/"doll.py",model,fail=True)
    assert digest(model)==original


def test_optics(root):
    target=root/"camera"
    blender(TESTS/"optics.py",target)
    assert "PERSPECTIVE OK" in blender(TESTS/"check_optics.py",SCRIPTS.parent,target,scene=target/"target.blend")


def test_dressed(root):
    model = root / "cheongsam.blend"
    said = blender(DRESSED / "cheongsam.py", model)
    assert "look at the eye" in said, said
    assert "HUMAN REGION CHECKS PASS" in blender(TESTS/"human_regions.py",SCRIPTS.parent,"cheongsam",root/"regions",scene=model)
    found = tool(root, "blender_review", "audited", "--exclude-modifier", "^(Outline|Subdivision)$", "--soundness", "--edge-flow", scene=model)
    assert found["totals"]["meshes"] == 98 and not any(found["totals"][k] for k in (*FAULTS, "one_sided_shells")), found["totals"]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    cases=(test_review,test_outline,test_body,test_build,test_angled,test_slanted,test_hidden,test_faces,test_doll,test_dressed,test_optics)
    requested=set(sys.argv[1:])
    unknown=requested-{f.__name__ for f in cases}
    if unknown:
        raise ValueError(f"Unknown cases {sorted(unknown)}. Run workflow_blender.py for v5 workflow integration")
    with tempfile.TemporaryDirectory(prefix="blender-smoke-") as temp:
        for run in cases:
            if requested and run.__name__ not in requested:
                continue
            folder=Path(temp)/run.__name__
            folder.mkdir()
            run(folder)
            print(run.__name__,"PASS",flush=True)
