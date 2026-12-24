# Reference and review tools

Set the shell variable `SKILL` to the absolute directory containing `SKILL.md`. Run commands in a writable project workspace with new output paths. The Blender scripts run in separate background processes. Never paste a scene initialization command into a live session. These examples assume a POSIX shell.

For a sheet with front and side views start with [Read the picture](outline.md) and [Sculpt the parts](build-parts.md). They cover `study_sheet.py`, `trace_sheet.py`, `shape_kit.py` and `overlay.py`. The tools below measure, compare and review whatever the model was built with.

## Run the tools

The examples call `blender` and `python3`. Neither name exists on every machine, and a command that does not start is no reason to skip its step.

| Problem | Do this |
| --- | --- |
| `blender` is not found | Look for the program, such as `C:/Program Files/Blender Foundation/*/blender.exe` or `/Applications/Blender.app/Contents/MacOS/Blender`, and call it by its full path. In bash `blender() { "/full/path/to/blender" "$@"; }` keeps every example as it is. The commands that the tools print already hold the path that last worked |
| `python3` is not found | `python` or `py` on Windows. Without any, `blender --background --factory-startup --python "$SKILL/scripts/steps.py" -- study` |
| PowerShell | The functions, `$PWD/name` in bash quoting and `\` line ends are POSIX. Use Git Bash, or write the command on one line. A quoted program path needs `& ` in front |

## What each script does

- `scripts/study_sheet.py` separates the figures of a sheet, holds the views to one frame, draws the lines of every view and writes the close-ups.
- `scripts/measure_sheet.py` prints positions, edges and colors along rows, columns or slanted lines.
- `scripts/trace_sheet.py` lays the curves you typed over the picture, pulls them onto the drawn lines beside them and shows them enlarged. Use it for the face and for any other curve worth checking before it is built.
- `scripts/proportions.py` lays an average drawn skull and body over the sheet for what hair and clothes hide, and writes the lines as numbers.
- `scripts/shape_kit.py` is the import for a character script: quad heads, locks, tubes, cloth, plates, trim, materials and saving.
- `scripts/head_check.py` sets the bald head beside a human head at five angles and beside every angled picture you were given, and measures the skull and the cheek.
- `scripts/overlay.py` shows the reference, the model and the lines of the picture over the model, plus the model from its turned sides.
- `scripts/outline_check.py` measures the outline of the whole figure in every view, draws it over the sheet and writes both edges at every height as a table.
- `scripts/part_check.py` sets every area of the finished model beside the same area of the sheet, frames what differs in color or outline, shows the mesh of every area, opens a line for each item and names parts that hang free.
- `scripts/deliver.py` checks the finished model against its study, writes the file to hand over, opens it again and lists what the user has to know.
- `scripts/stop_check.py` needs no call. In Claude Code it [runs when a turn ends](#when-a-turn-ends).
- `scripts/blender_review.py` inspects a scene without saving it: edge flow and crossing shells with a pass or a fail, UV overlap, triangle budgets, bake misses, and matched clay or wireframe views.
- `scripts/silhouette_check.py` looks into one view alone, also without a study, and tells a framing error from a shape error.
- `scripts/project_colors.py` projects the colors of the reference views onto the finished model.
- `scripts/parametric_body.py` generates a quad body, or its hands, feet, arms and legs, from measured lengths, with joint centers and an optional rig. It needs a 75 MiB download.
- `scripts/bend_check.py` compares how a detailed and a light mesh hold their shape at bent joints. `scripts/quad_loops.py` builds quad rings, capped orbs and tubes with predictable face counts.
- `scripts/reference_stage.py` builds an editable Blender reference stage from recorded landmarks. `scripts/view_checks.py` reserves frame ranges of footage and scores contour samples.

## See which steps are done

`steps.py` reads the study folder and `items.md` and prints the state of every step, then the open ones with the command for each. It runs with plain Python 3.

```bash
python3 "$SKILL/scripts/steps.py" study
```

```text
Step 1   task       Make her from this sheet, for a poster
Step 3   items      21 of 21 pictures listed, 58 items
Step 4   rows       front 100%, left 98%, back 0%
Step 6   curves     front 5, left 5, back 0
Step 7   sheets     9 of 9 opened
Step 7   bald head  checked beside the human head
Step 8   parts      41 of 58 items built
Step 8   overlay    every built part was laid under the picture
Step 11  outline    not measured
Step 11  leftovers  3 open of 9
Step 13  look       not yet
Step 13  delivery   not yet
Next, steps 8 to 10: 17 items in items.md name no object yet, first Bang, Side lock, Collar, Cuff and 13 more.
Open again before you type their numbers: study/01-head-front.png, study/03-body-front.png
Study: F:/work/mei/study
```

| Kept by the tools | Holds |
| --- | --- |
| `items.md` | Your answers. The tools open the headings, you write behind them |
| `progress.md` | Every run with its time, and the state of every step. The tools rewrite it, so write nothing into it |
| `study/steps.jsonl`, `study/looks/` | What the tools remember. A line that no tool wrote is refused |

**Codes.** Every picture that a step asks you to open holds five characters somewhere, drawn anew and at another place each time. Only a seal of the code is stored, so the code can be read off the picture and nowhere else.

`Figure`, `overlay.py` and `silhouette_check.py --study` stop with `Not yet` until the task is written, every picture is listed with its code, the rows cover 80% of the height in front and from the side, and a curve of the face is traced in both, in a run whose pictures were opened. All three also wait for the bold [pictures](pictures.md) of step 7, and `Figure.save` for those of steps 8 to 10. A picture that is missing from this copy of the skill is not asked for. The outline of the whole figure waits until every object named in `items.md` was in a run of `overlay.py` whose codes stand under `Runs`. One run covers every part in the file, a figure in perspective is not asked. An item ends with `-> left out: ` only for a reason about the figure, such as a sock that no view shows, or with the words of the user.

After `READY` the same command goes on with steps 14 to 23 in `finish.md`, beside `items.md`. A line is closed by the files behind it, which have to exist, or by `not asked: why` for steps 14 to 21. For an existing model without a study, `python3 "$SKILL/scripts/steps.py" PROJECT --finish` keeps the same list in the folder of the project.

To compare a model that was not built from the study, such as one you were asked to review, pass `--finished` to `overlay.py` and `silhouette_check.py`.

## When a turn ends

`SKILL.md` carries a hook for Claude Code, which runs `stop_check.py` whenever the agent ends a turn after the skill was loaded. It changes no settings and is gone with the session.

| At the end of the turn | It does |
| --- | --- |
| A step is open on a character that was worked on in this session | Sends the agent back to that step |
| The agent stops again without having done anything | Lets it stop and tells the user which step is open |
| Every step is closed, and the answer does not name `handover.md` | Asks for it once |
| Geometry was built and there is neither a study nor a `finish.md` | Asks once for step 1 |
| The user asked for a stopping point, a question or something else | The agent says so and stops. It is asked at most once per state of the work, and never while a task runs in the background |

Claude Code may announce the reminder as a stop hook problem. Nothing is broken then. The hook runs only when the skill was loaded as a skill, not when an agent was told to read the file `SKILL.md`.

Codex takes no hooks from a skill. The user can add the same check to `~/.codex/hooks.json` and approve it once with `/hooks`. This changes their settings, so leave it to them. `--every-session` keeps it quiet in sessions that never opened the skill:

```json
{"hooks": {"Stop": [{"hooks": [{
  "type": "command",
  "command": "python3 ~/.codex/skills/blender-character-modeling/scripts/stop_check.py --every-session",
  "commandWindows": "python C:/Users/NAME/.codex/skills/blender-character-modeling/scripts/stop_check.py --every-session",
  "timeout": 60
}]}]}}
```

Without a hook the tools alone hold the order, and `progress.md` shows where the character stands.

## Set the bald head beside a human one

`head_check.py` opens the file with the bald head, renders it in clay at 0, 20, 40, 60 and 90 degrees above a [human head](parametric-body.md) of the same face height, adds every angled picture from `views.json`, and measures the skull and the cheek. The red line at 90 degrees is a human skull of the height of yours. [Set it beside a human head](build-parts.md#set-it-beside-a-human-head) tells how to read it.

```bash
blender --background --factory-startup --disable-autoexec "$PWD/build-01-head.blend" \
  --python-exit-code 1 --python "$SKILL/scripts/head_check.py" -- \
  --study "$PWD/study" --out "$PWD/head-01"
