"""Frozen integration cases for SKILL_DIR pointing to a v3 installation."""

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

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "skills" / "blender-character-modeling"
SCRIPTS = Path(os.environ.get("SKILL_DIR", DEFAULT)).resolve() / "scripts"
FIXTURE = ROOT / "tests" / "blender_fixture.py"
BODY = ROOT / "tests" / "blender_body.py"
OUTLINE = ROOT / "tests" / "blender_outline.py"
BUILD = ROOT / "tests" / "blender_build.py"
FACES = ROOT / "tests" / "blender_faces.py"
KNOWN = ROOT / "tests" / "known_codes.py"
CODES = Path(tempfile.gettempdir()) / f"codes-{os.getpid()}.txt"
DOLL = SCRIPTS.parent / "references" / "doll"
DRESSED = SCRIPTS.parent / "references" / "cheongsam"
FAULTS = ("flow_other_faces", "flow_high_poles", "flow_skewed_quads", "flow_stretched_quads", "crossing_pairs", "inside_out_shells")
BLENDER = os.environ.get("BLENDER_BIN", "blender")
WEIGHTS = os.environ.get("GNM_BODY_WEIGHTS")
sys.path.insert(0, str(SCRIPTS))
import steps
if steps.VERSION!=3:
    raise SystemExit('Select a v3 installation in SKILL_DIR')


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
    assert "Step 1, task" in said and "Steps 3 and 5, items" in said and (root / "items.md").is_file(), said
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


def read_rows(root, place):
    rows = ["--study", place / "study", "--rows", "29:591:5", "--split", "0.12"]
    together(*(lambda name=name: tool(root, "measure_sheet", f"rows-{name}", *rows, "--view", name) for name in ("front", "side")))


def code_for(name, sealed):
    written = map(json.loads, CODES.read_text(encoding="utf-8").splitlines())
    return next(code for picture, code in written if picture == name and steps.seal(name, code) == sealed)


def opened(place):
    found = steps.Steps(place / "study")
    text = found.items.read_text(encoding="utf-8")
    assert bool(found.study["sheets"]) == bool(steps.sheets(7, 8, 9, 10, must=True)) == (f"\n## {steps.SHEETS}\n" in text), text
    for name, sealed in found.study["close_ups"].items():
        text = re.sub(rf"(\n## {re.escape(name)}\ncode:).*", rf"\g<1> {code_for(name, sealed)}", text)
    for name, own in found.study["sheets"].items():
        assert (place / "study" / steps.HOW / name).is_file(), name
        text = text.replace(f"- {name}:\n", f"- {name}: {code_for(name, own['seal'])}\n")
    found.items.write_text(text, encoding="utf-8")
    viewed(place)


def viewed(place):
    found = steps.Steps(place / "study")
    text = found.items.read_text(encoding="utf-8")
    for entry in found.notes("run"):
        name = Path(entry["run"]).name
        text = re.sub(rf"(?m)^- {re.escape(name)}:.*$", f"- {name}: " + " ".join(code_for(f"{name} {picture}", sealed) for picture, sealed in entry["seals"].items()), text)
    found.items.write_text(text, encoding="utf-8")


def compared(place, answer="shown, no answer yet"):
    found = steps.Steps(place / "study")
    code = code_for("head", found.notes("head")[-1]["seal"])
    text = found.items.read_text(encoding="utf-8")
    assert steps.HEAD_LINES in text, text
    lines = f"\n## {steps.HEAD}\ncode: {code}\n- 20: rounder than a human\n- 40: swells at the cheek\n- 60: a narrower chin\n- user: {answer}\n"
    found.items.write_text(text.replace(steps.HEAD_LINES, lines), encoding="utf-8")


