# Blender Character Modeling

A Claude Code and Codex skill for building, optimizing and revising editable 3D characters in Blender. It covers single-image blockouts, turnaround matching, turntable analysis, sculpting, quad retopology, UV repair, high-to-low baking, stylized shading and deformation checks.

The v5 skill checks the drawing, the complete rough figure and each major part before the next dependent step. Each visible item has trace coordinates and each important area has its own measurements. A high silhouette overlap cannot compensate for a failed eye, jaw or hand.

The workflow separates camera and pose errors from anatomy, hair volume, clothing thickness and shading. It records which features are visible, which come from a reference mesh and which require a design decision. A single image leaves hidden surfaces uncertain.

[Read the skill](skills/blender-character-modeling/SKILL.md) · [Use the Blender and Python tools](skills/blender-character-modeling/references/tools.md)

## Start from an image

Attach the design and ask in your own words.

```text
$blender-character-modeling Dựng nhân vật theo ảnh này.
```

Study the subject, name the items and show the combined contour sheet before beginning 3D. Check the anatomical board, then the whole rough figure before adding detail. A detailed editable model (HIGH) is the default.

The nine phases are brief, study, contours, proportions, blockout, detailed units, HIGH verification, requested finishing and delivery. The [workflow](skills/blender-character-modeling/references/workflow.md) defines the stable 23 checks. Checks 14–21 follow the brief. Final views and reopening always apply. A user-supplied existing model has a separate finishing route.

## From a turnaround to a model

![Sheet, outlines, skull and face mesh, model, and outlines over the model](skills/blender-character-modeling/references/cheongsam-steps.jpg)

| Step | What happens |
| --- | --- |
| Study | Identify every feature and sample distinct image rows per view. |
| Contour | Assign or complete paths for each visible item. Inspect the seven groups and show combined images. |
| Proportions | Locate measurement anchors on the original, document hidden and unobserved dimensions, then verify a rough complete model. |
| Detail | Verify anatomy and identity separately. Check hair, body, clothing layers and accessories in independent cycles. |
| Compare | Verify the neutral base, each layer, the dressed silhouette and colored close-ups. |
| Deliver | Reopen HIGH, complete requested finishing, inspect final views and reimport each export. |

[Read the picture](skills/blender-character-modeling/references/outline.md) and [Sculpt the parts](skills/blender-character-modeling/references/build-parts.md) explain the work, with pictures of the same character at every step. Column 3 is the bald head as its script builds it, columns 4 and 5 show the finished model with closures, folds and painted colors.

![Dressed character from the front, the front left and the back, built by one script](skills/blender-character-modeling/references/cheongsam.jpg)

The [cheongsam](skills/blender-character-modeling/references/cheongsam/cheongsam.py) and [doll](skills/blender-character-modeling/references/doll/doll.py) scripts reproduce fixed teaching meshes in a new background session. Each takes an unused output .blend path. They grant no character workflow credit.

## How it is done, in pictures

Every step names the pictures to open before its numbers are typed: [Pictures for every step](skills/blender-character-modeling/references/pictures.md). They come with eight pages on form and edge flow, drawn from 87 videos about how anime game characters are modeled:

| Page | Answers |
| --- | --- |
| [Head and face](skills/blender-character-modeling/references/parts/head.md), [eyes, mouth, ears](skills/blender-character-modeling/references/parts/eyes-mouth-ears.md) | What the far cheek does at three quarters, how an eye is stacked, where the loops of a face run |
| [Hair](skills/blender-character-modeling/references/parts/hair.md) | Masses, one lock, hair as one closed mesh, braids |
| [Body](skills/blender-character-modeling/references/parts/body.md), [hands and feet](skills/blender-character-modeling/references/parts/hands-feet.md) | What an outline does between two rows, how a hand or foot is grown from a hexagon |
| [Clothes, shoes, accessories](skills/blender-character-modeling/references/parts/clothes.md) | Layers, folds, frills, lace, what to build and what to paint |
| [The mesh of a game character](skills/blender-character-modeling/references/game-mesh.md) | Where studios put their edges, how a row ends, counts per part, joints |
| [Normals, seams, triangles, paint](skills/blender-character-modeling/references/game-surface.md) | Where to cut each part, how to read a bad layout |