```

| Number | Human head | Passes |
| --- | --- | --- |
| Height of the eye, from chin to crown | 53%, [drawn 44%](proportions.md#head) | 39% to 57% |
| Breadth and length of the skull, in shares of its height | 70% and 87% | 60% to 80% and 78% to 95% |
| How far the back of the head falls short of a human one between the ear lobe and the brow, as a share of its length | | Up to 8% |
| How far the cheek stands past the eye socket in the outline from 40 degrees, as a share of chin to eye | 2.5% | 1% to 6% |
| Hollows and ridges, the sharpest inward bend from the eye down to the chin | 0.4 | Up to 1.5 |
| How much bigger the face is than the drawn `jaw` and `profile` | | Up to 3% of chin to eye |

- `NOT YET` names the number and what to change, such as a row of the cheek table or the nape line. When the character is meant to differ, such as a gaunt old man, `--explain "his cheeks are sunken in the concept"` accepts it, and the reason reaches the user.
- It also names a lash, a brow or a lid whose outer end runs back along the side of the head. Hair hides that fault later.
- `--head NAME --levels CHIN,MOUTH,NOSE,EYE,BROW` checks a head that `head(face)` did not build.

## Measure the outline of the whole figure

`outline_check.py` compares the model with every view of the study at once and writes the numbers down. [Measure the whole figure](build-parts.md#measure-the-whole-figure) tells how to read them.

```bash
blender --background --factory-startup --disable-autoexec "$PWD/build-05.blend" \
  --python-exit-code 1 --python "$SKILL/scripts/outline_check.py" -- \
  --study "$PWD/study" --out "$PWD/outline-01"