def measured(root, place, model, name, fail=False, **scope):
    said = blender(SCRIPTS / "outline_check.py", "--study", place / "study", "--out", root / name, *scope.get("only", ()), scene=model, fail=fail)
    found = steps.Steps(place / "study")
    if not fail and found.notes("outline"):
        text = re.sub(rf"(\n## {steps.OUTLINE}\ncode:).*", rf"\g<1> {code_for('outline', found.notes('outline')[-1]['seal'])}", found.items.read_text(encoding="utf-8"))
        found.items.write_text(re.sub(r"(?m)^- (front|side|back|user):$", r"- \1: runs along the sheet", text), encoding="utf-8")
    return said


def answered(place, framed="wider than on the sheet", **said):
    found = steps.Steps(place / "study")
    text = found.items.read_text(encoding="utf-8")
    for name, area in found.looks().items():
        start = text.index(f"\n## {steps.LOOK}{name}\n")
        end = text.find("\n## ", start + 1)
        own = text[start : end if end > 0 else None]
        known, plain = {steps.name_of(line) for line in own.splitlines()}, "good: closed rings round every opening" if area["wire"] else "same"
        codes = [code_for(f"{name} {frame['number']}", frame["seal"]) for frame in area["frames"]]
        new = re.sub(r"(?m)^code:.*$", f"code: {code_for(name, area['seal'])}", own).rstrip("\n") + "\n"
        new += "".join(f"- {code}: {framed}\n" for code in codes if code not in known)
        text = text.replace(own, re.sub(r"(?m)^- ([^:\n]+):$", lambda line: f"- {line[1]}: {said.get(line[1], plain)}", new))
    found.items.write_text(text, encoding="utf-8")


def shifted(root, source, name, *lines):
    script, target = root / f"{name}.py", root / f"{name}.blend"
    script.write_text("\n".join(["import bpy", *lines, f"bpy.ops.wm.save_as_mainfile(filepath={str(target)!r}, copy=True)", ""]), encoding="utf-8")
    blender(script, scene=source)
    return target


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
    assert f"1 of 13 pictures have no entry" in said and name in said, said
    listed = (place / "items.md").read_text(encoding="utf-8")
    (place / "items.md").write_text(listed.replace(f"## {name}\ncode:\n", f"## {name}\ncode:\n- nothing new\n"), encoding="utf-8")
    opened(place)
    drawing = place / "drawing/curves.json"
    together(
        lambda: blender(SCRIPTS / "trace_sheet.py", "--study", place / "study", "--curves", place / "curves.json", "--out", drawing.parent),
        lambda: read_rows(root, place),
    )
    viewed(place)
    script = (place / "doll.py").read_text(encoding="utf-8")
    start = script.index("CHEEK = {")
    hollow = 'CHEEK = {"chin": [10, 24, 42, 62, 84], "mouth": [10, 24, 42, 62, 84], "nose": [10, 24, 42, 62, 84], "eye": [40, 66, 82, 93, 99], "brow": [35, 60, 78, 92, 98]}'
    (place / "hollow.py").write_text(script[:start] + hollow + script[script.index("\n", start) :], encoding="utf-8")
    blender(place / "hollow.py", drawing, root / "hollow.blend", fail=True)
    check = ["--study", place / "study", "--out"]
    said, told = together(
        lambda: blender(SCRIPTS / "head_check.py", *check, root / "hollow", scene=root / "hollow-head.blend", fail=True),
        lambda: blender(SCRIPTS / "head_check.py", *check, root / "gaunt", "--explain", "her cheeks are sunken on purpose", scene=root / "hollow-head.blend"),
    )
    assert "NOT YET" in said and "It looks hollow. Raise 15 and 30 in the row nose" in said, said
    assert "HEAD MEASURED" in told and [Path(note["picture"]).parent.name for note in steps.Steps(place / "study").notes("head")] == ["gaunt"], told
    size = struct.unpack(">II", (root / "hollow/head.png").read_bytes()[16:24])
    assert size == (2524, 3 * 500 + 2 * 6), size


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

    said = study("lost", front, fail=True)
    assert "These drawings stand on the sheet and in no entry: [5" in said and "of sheet.png" in said and not (place / "lost").exists(), said
    assert "goes with" in study("lost", {**front, "perspective": False}, fail=True)
    said = study("study", front, {"name": "side", "view": "other", "image": "sheet.png", "crop": [420, 0, 840, 620]}, only=())
    assert "names: front.png, side.png. Enter those" in said, said
    text = (place / "items.md").read_text(encoding="utf-8").replace("\ncode:\n", "\ncode:\n- nothing new\n").replace("\n- nothing new\n", "\n- Body: the whole of it -> Body\n", 1)
    for name, line in (("asked", "a bean like this"), ("output", "one .blend"), ("keep", "nothing")):
        text = text.replace(f"- {name}:\n", f"- {name}: {line}\n")
    (place / "items.md").write_text(text.replace("\n## Leftovers", "\n## Bald head\n- none: a bean has no human face\n\n## Leftovers"), encoding="utf-8")
    (place / "curves.json").write_text(json.dumps({"front": json.loads((DOLL / "curves.json").read_text(encoding="utf-8"))["front"]}), encoding="utf-8")
    together(
        lambda: blender(SCRIPTS / "trace_sheet.py", "--study", place / "study", "--curves", place / "curves.json", "--out", place / "drawing"),
        lambda: tool(root, "measure_sheet", "rows", "--study", place / "study", "--rows", "29:591:5", "--split", "0.12", "--view", "front"),
    )
    opened(place)
    said = blender(SCRIPTS / "part_check.py", "--study", place / "study", "--flat", "--out", root / "parts", scene=scene)
    assert "Drawn in perspective: front. The model stands beside it" in said and "0 areas are framed" in said, said
    assert (root / "parts/02-face-front.png").is_file() and (root / "parts/03-body-wire.png").is_file(), said