Most of the pictures are frames of those videos by [2AM](https://www.youtube.com/@2amgoodnight), cropped and labeled for study. The models in them belong to 2AM and to Kuro Games, HoYoverse, MICA Team, Hypergryph, Amazing Seasun Games, Hotta Studio, Pan Studio and Silver Studio. The foot of every picture names the video with the time, the character and its maker. The [credits](skills/blender-character-modeling/references/pictures/README.md) list them all.

## The order is checked

Run `python -X utf8 "$SKILL/scripts/steps.py" STUDY` to see the first open dependency. Follow [workflow](skills/blender-character-modeling/references/workflow.md) for the input formats, examples, revisions and final `--check`. Claude and Codex use the same gates. When updating an existing Claude installation, retain its skill-local Stop reminder. The shared package needs no global hook.

- Each run records actual files, per-part geometry and calibration. Review pictures individually and answer the questions next to the evidence. A five-character code records access only. At step 4.2 check the visible item, side, view and path for each trace key. Geometry checks compare actual cross sections and every projected path.
- Inspect the pink difference frames and wire flow. Describe measured mismatches and report what remains uncertain. If a critical error stalls, revisit the source, lens and construction. A face frame needs a correction or a recorded user decision. A conflict must link actual calibrated rows.
- Rendering a subset is useful for diagnosis. Recorded comparisons and exports require the whole rendered character. Unsupported visible geometry or inconsistent modifier settings stop the check by name. Preserve the original, realize instances and convert curves and other procedural parts in the audit copy.
- Check new colors on five additional turns, the visible length of painted marks and both ends of each narrow feature. For LOW record the receiving mesh of each baked mark. Inspect the reported angles and any surfaces with too few pixels.
- Changing geometry, measurements, assigned surfaces or the camera reopens the affected checks. Clarifying valid prose or confirming an unchanged color region owner keeps the measured work. A v3 or v4 study remains readable as history. Preserve it and use a new folder for a full v5 build. Keep the logs with their receipts.
- For an exception, follow [decision verification](skills/blender-character-modeling/references/workflow.md#decisions). A verified decision travels with the study on the same user account. A new frame, source or study requires its own evidence.
- For an existing supplied model, use `steps.py PROJECT --finish` with source provenance and the scoped evidence in `finish.json`. Use the local revision route for a narrow correction. A finish-only result leaves 1–13 unverified.

## Reference pack · Ren and Koharu

[Browse the references](ref/README.md) or open [Ren in Blender](ref/ren/ren-reference.blend). Keep the [ren folder](ref/ren/) intact so Blender can resolve the linked images. Frames 1–4 switch between the four camera views. The pack includes the original concept, white-background turnaround plates, both FBX inputs, a 4K base color map, diagnostic close-ups, a modeling video and a [Koharu contour exercise](ref/README.md#koharu).

The installation below includes the Jade Guardian example. Clone the repository to access the separate Ren and Koharu reference pack.

## Install

Copy the skill directory from a clone. For Claude Code use `~/.claude/skills`, for Codex `~/.codex/skills`. This POSIX shell example preserves any existing installation.

```bash
git clone https://github.com/SlaMakeGameNoCode/Skill3Dmodel.git
cd Skill3Dmodel
for dest in "$HOME/.claude/skills" "${CODEX_HOME:-$HOME/.codex}/skills"; do
  mkdir -p "$dest"
  if [ ! -e "$dest/blender-character-modeling" ] && [ ! -L "$dest/blender-character-modeling" ]; then
    cp -R skills/blender-character-modeling "$dest/"
  else
    echo "Existing skill preserved in $dest. Compare the two directories before updating."
  fi
done
```

Codex with the skill installer available can also take this request.

```text
$skill-installer Install https://github.com/SlaMakeGameNoCode/Skill3Dmodel/tree/main/skills/blender-character-modeling
```

For an existing installation, compare it with the current `skills/blender-character-modeling` folder and update that copy, preserving local edits. Start a new session to load the updated skill. In Claude Code call it as `/blender-character-modeling` or describe the task. In Codex write `$blender-character-modeling` as in the examples below. Attach references or point to local files the session can read. To create or inspect actual Blender assets, give the session access to Blender through a local executable or a Blender integration. The background scripts need the executable and its bundled Python environment.

## Try it

**Build a character from a turnaround**

```text
$blender-character-modeling Dựng nhân vật theo ảnh turnaround này.
Phân tích ảnh trước, cho tôi xem nét của đường bao ngoài, ngũ quan, tóc, thân, trang phục,
phụ kiện đè lên ảnh gốc. Cho xem đầu trọc trước khi lên tóc.
Dựng cả người bằng khối thô trước. Đo riêng từng vùng, kiểm tra từng bộ phận rồi mới làm phần phụ thuộc.
Nếu số đo chưa đạt, sửa và so lại với đúng góc máy. Nêu rõ phần bị che và phần chưa thể kết luận.
Kèm hình đè nét và ảnh lưới.
```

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

**Optimize an existing detailed character like the cat example**

```text
$blender-character-modeling Tối ưu nhân vật trong file Blender theo cách làm mẫu mèo.
Giữ nguyên HIGH. Lập bảng ngân sách khoảng 5.500 tris rồi dựng LOW bằng quad,
giữ từng bộ phận riêng. Không dùng Decimate, QEM hoặc gộp cạnh.
Kiểm tra đường bao, lưới mặt, tay và các khớp. Lưu bản quad với UV mới.
Chia tam giác Fixed trên bản giao, bake Base Color và Normal 2048 × 2048.
Mở lại file Blender, nhập thử FBX và cho xem wireframe cùng ảnh có texture.
```

**Generate a body at the design's proportions**

```text
$blender-character-modeling Dựng thân, tay và chân theo tỉ lệ đo trên ảnh turnaround này.
Dùng thân tham số làm nền, bỏ phần đầu, giữ tư thế T. Báo số đầu, độ dài từng đoạn
xương so với ảnh mẫu và số mặt bị lật.
```

**Measure a model against its turnaround**

```text
$blender-character-modeling So model này với bốn góc của ảnh turnaround.
Báo độ trùng đường bao từng góc, sửa lệch khung trước khi sửa hình,
rồi liệt kê những chỗ còn khác và vị trí trên model.
```

**Check a cage before calling it finished**

```text
$blender-character-modeling Soát lưới đầu, bàn tay và giày trong file này.
Cho xem wireframe từng phần, chỉ ra ô méo, cực nhiều cạnh, chỗ lưới dồn
và vòng lưới quanh mắt, miệng, tai. Sửa trên bản sao rồi soát lại.
```

## Edge flow · two cages of one head

![The same head before and after its cage was rebuilt](skills/blender-character-modeling/references/edge-flow.jpg)

Both cages are all quads with the same silhouette. The left one bunches rows across the cheek and runs them straight through the lips. The right one closes loops around the eye, lips and ear. The [edge flow audit](skills/blender-character-modeling/references/tools.md#audit-edge-flow) measures quad shape and poles, draws the wireframe and lists what a finished cage must show.

## Parametric body

`parametric_body.py` generates a quad body, or only its hands, feet, arms and legs, from bone lengths measured on the reference. It reports joint centers, head count and folded quads. The [guide](skills/blender-character-modeling/references/parametric-body.md) covers the download, the length and girth controls, posing and joining the parts to your own mesh.

The body model is [GNM Body 4.0](https://github.com/google/GNM) by Google, under the [Apache License 2.0](skills/blender-character-modeling/references/parametric-body/GNM-LICENSE.txt). The script is a modified version of its numpy forward pass. The weights are a separate 75 MiB download from Google and are not stored in this repository. One head cut from the model, `human-head.npz`, is included under the same license as the ruler for every bald head. The hand of the cheongsam example was generated with it and keeps the notice inside its file.

## Low-poly example · Mèo múa lân

| Detailed source | Editable cage | Delivery wireframe | Textured LOW |
| --- | --- | --- | --- |
| ![High-poly cat](skills/blender-character-modeling/references/jade-guardian/high-front.jpg) | ![2,750 quads](skills/blender-character-modeling/references/jade-guardian/quads-front.jpg) | ![5,500 triangles](skills/blender-character-modeling/references/jade-guardian/tris-front.jpg) | ![Cat with baked color and normals](skills/blender-character-modeling/references/jade-guardian/low-front.jpg) |

The [optimization guide](skills/blender-character-modeling/references/low-poly-optimization.md) explains how to preserve the source, budget and fit separate parts, keep editable loops and check a bake before export. The [illustrated example](skills/blender-character-modeling/references/jade-guardian.md) includes the original four-view design, artist topology references, annotated corrections, wireframes, atlas previews and counts for all 120 LOW meshes. The example's 5,500 triangles and two 2,048 px maps describe one static asset. Choose targets for your own project.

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
  --front "$PWD/examples/front.json" --profile "$PWD/examples/profile.json" \
  --out "$PWD/output/stage.blend"
```

Expect four held-out contour samples. The point-weighted mean absolute error falls from 3.25 to 1.25 pixels, while frame 4 gets worse. Open `output/stage.blend` to inspect normalized landmarks and orthographic cameras. The examples contain no image plates. Choose fresh output paths for another run.

## Verify the installation

```bash
python3 -m unittest discover -s tests -v
python3 tests/blender_smoke.py
python3 tests/workflow_blender.py
```

On Windows use `python -X utf8` and set `BLENDER_BIN` if Blender is outside PATH. Set `SKILL_DIR` to the directory containing the skill to test either installed copy. The first suite uses the Python standard library. Mark disposable Blender fixture projects with `.character-test` so the Claude reminder ignores them. The smoke suite exercises Blender, both fixed teaching meshes, cameras, local deviations and geometry. The workflow suite creates isolated synthetic files, simulates review responses only in tests, exercises all applicable HIGH and finishing stages and checks negative cases. Synthetic codes do not represent a human image review. Use `--out NEW_DIRECTORY` to retain the fixture results. The two `v3_*_checks.py` files preserve the prior regression cases specifically for a v3 installation selected through `SKILL_DIR`. The doll and 98-mesh clothing examples exercise the head checks, selected contact locations, rejection after a moved joint and detection of a missing eye. The bilateral test deforms each arm or hand separately. These targeted checks do not certify all tutorial meshes against every drawing.

Check the starting phase separately in fresh conversations. Supply only the stated input and inspect the first modeling action.

| Input and request | Expected behavior |
| --- | --- |
| One picture and a short request for a character | Fit the camera and pose, inventory the design, show contours, measure proportions and check a rough full figure before detail. |
| Front and side views of a human | Check the original jaw, chin and eyes, then show the structural head comparison and likeness before hair. |
| A budgeted HIGH and LOW | Preserve HIGH and plan LOW by part before testing and exporting it. |
| A supplied detailed source for optimization | Inspect and preserve that source. Verify only the requested finishing stages and final delivery. |
| Bare hands and arms | Measure lengths and hand dimensions, verify their rough volumes and inspect each unit. |
| A local revision | Reproduce the discrepancy in matched views and verify the changed part and its contacts. |
| A topology question | Inspect wire flow, poles and loops before judging the cage. |