```

| Output | Holds |
| --- | --- |
| `lines.png` | Every view of the sheet, its outline in red, that of the model in blue, dark where they coincide |
| `outline.md` | Overlap and edge error of every view, how far the middle of the trunk and of the legs sits off, and both edges of sheet and model at 90 heights. `--rows` changes the count |
| `<view>/` | What [`silhouette_check.py`](#compare-the-outline-with-a-reference-view) writes, with the largest mismatches in `report.json` |

- It passes and fails nothing. `part_check.py` and `deliver.py` ask whether a figure with every item on it was measured, and whether `items.md` answers for every view.
- A run on an unfinished figure writes the same files and does not count.
- After a correction run it again. Your lines in `items.md` stay, write the new code.

## Set every part beside the sheet

`part_check.py` opens the colored build, photographs it in the frame of every close-up of the study and writes one picture per close-up, the sheet first and the model below or beside it, plus one picture of the mesh per area. [Set every part beside the sheet](build-parts.md#set-every-part-beside-the-sheet) tells how to read them and what to write.

```bash
blender --background --factory-startup --disable-autoexec "$PWD/build-12.blend" \
  --python-exit-code 1 --python "$SKILL/scripts/part_check.py" -- \
  --study "$PWD/study" --out "$PWD/parts-01"
```

- **Pink frames.** Color and outline of sheet and model are compared pixel by pixel, each with the most similar one within 0.6% of the figure's height, so that a line drawn a hair beside its place is no difference. What is left and large enough gets a frame, on the face from a smaller size on. A frame says that something differs, never what. Faint stains and soft dents stay below it and are yours to find.
- It opens the lines in `items.md`, and `deliver.py` reads them there. [What may stay](build-parts.md#what-may-stay) tells which reasons count.
- Keep the directory of the last look. The next run compares its pictures with the new ones and asks only about those that changed.
- The look counts for the file it was taken on. After any change, also of a color, run it on the new build.
- `--flat` is for a character that keeps flat colors, `--collection NAME` for a file that holds more than the character.
- A view drawn in perspective has no frames. The model stands beside it from the side that `turn` names in `views.json`, and your eye decides. Compare a render from the source camera as well.

## Hand over the model

`deliver.py` opens the finished build, checks it against the study and copies it to `--save` when every check passes. A failed run saves no model, lists what is open and exits with an error. Its pictures stay in `--out` either way.

```bash
blender --background --factory-startup --disable-autoexec "$PWD/build-12.blend" \
  --python-exit-code 1 --python "$SKILL/scripts/deliver.py" -- \
  --study "$PWD/study" --out "$PWD/delivery-01" --save "$PWD/Character.blend"