def test_hidden(root):
    place, drawing = root / "doll", root / "doll/drawing/curves.json"
    shutil.copytree(DOLL, place)
    study = ["--study", place / "study"]
    blender(SCRIPTS / "study_sheet.py", "--views", place / "views.json", "--height", "1", "--only-sheet", "--out", place / "study")
    numbers = [*study, "--chin=-0.0876,0.6994", "--eye", "0.8257", "--forehead", "-0.1125", "--cheek", "0.1015", "--at", "waist=0.5"]
    said, crossing, *_ = together(
        lambda: blender(SCRIPTS / "proportions.py", *numbers, "--out", root / "hidden"),
        lambda: blender(SCRIPTS / "proportions.py", *numbers, "--at", "knee=0.6", "--out", root / "crossing", fail=True),
        lambda: blender(SCRIPTS / "trace_sheet.py", *study, "--curves", place / "curves.json", "--out", drawing.parent),
        lambda: read_rows(root, place),
    )
    opened(place)
    assert "the marks rise from the ground to the chin" in crossing and not (root / "crossing").exists(), crossing
    assert {p.name for p in (root / "hidden").iterdir()} == {"head-front.png", "head-side.png", "body-front.png", "body-side.png", "hidden.json"}
    assert "Pass eyes=0.44, breadth=0.75 to Face" in said and "crown at z 0.98" in said, said
    lines = json.loads((root / "hidden/hidden.json").read_text(encoding="utf-8"))
    assert {view: sorted(own) for view, own in lines.items()} == {"front": ["Ear front", "Neck"], "side": ["Ear", "Hairline", "Jawline", "Nape", "Throat"]}, lines
    trunk, leg = (json.loads(line) for line in said.splitlines() if line.startswith("[["))
    assert {len(row) for row in trunk} == {4} and {len(row) for row in leg} == {5} and trunk[4][0] == 0.5 and min(row[1] for row in trunk[:9]) == trunk[4][1], said
    script = (place / "doll.py").read_text(encoding="utf-8")
    start = "d = Drawing(drawing)\n"
    assert start in script and "gap=0.01, cheek=CHEEK" in script
    taken = [
        "import json", "import numpy as np", f"HIDDEN = json.loads(Path({str(root / 'hidden/hidden.json')!r}).read_text())", "traced = d.line",
        "hidden = lambda view, name: HIDDEN[view].get('Ear front' if (view, name) == ('front', 'Ear') else name)",
        "d.line = lambda view, name: np.array(hidden(view, name)['points']) if hidden(view, name) else traced(view, name)",
    ]
    fuller = script.replace('"nose": [33, 61, 82, 95, 99]', '"nose": [36, 65, 85, 96, 99]')
    (place / "hidden.py").write_text(fuller.replace(start, start + "\n".join(taken) + "\n").replace("cheek=CHEEK", "eyes=0.44, cheek=CHEEK"), encoding="utf-8")
    (place / "cut.py").write_text(script.replace("cheek=CHEEK", "base=0.5, cheek=CHEEK"), encoding="utf-8")
    together(
        lambda: blender(place / "hidden.py", drawing, root / "hidden.blend", fail=True),
        lambda: blender(place / "cut.py", drawing, root / "cut.blend", fail=True),
    )
    tall = shifted(root, root / "hidden-head.blend", "tall", "for v in bpy.data.objects['Head'].data.vertices:", "    v.co.z += max(0, v.co.z - 0.87) * 0.7")
    check = lambda name, scene, fail: blender(SCRIPTS / "head_check.py", *study, "--out", root / f"check-{name}", scene=scene, fail=fail)
    passed, cut, dome, sound = together(
        lambda: check("hidden", root / "hidden-head.blend", False), lambda: check("cut", root / "cut-head.blend", True), lambda: check("dome", tall, True),
        lambda: tool(root, "blender_review", "sound", "--include", "^Head$", "--exclude-modifier", "^(Outline|Subdivision)$", "--soundness", "--edge-flow", scene=root / "hidden-head.blend"),
    )
    assert "HEAD MEASURED" in passed and "eye 44%" in passed, passed
    assert "The back of the head is cut in at z 0.7" in cut and "HEAD MEASURED" not in cut, cut
    assert "the dome is too tall for a head" in dome, dome
    whole = root / "whole.py"
    whole.write_text("\n".join([
        "import sys", "from pathlib import Path", "import numpy as np", f"sys.path.insert(0, {str(SCRIPTS)!r})", "from head_check import GROUND", "from sheet_view import pixels",
        f"picture = pixels(Path({str(root / 'check-dome/head.png')!r}))[..., :3]",
        "rim = np.concatenate([picture[4, 506 * i + 100 : 506 * i + 500] for i in range(5)])",
        "assert (np.abs(rim - GROUND).max(axis=1) < 0.02).mean() > 0.94, 'the crown runs out of the picture'",
    ]), encoding="utf-8")
    blender(whole)
    assert not any(sound["totals"][k] for k in FAULTS), sound["totals"]


