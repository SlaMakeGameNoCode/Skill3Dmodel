"""Exercise both Blender entry points in disposable background sessions."""

import csv
import hashlib
import json
import os
import subprocess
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
DOLL = ROOT / "tests" / "blender_doll.py"
FIGURE = ROOT / "tests" / "blender_figure.py"
BLENDER = os.environ.get("BLENDER_BIN", "blender")
WEIGHTS = os.environ.get("GNM_BODY_WEIGHTS")


def blender(script, *args, scene=None, fail=False, limit=240):
    cmd = [BLENDER, "--background", "--factory-startup", "--disable-autoexec"]
    if scene:
        cmd.append(str(scene))
    cmd.extend(["--python-exit-code", "1", "--python", str(script), "--", *map(str, args)])
    proc = subprocess.run(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False, timeout=limit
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
    ):
        exact = compare(name, *options)
        assert exact["overlap"] == 1 and not exact["worst"], name
        assert exact["best_fit"]["shift_px"] == [0, 0] and exact["best_fit"]["scale"] == 1, name
        assert exact["bounds_px"]["reference"] == [60, 40, 150, 240], name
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


def test_figure(root):
    study, trace, build = (SCRIPTS / f"{name}.py" for name in ("study_sheet", "trace_sheet", "build_parts"))
    model = root / "doll.blend"

    def traced(name, curves):
        blender(trace, "--study", root / "study", "--inventory", root / "inventory.json", "--curves", root / curves, "--out", root / name)
        return json.loads((root / name / "curves.json").read_text(encoding="utf-8"))["ready"]

    def stopped(name, parts, *words):
        said = blender(build, "--parts", root / parts, "--out", root / f"{name}.blend", fail=True)
        for word in words:
            assert word in said, (name, word, said[-3000:])

    def held(level, view, floor, drift):
        scope = ["--study", root / "study", "--view", view, "--collection", level]
        found = tool(root, "silhouette_check", f"{level}-{view}", *scope, scene=model)
        assert found["overlap"] > floor and max(map(abs, found["best_fit"]["shift_px"])) <= drift, (level, view, found["overlap"], found["best_fit"])

    def reviewed(level):
        options = ["--collection", level, "--soundness", "--edge-flow", "--uv-domain", "^Dress$"]
        options += ["--exclude-modifier", "^Outline$"] if level == "HIGH" else []
        found = tool(root, "blender_review", f"reviewed-{level}", *options, scene=model)
        faults = {k: found["totals"][k] for k in ("flow_other_faces", "flow_high_poles", "flow_skewed_quads", "flow_stretched_quads", "crossing_pairs", "inside_out_shells")}
        assert not any(faults.values()) and found["uv_overlap"]["positive_area_pairs"] == 0, (level, faults, found["uv_overlap"])

    def painted():
        options = ["--views", root / "views.json", "--height", "1", "--size", "512", "--collection", "HIGH", "--include", "^Dress$"]
        tool(root, "project_colors", "painted", *options, "--save", root / "painted.blend", scene=model)
        tool(root, "project_colors", "painted", *options, scene=model, fail=True)
        blender(FIGURE, "tools", root, SCRIPTS, scene=root / "painted.blend")

    blender(DOLL, root, SCRIPTS)
    together(
        lambda: blender(FIGURE, "views", root, SCRIPTS),
        lambda: blender(study, "--views", root / "views.json", "--height", "1", "--out", root / "study"),
    )
    blender(FIGURE, "drawing", root, SCRIPTS)
    ready = together(
        lambda: traced("drawn", "rough.json"),
        lambda: traced("drawn-face", "rough-face.json"),
        lambda: tool(root, "measure_sheet", "measured", "--study", root / "study", "--view", "front", "--rows", "350:426:6", "--trace", "Dress", "210"),
    )
    assert ready[:2] == [True, False]
    blender(FIGURE, "parts", root, SCRIPTS)
    together(
        lambda: stopped("early", "early.json", "Outline the whole character before you build", "outlines missing"),
        lambda: stopped("unread", "parts.json", "face: the mesh is new", "Stopped after the face", "Not built: Hair cap"),
        lambda: stopped("flawed", "flawed.json", "Lash leaves side/Lash", "Splinter: 2 quads over 12 times longer than wide", "face: no part follows Brow", "Stopped after the face"),
        lambda: blender(build, "--parts", root / "noted.json", "--level", "both", "--final", "--out", model, limit=600),
    )
    saved = digest(model)
    blender(build, "--parts", root / "noted.json", "--out", model, fail=True)
    together(
        lambda: blender(FIGURE, "same", root, SCRIPTS, SCRIPTS.parent / "references" / "doll"),
        lambda: blender(FIGURE, "judge", root, SCRIPTS, scene=model),
        *(lambda level=level, view=view, floor=floor, drift=drift: held(level, view, floor, drift) for level, floor, drift in (("HIGH", 0.975, 0), ("LOW", 0.955, 2)) for view in ("front", "side")),
        *(lambda level=level: reviewed(level) for level in ("HIGH", "LOW")),
        painted,
    )
    assert digest(model) == saved


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run tests with Python assertions enabled.")
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".smoke-") as temporary, ThreadPoolExecutor() as pool:
        jobs = []
        for run in (test_review, test_outline, test_body, test_build, test_figure):
            folder = Path(temporary) / run.__name__
            folder.mkdir()
            jobs.append(pool.submit(run, folder))
        version = [job.result() for job in jobs][0]
    print(
        f"Blender {version} passed stage, mesh, UV, bake mask, quad loop, edge flow, clay, silhouette, parametric body, "
        "measuring, study, tracing, part building, outline match, mesh faults, color projection, soundness, bending and source integrity checks."
    )