```

| Check | Passes when |
| --- | --- |
| Items | Every item in `items.md` names objects that are in the file, or ends with `-> texture` or `-> left out: why`. No leftover is open |
| Whole figure | [The outline was measured in every view](#measure-the-outline-of-the-whole-figure) and `items.md` answers for each |
| Parts | [Every picture of the look](#set-every-part-beside-the-sheet) was opened, every frame and wireframe is described, every line says `same` or ends with `-> stays: ` and [a reason that counts](build-parts.md#what-may-stay), and the look was taken on this file |
| Loose parts | Every part comes within a thousandth of the figure's height of the rest, or rings it or lies inside it like a bracelet on an arm. `--explain "Halo=it floats above the head in the sheet"` accepts one that hangs free |
| Bald head | It was checked, its lines in `items.md` are written, and it moved by less than 2.5% of chin to eye since. A character without a human face has the line `- none: ` and why there |
| Outline | The model overlaps the drawn figure by 94% or more in every view. Between 85% and 94% it needs a reason, which counts once the outline was measured on two builds or names two views that contradict each other |
| Mesh | No face without four sides, no skewed quad, no face through its own shell, no shell inside out |
| Colors | A material carries a picture of the sheet, made by `project_colors.py`, and every picture is packed |

- `--explain left="the sheet draws the bag on the other hip in this view"` gives the reason for one view, `--explain colors="..."` the reason for flat colors. The reasons end up in the report and the user reads them, so name what differs and why it stays. Correct the model where it can be corrected.
- Read `outline-<view>/overlay.png` first when a view fails: red is missing, blue is too much. A model that sits off as a whole is moved before any part is changed.
- The `READY` lines hold the path, the overlap of every view, the triangle counts and what is left to [judge by eye](#audit-edge-flow). Three files in `--out` belong into the handoff:

| File | Holds |
| --- | --- |
| `handover.md` | The request, everything that still differs with its reason, what was left out, only painted or not compared, and questions the user has not answered |
| `differences.png` | The framed places that stay different, sheet and model side by side, the largest first |
| `reopened.json` | What stands in the saved file after it was opened again: meshes, faces, materials, pictures. It closes step 23 for a .blend without other exports |
- Run it on the build again after any later change. `steps.py` reports a delivered file that changed after it passed.

## Build an orthographic guide scene

Use `reference_stage.py` for near-orthographic art. Match perspective and pose separately for a posed illustration. Record pixel coordinates from the top left with Y positive downward. Use consistent anatomical or silhouette endpoints for normalization across views.

A minimal `front.json` with optional measurement spans and inferred landmarks looks like this.

```json
{
  "image_size": [800, 1200],
  "axis_x": 400,
  "top_y": 60,
  "ground_y": 1140,
  "landmarks": {
    "Crown": [400, 91],
    "Chin": [400, 230],
    "Coat.Left": [248, 298],
    "Coat.Right": [552, 298]
  },
  "inferred": ["Crown"],
  "spans": {"Coat width": ["Coat.Left", "Coat.Right"]}
}
```

Only the front JSON is required as input. Supply either image and the profile JSON when available. Image dimensions must agree with the corresponding JSON.

```bash
blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
  --python "$SKILL/scripts/reference_stage.py" -- \
  --front front.json --front-image front.png \
  --profile profile.json --profile-image profile.png --profile-facing left \
  --out stage-v01.blend
```

- Height from `top_y` to `ground_y` is one Blender unit. X runs across the front image, Z points up and the character faces negative Y. With the nose pointing to screen left in the profile, the camera sits at positive X. Use `--profile-facing right` for a right-facing plate.
- In the Outliner, switch the eye icons of `Guides | Front` and `Guides | Profile`. Select the corresponding `Orthographic` camera and use **Set Active Camera**. Enable overlays. Packed image empties stay out of renders.
- Named axes mark observed positions and spheres mark inferred ones. The Text Editor contains `Reference measurements.json` with normalized coordinates, horizontal spans and profile-minus-front height residuals for matching names. Spans only measure the horizontal component. Reuse a label across views only for the same feature.
- The JSON records the initial stage. Moving guides does not recompute it. Change the source coordinates and regenerate a new version for repeatable measurements.

## Measure a sheet

`measure_sheet.py` reads positions and colors off one view as numbers. Point it at a study, or pass the single-view options `--sheet`, `--image`, `--crop`, `--view` and `--height` described [below](#compare-the-outline-with-a-reference-view).

```bash
blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
  --python "$SKILL/scripts/measure_sheet.py" -- \
  --study study --view front --rows 180:300:4 --split 0.12 --out rows-head