def test_faces(root):
    place = root / "doll"
    shutil.copytree(DOLL, place)
    blender(SCRIPTS / "study_sheet.py", "--views", place / "views.json", "--height", "1", "--only-sheet", "--out", place / "study")
    blender(SCRIPTS / "trace_sheet.py", "--study", place / "study", "--curves", place / "curves.json", "--out", place / "drawing")
    blender(FACES, place / "drawing/curves.json", place / "doll.py", SCRIPTS)


def test_doll(root):
    place, model, painted = root / "doll", root / "doll.blend", root / "painted.blend"
    shutil.copytree(DOLL, place)
    drawing = place / "drawing/curves.json"
    listed = (place / "items.md").read_text(encoding="utf-8")
    said = blender(SCRIPTS / "study_sheet.py", "--views", place / "views.json", "--height", "1", "--only-sheet", "--out", place / "study")
    assert "Step 4, rows" in said and "Step 6, curves" in said and "Step 3" not in said, said
    assert ("Step 7, sheets" in said) == bool(steps.sheets(7, must=True)), said
    assert re.sub(rf"\n## {steps.SHEETS}\n(?:- .*:\n)*", "", (place / "items.md").read_text(encoding="utf-8")) == listed
    trace = ["--study", place / "study", "--curves", place / "curves.json", "--close", "front,0,0.1,0.78,0.88,0.01"]
    said = blender(SCRIPTS / "trace_sheet.py", *trace, "--out", drawing.parent)
    assert "look at" not in said, said
    assert {p.name for p in drawing.parent.iterdir()} == {"front.png", "side.png", "back.png", "close-1-front.png", "curves.json"}
    astray = json.loads((place / "curves.json").read_text(encoding="utf-8"))
    astray["front"]["Neck"]["points"] = [[0.30, 0.67], [0.31, 0.70]]
    (place / "astray.json").write_text(json.dumps(astray), encoding="utf-8")
    stray = ["--study", place / "study", "--curves", place / "astray.json", "--out", place / "astray"]
    said, early = together(lambda: blender(SCRIPTS / "trace_sheet.py", *stray), lambda: blender(place / "doll.py", drawing, model, fail=True))
    assert "look at Neck" in said, said
    assert "Not yet" in early and "Step 4, rows: front" in early and not model.exists(), early
    read_rows(root, place)
    opened(place)
    bald = model.with_name("doll-head.blend")
    said = blender(place / "doll.py", drawing, model, fail=True)
    assert "13 parts are left out" in said and "head_check.py" in said and bald.exists() and not model.exists(), said
    said = blender(SCRIPTS / "head_check.py", "--study", place / "study", "--out", root / "head", scene=bald)
    assert "HEAD MEASURED" in said and "NOT YET" not in said, said
    compared(place)
    listed = (place / "items.md").read_text(encoding="utf-8")
    said = blender(place / "doll.py", drawing, model)
    assert "Next: Steps 7 to 10, overlay" in said and "overlay.py" in said, said
    saved = digest(model)
    early = measured(root, place, model, "outline-early", only=("--exclude", "^Button$"))
    assert "does not count as step 11" in early and "Button" in early and not steps.Steps(place / "study").notes("outline"), early
    said = blender(SCRIPTS / "overlay.py", "--study", place / "study", "--exclude", "^Button$", "--out", root / "laid-early", scene=model)
    assert "under the lines of the picture: Button. One run" in said, said
    said = blender(SCRIPTS / "overlay.py", "--study", place / "study", "--out", root / "laid", scene=model)
    assert "Next: Steps 7 to 10, overlay: open these pictures in" in said and "behind `- laid:`" in said and "turned.png" in said, said
    viewed(place)
    said = steps.Steps(place / "study").next_step()
    assert "Next: Step 11, outline" in said and "outline_check.py" in said, said
    wide = shifted(root, model, "wide", "for v in bpy.data.objects['Dress'].data.vertices:", "    v.co.x *= 1.2")
    said = measured(root, place, wide, "outline-wide")
    assert {p.name for p in (root / "outline-wide").iterdir()} == {"front", "side", "back", "lines.png", "outline.md"}
    assert "Next, steps 12 and 13" not in said and "copy the code" in said and "of the legs +0.0 px" in said, said
    front = (root / "outline-wide/outline.md").read_text(encoding="utf-8").partition("## front")[2].partition("## ")[0]
    out = [tuple(map(int, row.split("|")[4:6])) for row in front.splitlines() if re.match(r"\| [\d.]+ \|", row)]
    assert max(left for left, _ in out) >= 4 and max(right for _, right in out) >= 4 and len(out) > 60, out
    said = measured(root, place, model, "outline")
    assert "copy the code" in said and "Next, steps 12 and 13" in steps.Steps(place / "study").next_step(), said
    listed = (place / "items.md").read_text(encoding="utf-8")
    study = ["--study", place / "study"]

    def look():
        out, study = root / "look", ["--study", root / "looked/study"]
        shutil.copytree(place, root / "looked")
        options = ["--curves", drawing, "--close", "front,-0.14,0.14,0.68,1.01", "--close", "45,-0.15,0.15,0.68,1.01"]
        blender(SCRIPTS / "overlay.py", *study, *options, "--out", out, scene=model)
        names = {"front.png", "side.png", "back.png", "turned.png", "close-1-front.png", "close-2-turned-45.png"}
        assert {p.name for p in out.iterdir()} == names
        blender(SCRIPTS / "overlay.py", *study, "--close", "left,0,1,0,1", "--out", root / "lost", scene=model, fail=True)
        assert not (root / "lost").exists()

    def matched(view):
        found = tool(root, "silhouette_check", f"matched-{view}", *study, "--view", view, scene=model)
        assert found["overlap"] > 0.98 and found["best_fit"]["shift_px"] == [0, 0], (view, found["overlap"], found["best_fit"])

    def audited():
        options = ["--exclude-modifier", "^(Outline|Subdivision)$", "--soundness", "--edge-flow", "--clay", "--wire", "--size", "128", "--uv-domain", "^Dress$"]
        found = tool(root, "blender_review", "audited", *options, scene=model)
        assert not any(found["totals"][k] for k in FAULTS) and found["uv_overlap"]["positive_area_pairs"] == 0, found["totals"]

    def projected():
        options = ["--views", place / "views.json", "--height", "1", "--size", "256", "--collection", "HIGH", "--include", "^Dress$", "--save", painted]
        assert set(tool(root, "project_colors", "projected", *options, scene=model)["textures"]) == {"Dress"} and painted.exists()

    def reshaped():
        script = (place / "doll.py").read_text(encoding="utf-8")
        (place / "thin.py").write_text(script.replace('"nose": [33, 61, 82, 95, 99]', '"nose": [20, 44, 66, 86, 97]'), encoding="utf-8")
        said = blender(place / "thin.py", drawing, root / "thin.blend", fail=True)
        assert "it changed by" in said and (root / "thin-head.blend").exists() and not (root / "thin.blend").exists(), said

    def swapped():
        script = (place / "doll.py").read_text(encoding="utf-8")
        (place / "swapped.py").write_text(script.replace('f.add("Head", head(face), "Skin")', 'f.add("Skull", ball([0, 0.02, 0.85], [0.09, 0.11, 0.14]), "Skin")'), encoding="utf-8")
        blender(place / "swapped.py", drawing, root / "swapped.blend")
        said = blender(SCRIPTS / "part_check.py", "--study", place / "study", "--flat", "--out", root / "parts-swapped", scene=root / "swapped.blend", fail=True)
        assert "Head, the head that was checked, is not in this file" in said and not (root / "parts-swapped").exists(), said

    def strayed():
        far = shifted(
            root, bald, "stray", "for name in ('Lash.L', 'Lash.R'):", "    points = bpy.data.objects[name].data.vertices",
            "    out = max(abs(v.co.x) for v in points)", "    for v in points:", "        v.co.y += max(0, abs(v.co.x) - out + 0.004) * 12",
        )
        said = blender(SCRIPTS / "head_check.py", "--study", place / "study", "--out", root / "stray", scene=far, fail=True)
        assert "Lash.L runs 0.0" in said and "back along the side of the head" in said and "HEAD MEASURED" not in said, said

    again = lambda: blender(place / "doll.py", drawing, model, fail=True)
    together(look, audited, projected, lambda: matched("front"), lambda: matched("side"), again, reshaped, swapped, strayed)

    assert digest(model) == saved


