# Blender Character Modeling

A Codex skill for building and revising editable 3D characters in Blender. It covers single-image blockouts, turnaround matching, turntable analysis, sculpting, retopology, UV repair, stylized shading and deformation checks.

The workflow separates camera and pose errors from anatomy, hair volume, clothing thickness and shading. It records which features are visible, which come from a reference mesh and which require a design decision. A single image leaves hidden surfaces uncertain.

[Read the skill](skills/blender-character-modeling/SKILL.md) · [Use the Blender and Python tools](skills/blender-character-modeling/references/tools.md)

## Install

From Codex with the skill installer available, use this request.

```text
$skill-installer Install https://github.com/SlaMakeGameNoCode/Skill3Dmodel/tree/main/skills/blender-character-modeling
```

Or copy the skill directory manually from a clone. This POSIX shell example preserves any existing installation.

```bash
git clone https://github.com/SlaMakeGameNoCode/Skill3Dmodel.git
cd Skill3Dmodel
dest="$HOME/.codex/skills"
if [ -n "$CODEX_HOME" ]; then dest="$CODEX_HOME/skills"; fi
mkdir -p "$dest"
if [ ! -e "$dest/blender-character-modeling" ] && [ ! -L "$dest/blender-character-modeling" ]; then
  cp -R skills/blender-character-modeling "$dest/"
else
  echo "Existing skill preserved. Compare the two directories before updating."
fi
```

Restart Codex to load the new skill. Attach references or point to local files the session can read. To create or inspect actual Blender assets, give the session access to Blender through a local executable or a Blender integration. The optional background scripts need the executable and its bundled Python environment.

## Try it

**Block out a character from one illustration**

```text
$blender-character-modeling Build an editable Blender blockout from the attached illustration.
Match the source camera and pose. Check the skull, hair envelope, shoulder girdle
and coat separately. Save a .blend, front and profile clay renders, and a list
of the main inferred forms.
```

**Correct a specific defect**

```text
$blender-character-modeling In a copy of my .blend, fix the lower eyelid in profile
and the thumb web during finger curl. Preserve the rig, UVs and existing shape keys.
Show the same angles before and after, including a half blink and a partial curl.
```

**Test a turntable revision**

```text
$blender-character-modeling Compare these two sculpts against my turntable.
Check camera registration, reserve contiguous validation angles, and evaluate
the jaw contour in source pixels. Report valid samples and any regressed frames.
```

**Review UVs before repainting**

```text
$blender-character-modeling Audit this character's UV sets and material bindings.
Check positive-area overlaps per texture set, mirrored islands, seam placement,
texel density and mip padding. Keep the source unchanged and prioritize the fixes.
```

## Run the examples

Run from the repository root. The example data is synthetic. The guides and measurements support modeling decisions. Creating a finished mesh, fitting a lens and extracting contours still require work in the modeling session.

```bash
SKILL="$PWD/skills/blender-character-modeling"
mkdir -p output
python3 "$SKILL/scripts/view_checks.py" split --frames 8 --holdout 3:4 \
  --guard 1 --output output/plan.json
python3 "$SKILL/scripts/view_checks.py" score examples/contours.csv \
  --plan output/plan.json
blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
  --python "$SKILL/scripts/reference_stage.py" -- \
  --front examples/front.json --profile examples/profile.json \
  --out output/stage.blend
```

Expect four held-out contour samples. The point-weighted mean absolute error falls from 3.25 to 1.25 pixels, while frame 4 gets worse. Open `output/stage.blend` to inspect normalized landmarks and orthographic cameras. The examples contain no image plates. Choose fresh output paths for another run.

## Verify the installation

```bash
python3 -m unittest discover -s tests -v
python3 tests/blender_smoke.py
```

The first command uses the Python standard library. The second runs background Blender sessions, creates temporary fixtures, verifies packed image guides, checks UV overlaps across objects and tests animated modifiers, matching camera framing, nonempty clay renders and source preservation. It was tested with Blender 5.3.0. Set `BLENDER_BIN` to a different executable or wrapper path and `SKILL_DIR` to an installed skill directory to exercise that copy. The tests require no production assets.