```

- Give one of `--rows FIRST:LAST:STEP` and `--columns FIRST:LAST:STEP` in image pixels, `--along X0 Y0 X1 Y1 STEP` for cuts square to a slanted limb, or `--grid STEP` for the enlarged view under a grid of Blender units.
- Each line prints its runs as `low high color`, in Blender units. Without `--split` a run ends at the background. With it a run also ends where the color changes by that much, so hair, skin and cloth separate. 0.12 suits flat colors.
- `--trace NAME AT` follows one run from pixel `AT` of the first line through all of them. Its table of `[z, low, high]` rows can go straight into a loft. `check` lists the places where the run jumps.
- Look at `lines.png` before using the numbers.

## Compare the outline with a reference view

[`deliver.py`](#hand-over-the-model) runs this in every view of the study. Run it on its own to look into one view, or for a model that has no study. While you shape a part, the picture of `overlay.py` is enough.

`silhouette_check.py` renders one orthographic side of the model into the pixel grid of the reference and compares the two outlines. It reads the same JSON as the guide scene. When a turnaround sheet holds several figures, write one JSON per figure with its own `axis_x` and isolate the figure with `--crop`.

```bash
blender --background --factory-startup --disable-autoexec character.blend \
  --python-exit-code 1 --python "$SKILL/scripts/silhouette_check.py" -- \
  --sheet front.json --image turnaround.png --crop 0 40 726 1056 \
  --view front --height 1.6 --collection Character --out outline-front
```

After `study_sheet.py`, replace `--sheet`, `--image`, `--crop` and `--height` with `--study study`.

- `--height` is the distance from `ground_y` to `top_y` in Blender units. It is 1 for a model built on the guide scene. The character stands at Z 0 with `axis_x` on the world origin.
- `--view` names the side the camera looks from: `front`, `back`, `side_pos_x` or `side_neg_x`. A profile with the nose pointing to screen left is `side_pos_x`.
- The script separates the character from a plain, shaded or transparent background and leaves out the soft shadow on the floor. `--keep-shadow` keeps it, for pale shoes without an outline. Give `--gap X Y` for background that the figure closes in, such as between the legs. Bridge horizontal rule lines with `--guide-rows FIRST:LAST`, counting rows from 0 at the top. Drop a label or a neighbor's hand with `--ignore X0 Y0 X1 Y1`. Repeat either option as needed. For a busy background, paint a white-on-black mask at the same size and pass it as `--image` with `--mask`.

Read the output in this order.

1. **`overlay.png`.** Gray is shared, red exists only in the reference, blue only in the model. Red outside the drawn character means the mask is wrong. Fix the mask before reading any number.
2. **`best_fit`.** The shift and scale of the model's picture that overlap the reference most. If it beats `overlap` by 0.01 or more, the frame is off. Copy its `axis_x` and `ground_y` into the JSON, pass its `height` and run again. Edit geometry only after the frame holds.
3. **`worst`.** The largest mismatches with their image pixel and model position. `missing` needs more volume there and `extra` needs less.

For scale: a figure sculpted this way, 890 pixels tall, ended at 96 to 97% overlap with a median edge error of 1 pixel. Look at every `worst` entry, correct what the eye confirms and name the rest, such as two reference views that contradict each other. Inner features and depth along the camera axis need their own checks.

## Reserve and score unseen views

`view_checks.py` uses standard Python 3. Pick contiguous intervals **before** fitting. For an eight-frame example, reserve frames 3–4 and keep neighbors 2 and 5 out of fitting. Repeat `--holdout START:END` for additional ranges. Frames are one-based and inclusive. `--loop` wraps the guard band across the ends of a cyclic sequence.

```bash
python3 "$SKILL/scripts/view_checks.py" split --frames 8 \
  --holdout 3:4 --guard 1 --output plan.json
python3 "$SKILL/scripts/view_checks.py" score contours.csv \
  --plan plan.json --output score.json
```

Use one of the following CSV schemas. The script scores measurements you supply. It does not extract contours or estimate camera parameters.

```csv
frame,point,reference_y,baseline_y,candidate_y
3,x255,80,83,81
3,x256,81,85,80
3,x257,82,87,83
4,x257,83,84,85
```

Alternatively, provide per-frame mean absolute errors over the same valid samples.

```csv
frame,count,baseline_mae,candidate_mae
3,3,4,1
4,1,1,2
```

Both examples give a point-weighted MAE of 3.25 px before and 1.25 px after. Frame 4 regresses. A negative `delta` means the candidate improved. `reduction_percent` is null when the baseline error is zero. With `--plan`, every reserved frame must be present. Without a plan, the report scores all supplied frames. A plan cannot establish that a fitting procedure honored the split.

Use corresponding visible columns in the original pixel grid. Declare exclusions and occlusions before comparing variants. Never mix unscaled crops or count a point twice. When the contour is not single-valued along Y, use an appropriate distance metric outside this helper.

## Inspect a saved Blender scene

For a quick inventory omit `--clay`. For matched views, run the baseline first, then pass its report to the revision. Use fresh output directories.

```bash
blender --background --factory-startup --disable-autoexec before.blend \
  --python-exit-code 1 --python "$SKILL/scripts/blender_review.py" -- \
  --collection Character --frame 1 --out before --clay --size 512