def stood(root):
    place, model, painted = root / "doll", root / "doll.blend", root / "painted.blend"
    shutil.copytree(DOLL, place)
    drawing, study = place / "drawing/curves.json", ["--study", place / "study"]
    blender(SCRIPTS / "study_sheet.py", "--views", place / "views.json", "--height", "1", "--only-sheet", "--out", place / "study")
    together(lambda: blender(SCRIPTS / "trace_sheet.py", *study, "--curves", place / "curves.json", "--out", drawing.parent), lambda: read_rows(root, place))
    opened(place)
    blender(place / "doll.py", drawing, model, fail=True)
    blender(SCRIPTS / "head_check.py", *study, "--out", root / "head", scene=model.with_name("doll-head.blend"))
    compared(place)
    blender(place / "doll.py", drawing, model)
    options = ["--views", place / "views.json", "--height", "1", "--size", "256", "--collection", "HIGH", "--include", "^Dress$", "--save", painted]
    together(lambda: blender(SCRIPTS / "overlay.py", *study, "--out", root / "laid", scene=model), lambda: tool(root, "project_colors", "projected", *options, scene=model))
    viewed(place)
    measured(root, place, model, "outline")
    return place, model, painted


def test_look(root):
    place, model, painted = stood(root)
    listed = (place / "items.md").read_text(encoding="utf-8")

    def handed_over(name, scene, *options, home=place, fail=False):
        out, saved = root / name, root / f"{name}.blend"
        said = blender(SCRIPTS / "deliver.py", "--study", home / "study", "--out", out, "--save", saved, *options, scene=scene, fail=fail)
        assert saved.exists() != fail and json.loads((out / "report.json").read_text(encoding="utf-8"))["ready"] != fail, said
        assert ("NOT READY" if fail else "READY") in said, said
        return said, saved

    def compared_parts(name, scene, home=place, fail=False, **said):
        told = blender(SCRIPTS / "part_check.py", "--study", home / "study", "--out", root / name, scene=scene, fail=fail)
        assert fail or len(list((root / name).glob("*-wire.png"))) == 5, told
        if not fail:
            answered(home, **said)
        return told

    changed, beside = root / "changed", root / "beside"
    shutil.copytree(place, changed)
    shutil.copytree(place, beside)
    (changed / "items.md").write_text(listed.replace("-> Belt", "-> Belt, Buckle").replace("-> Button", "").replace("- 40: swells at the cheek", "- 40:"), encoding="utf-8")
    aside = shifted(root, painted, "aside", "for obj in bpy.data.objects:", "    obj.matrix_world.translation.x += 0.008")
    apart = shifted(root, painted, "apart", "bpy.data.objects['Button'].matrix_world.translation.y -= 0.02")
    why, lazy = "front and back stand aside for this test", "the front is simpler this way"
    thick = {"Button": "a little large -> stays: the sheet draws a thick line round it"}
    better = shifted(
        root, painted, "better", "for name, by in (('Shoe.L', 1.12), ('Shoe.R', 1.12), ('Button', 0.9)):", "    points = bpy.data.objects[name].data.vertices",
        "    middle = sum((v.co for v in points), points[0].co * 0) / len(points)", "    for v in points:", "        v.co = middle + (v.co - middle) * by",
    )

    def told_aside():
        assert "13 pictures" in compared_parts("parts-beside", aside, beside, framed="stands aside -> stays: user: leave it aside"), root
        return handed_over("told", aside, "--explain", f"front={why}", "--explain", f"back={why}", home=beside)[0]

    def finished():
        seen = compared_parts("parts", painted, framed="skin or ankle shows -> stays: it is simpler this way", wireframe="same", **thick)
        early, _ = handed_over("early", painted, fail=True)
        for name, area in steps.Steps(place / "study").looks().items():
            assert not any(frame["tried"] for frame in area["frames"]) and not area["tried"], name
        listed = (place / "items.md").read_text(encoding="utf-8")
        (place / "items.md").write_text(listed.replace("- wireframe: same", "- wireframe:"), encoding="utf-8")
        again = compared_parts("parts-better", better, framed="skin color of the arm on the dress -> stays: user: the arm hides it")
        return seen, early, again, *handed_over("given", better)

    (unpainted, _), flat, (seen, early, again, said, given), (unbuilt, _), told = together(
        lambda: handed_over("unpainted", model, home=changed, fail=True),
        lambda: compared_parts("parts-flat", model, changed, fail=True),
        finished, lambda: handed_over("unbuilt", aside, "--explain", f"front={lazy}", home=changed, fail=True), told_aside,
    )
    assert "Step 12, colors" in unpainted and "Step 13, look: the parts have not stood" in unpainted and "Step 13, outline" not in unpainted, unpainted
    assert "Not yet" in flat and "Step 12, colors" in flat and "--flat" in flat and "Buckle (Belt)" in flat and not (root / "parts-flat").exists(), flat
    assert "hang free" not in seen and "Next: Step 13, look: open these" in seen and "02-face-back.png" not in seen, seen
    assert "2 areas are framed in pink" in seen and "These lines do not count" not in seen, seen
    assert "`simpler` says that it was less work" in early and "Nothing was corrected at this place since the first look" in early and "Button in 03-body-front+side.png" in early, early
    assert "Say in words what the loops do there: wireframe in " in early and not (root / "early/handover.md").exists(), early
    assert "1 areas are framed in pink" in again and "At the last look it was 2" in again and "pictures did not change since you read them" in again, again
    assert "MESH PASSES" in said and "- Button: a little large, because the sheet draws a thick line round it" in said and digest(given) == digest(better), said
    page = (root / "given/handover.md").read_text(encoding="utf-8")
    assert "skin color of the arm on the dress | user: the arm hides it" in page and "painted on, not modeled: Stripe" in page and "asked: Build this doll" in page, page
    assert (root / "given/differences.png").is_file() and "differences.png" in said, said
    again = json.loads((root / "given/reopened.json").read_text(encoding="utf-8"))
    assert again["sha256"] == digest(given).hex() and again["meshes"] == 32 and not again["without_material"], again
    assert "Next: Step 14, LOW planned" in said and "no answer yet from the user about: Bald head" in said and (place / steps.FINISH).is_file(), said
    assert "| 13 | Handed over: " in (place / steps.PROGRESS).read_text(encoding="utf-8")
    assert "Step 7, bald head" in unbuilt and "Still empty: 40" in unbuilt, unbuilt
    assert "Buckle (Belt)" in unbuilt and "`-> object`: Button" in unbuilt and "Step 12" not in unbuilt, unbuilt
    assert "Step 13, outline: front" in unbuilt and "The whole model sits [-4, 0] px off" in unbuilt and "The reason given does not count: `simpler`" in unbuilt, unbuilt
    assert f"%: {why}" in told, told
    seen = blender(SCRIPTS / "part_check.py", "--study", place / "study", "--out", root / "parts-apart", scene=apart)
    assert "pictures did not change since you read them" in seen and "hang free" in seen and "Button, 0.0" in seen and "03-body-front+side.png" in seen.rpartition("Next")[2], seen
    loose, _ = handed_over("apart-given", apart, fail=True)
    assert "loose parts: Button, 0.0" in loose and '--explain "Button=..."' in loose and "copy the code" in loose, loose