blender --background --factory-startup --disable-autoexec after.blend \
  --python-exit-code 1 --python "$SKILL/scripts/blender_review.py" -- \
  --collection Character --frame 1 --out after --clay --size 512 \
  --framing before/report.json
```

- `--scene` and `--collection` use exact names. Defaults are the current scene and all eligible meshes. Collections include descendants. The tool considers mesh objects visible in the active view layer and enabled for rendering. `--include` and `--exclude` search object names with case-sensitive regular expressions. Exclusion takes precedence. Check `skipped` and `objects` in `report.json`.
- Counts distinguish base vertices, polygons and triangles from evaluated geometry at the requested frame. The dependency graph uses viewport modifier settings. Inspect render-only modifiers, subdivision levels, instances, curves, hair systems and exporter triangulation separately. Boundary edges may be intentional openings. Shape key values summarize the current state.
- If an outline comes from a modifier, try `--exclude-modifier '^Ink'` on a diagnostic run. The script sets the frame first, temporarily mutes matching viewport visibility drivers and verifies the evaluated flags. Inspect `suppressed` and compare triangle counts. The source file stays unchanged. For a separate outline object, use `--exclude` instead.
- `--clay` produces seven square transparent PNGs with Cycles on CPU. Cameras look from negative Y, positive X with negative Y, positive X, positive Y, negative X, negative X with positive Y, and from above. Lighting turns with the camera. Inspect `framing.possible_crop` when reusing a report. Choose equivalent scene units, object transforms and pose. The tool does not register assets.
- `--soundness` reports `crossing_pairs`, faces of one connected shell that cut through each other, and `inside_out_shells`, whose faces look inward. Mute an inverted-hull outline with `--exclude-modifier` first, because it is an inside-out shell on purpose. `shape_kit.py` names that modifier `Outline`.
- Clay uses opaque copies of evaluated meshes. It ignores shaders, alpha cards and shader displacement. Separate accessories, outline geometry and solids before diagnosing anatomy. Also render the matched source camera in the intended material setup.

### UV overlap within one texture set

The default audit reports the base render UV layer per object, collapsed triangles, negative orientation, corners outside the unit square and non-finite UVs. An explicit shader UV Map node can select a different layer. Verify the node tree first.

```bash
blender --background --factory-startup --disable-autoexec character.blend \
  --python-exit-code 1 --python "$SKILL/scripts/blender_review.py" -- \
  --out skin-check --uv-domain '^(Face|Body)$' --uv-layer Skin
```

`--uv-domain` selects base polygons by material name regex. Include all materials sharing **one** intended paint surface. Repeat in separate runs for different atlases. For unassigned slots the name is the empty string. Without `--uv-layer`, the overlap test uses each mesh's render UV. The layer override applies to the overlap test and optional bake mask.

`uv_overlap.positive_area_pairs` counts intersecting triangle pairs across the selected objects. A shared edge or vertex alone is excluded. Examples identify up to twelve pairs by object and zero-based polygon index. Count pairs separately from overlapped area or bad islands. Inspect intentional stacks, mirrored parts and tiny slivers individually. The test uses raw UV coordinates, skips non-finite or collapsed triangles (area at most 1e-12), and uses a 1e-10 UV distance tolerance. It does not simulate wrapping, modifiers, shader transforms, padding or mip bleed. A very dense selection can exceed the candidate limit. A partial check cannot certify a full atlas.

## Audit edge flow

A cage can be all quads, closed and manifold while its rows are sheared, bunched or cut across the features. Measure the shape of the quads, then look at the wireframe. Run it on each part once its shape holds and repair what it shows once. Before UVs and color run it on the whole figure until it passes. `deliver.py` runs it once more on the file you hand over.

```bash
blender --background --factory-startup --disable-autoexec character.blend \
  --python-exit-code 1 --python "$SKILL/scripts/blender_review.py" -- \
  --include '^Head$' --exclude-modifier '^Subdivision$' \
  --edge-flow --clay --wire --size 1024 --out edge-flow
```

- `--edge-flow` measures the base cage of each object. `skewed_quads` have a corner under 20 or over 160 degrees. `stretched_quads` are longer than 12:1. `crowded_quads` have under a tenth of the object's median area, and `crowded_area_percent` is the surface they cover. `poles` counts vertices inside the surface by edge number, leaving out the regular four. `high_poles` have six or more edges. `examples` lists the worst twelve of each with an index and a world position. Totals carry the prefix `flow_`.
- `openings` lists each open edge with its point count and the number of closed `rings` around it. An eye or a mouth needs at least 3, an ear or an armhole 2.
- With `--soundness` the last lines say `MESH PASSES` or `MESH FAILS` with the worst parts, then what is left to judge by eye.
- `--wire` draws the evaluated edges on the clay views. Together with `--edge-flow` it paints quads that are skewed or stretched red, as long as no modifier changes the face count. Mute the Subdivision modifier by name to see the cage itself. Run the whole character once, then the head, hands and feet alone with `--include`.

![Two cages of the same head](edge-flow.jpg)

Both heads are all quads and share one silhouette. On the left, rows bunch into a band across the cheek, pass straight through the lips and leave the crown open. On the right, loops close around the eye, lips and ear root, spacing stays even, poles sit on the forehead and cheek, and a grid closes the crown. The [same picture with a whole figure below it](pictures/16-wireframe.jpg) shows how close and how far to look: single parts first, then front and three quarters.

A cage passes when all of these hold. The script decides the first point, your eye the others.

- `other_faces`, `skewed_quads` and, with `--soundness`, `crossing_pairs` and `inside_out_shells` are 0.
- Every `high_poles` example sits at a notch in an open or folded edge, or where another part always covers it.
- Every `stretched_quads` example lies on a strip that stays straight, such as trim, a hair lock or the rim of a slit.
- Every `crowded_quads` example lies on a feature that is itself small, such as an eyelid or a knot. Rows piling up on a smooth form, such as the end of a hair bun, need fewer loops there.
- In the wireframe, closed loops surround each eye opening, the lips, and the root of each ear and finger.
- Row spacing changes gradually between features, with no bunched band. Edges run along or across the form.

## Build predictable quad strips

Use `scripts/quad_loops.py` from a modeling script. The module uses standard Python and returns positions and ordered quads. For example, with the skill's scripts directory on the Python path, create a detached Blender mesh for fitting.

```python
import bpy
from quad_loops import orb

vertices, faces = orb(segments=12, bands=6)
mesh = bpy.data.meshes.new("Orb cage")
mesh.from_pydata(vertices, [], faces)
mesh.update()
```

- `orb(segments, bands)` has unit radius, two poles and `bands - 1` perimeter rings. It gives `segments × (bands - 1)` quads. With 12 × 6 the cost is 120 triangles. With 12 × 8 it is 168. Fit the mesh and inspect the result before committing it.
- `shell(rings, poles=(start, end))` joins profiles sampled at corresponding indices, then caps the ends. Each ring contains the same even number of XYZ positions ordered counterclockwise when viewed from the end toward the start. Supply distinct pole points slightly beyond the end rings. Each pair of polar sectors forms a quad. Fixed triangulation splits corners 0 and 2 to restore spokes. Use `shell(rings)` for open ends or `shell(rings, cyclic=True)` for a belt or trim. Omit repeated closure points and the duplicate closing ring.
- The functions connect the supplied samples. The caller controls section frames, twist, surface fitting and material assignment. Inspect concavity, winding, intersections and the actual fixed diagonals. Neither helper modifies an existing object or performs projection.

## Compare both versions in motion

`bend_check.py` bends a light mesh and its detailed source together and measures the gap between the two surfaces. Run it before UVs, when changing the rows is still cheap.

```bash
blender --background --factory-startup --disable-autoexec character.blend \
  --python-exit-code 1 --python "$SKILL/scripts/bend_check.py" -- \
  --high HIGH --low LOW --joints joints.json --exclude-modifier '^Outline$' --out bend-check