def test_dressed(root):
    model = root / "cheongsam.blend"
    said = blender(DRESSED / "cheongsam.py", model)
    assert "look at the eye" in said, said
    found = tool(root, "blender_review", "audited", "--exclude-modifier", "^(Outline|Subdivision)$", "--soundness", "--edge-flow", scene=model)
    assert found["totals"]["meshes"] == 98 and not any(found["totals"][k] for k in (*FAULTS, "one_sided_shells")), found["totals"]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run tests with Python assertions enabled.")
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".smoke-") as temporary, ThreadPoolExecutor() as pool:
        jobs = []
        wanted = set(sys.argv[1:])
        for run in (test_review, test_outline, test_body, test_build, test_angled, test_slanted, test_hidden, test_faces, test_doll, test_look, test_dressed):
            if wanted and run.__name__ not in wanted:
                continue
            folder = Path(temporary) / run.__name__
            folder.mkdir()
            jobs.append(pool.submit(run, folder))
        version = [job.result() for job in jobs][0]
    print(
        f"Blender {version} passed stage, mesh, UV, bake mask, quad loop, edge flow, clay, silhouette, parametric body, "
        "measuring, study, tracing, shape kit, bald head, hidden lines, face mesh, angled pictures, pictures in perspective, doll, parts beside the sheet, dressed character, overlay, color projection, soundness, bending and source integrity checks."
    )