```

```json
[{"name": "Elbow", "from": [0.2, 0, 1.4], "at": [0.45, 0.01, 1.4], "to": [0.68, 0, 1.4], "axis": [0, 0, 1], "degrees": 90, "parts": ["Arm.L"]}]
```

- `from`, `at` and `to` are the joint before, the bending joint and the joint after it. `axis` is the hinge and `zone` the length over which the skin weights change. `parts` limits the test to those objects, without a leading `LOW `.
- `straight`, `half` and `full` give the largest gap in Blender units before, midway and at the full angle. A gap that grows with the angle comes from the rows. `rings_now` shows where they sit, `rings_advised` the offsets from the joint that keep the shape best for 3, 4 and 5 rows.
- For an animated character pass `--frames FIRST:LAST:STEP` instead of `--joints`. Inspect the worst frames in the report.

## Project the reference colors

`project_colors.py` paints the orthographic reference views onto the UVs of the finished model, one texture per material. Each texel takes its color from the views that face it, away from drawn outlines and from parts in front.

```bash
blender --background --factory-startup --disable-autoexec character.blend \
  --python-exit-code 1 --python "$SKILL/scripts/project_colors.py" -- \
  --views views.json --height 1.6 --collection HIGH --include '^(Coat|Boot)' \
  --size 2048 --out painted --save character-painted.blend
```

- It reads the `views.json` of the study. A copy made for this purpose may add `weight`, `include` and `exclude` (object name patterns), `inset` (pixels to stay away from the outer contour) and `clearance` (pixels to stay away from a part in front) to a view.
- `--keep-color '#1c2030'` accepts only pixels near that color and keeps ink, skin or a neighbor's color out of a plain garment. `--mirror` fills a hidden area from the other half of the body.
- `<material>-seen.png` is white where a view supplied the color. The rest was filled in from its surroundings, so paint it by hand or give it a plain color. `compare-<view>.png` shows sheet and model side by side.

## Review a triangle budget

Use a fresh output directory for each saved version. Scope the review to the visible character collection. Set the target for the selected LOD.

```bash
blender --background --factory-startup --disable-autoexec quads.blend \
  --python-exit-code 1 --python "$SKILL/scripts/blender_review.py" -- \
  --collection LOW --target-tris 5500 --out quad-review
blender --background --factory-startup --disable-autoexec low.blend \
  --python-exit-code 1 --python "$SKILL/scripts/blender_review.py" -- \
  --collection LOW --target-tris 5500 --out low-review --uv-domain '.*'
```

- `--target-tris N` enables `--low-poly`. Omit the target and pass `--low-poly` alone to inventory an unbudgeted mesh. Both write `parts.csv` and add `low_poly` to `report.json`. The signed delta equals evaluated viewport triangles minus the target. Positive means over budget. A delta is a measurement, so inspect the report even when the command succeeds.
- Compare base quads to base polygons. Check evaluated triangle faces, quads and n-gons separately from the tessellated total. Review non-manifold edge and vertex counts, inconsistent winding between adjacent faces, loose geometry and zero-area triangles. Open edges count as non-manifold. Check globally inverted shells, self-intersections, near-zero areas, contact and silhouette separately.
- Island counts use the **base render UV** across each mesh, connecting polygons only across a mesh edge with identical UVs at both endpoints. They ignore seam flags and material filtering. Missing layers are listed separately and contribute no islands. An alternate `--uv-layer` applies to overlap and mask checks only.
- Use `--uv-domain '.*'` only when all selected faces share one atlas. Compare each atlas separately otherwise. Excluded meshes, viewport-only settings, render-only modifiers and FBX import differences still need a separate check.

## Check projection coverage

Capture a black-and-white hit mask from the same selected-to-active bake before bleed. Use a verified hit channel or a diagnostic pass with white emission on the isolated sources and a black background. Keep the receiver UVs, donor alignment, cage, ray settings and resolution identical. Use zero margin and retain hits from all batches. Avoid deriving the mask by thresholding the color or normal texture.

```bash
blender --background --factory-startup --disable-autoexec low.blend \
  --python-exit-code 1 --python "$SKILL/scripts/blender_review.py" -- \
  --collection LOW --uv-domain '.*' --bake-mask hits.png \
  --target-tris 5500 --out projection-review
```

Use a single 0–1 UV tile and a flat image such as an opaque PNG. The mask is read as Non-Color with red ≥ 0.5 for a hit. `uv_overlap.bake_coverage` compares the union of base UV triangle footprints at pixel centers against the mask. It reports image dimensions, expected, hit and missed texels, hits outside the footprint and per-object misses. Boundary sampling may leave additional hits outside this footprint. Shared pixels count once in the total and once per participating object in the breakdown.

Check for missing objects, empty footprints, overlaps and skipped collapsed triangles before interpreting a zero miss count. Stacked islands can hide misses. A white mask cannot detect wrong-source hits, a bad tangent basis or an incorrect color space. Inspect actual shaded results at matched angles.
