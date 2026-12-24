# Blender Character Modeling

A Claude Code and Codex skill for building, optimizing and revising editable 3D characters in Blender. It covers single-image blockouts, turnaround matching, turntable analysis, sculpting, quad retopology, UV repair, high-to-low baking, stylized shading and deformation checks.

A new character is read before it is modeled. The skill studies the picture, lays the lines of every feature over it, then sculpts one part at a time by hand: read the numbers off the picture, type them, look, nudge once or twice, repair the mesh once, move on. The whole figure stands early and is corrected as a whole.

The workflow separates camera and pose errors from anatomy, hair volume, clothing thickness and shading. It records which features are visible, which come from a reference mesh and which require a design decision. A single image leaves hidden surfaces uncertain.

[Read the skill](skills/blender-character-modeling/SKILL.md) · [Use the Blender and Python tools](skills/blender-character-modeling/references/tools.md)

## Start from an image

Attach the design and ask in your own words.

```text
$blender-character-modeling Dựng nhân vật theo ảnh này.
```

The order is always the same. Study the picture, outline the outer contour, face, hair, body, clothes and accessories, then model the groups in that order into a detailed, editable model (HIGH). The skill then finishes the requested surfaces and verifies the saved asset. This request needs no triangle target.

For a full HIGH → LOW build, the order is **1. Study → 2. Outline → 3. Detailed model → 4. Optimization → 5. Surfacing → 6. Delivery**. Phase 4 applies when the request includes an optimized mesh. A supplied detailed model can satisfy Phases 1 to 3 once inspected. Reference images, example meshes and the numbers in this README never select Phase 4 by themselves.

## From a turnaround to a model

![Sheet, outlines, skull and face mesh, model, and outlines over the model](skills/blender-character-modeling/references/cheongsam-steps.jpg)

| Step | What happens |
| --- | --- |
| Study | Every area enlarged, a list of all items, the picture read row by row as numbers, all views on one frame |
| Outline | The lines of every item, found by the study and laid over the original picture: outer contour, face, hair, body, clothes, accessories. Only the curves of the face are drawn by hand |
| Sculpt | Bald head, hair, limbs, clothes from the skin outward, accessories. Each part is typed as a few sections, laid under the lines of the picture, nudged once or twice and repaired once |
| Whole figure | Outline of sheet and model over each other in every view, as a picture and as numbers, then four sides the picture leaves out. Everything left over from the parts is settled in one pass |
| Finish | Colors, projected folds, every part enlarged beside the sheet, one measured comparison and a last mesh audit |

[Read the picture](skills/blender-character-modeling/references/outline.md) and [Sculpt the parts](skills/blender-character-modeling/references/build-parts.md) explain the work, with pictures of the same character at every step. Column 3 is the bald head as its script builds it, columns 4 and 5 show the finished model with closures, folds and painted colors.

![Dressed character from the front, the front left and the back, built by one script](skills/blender-character-modeling/references/cheongsam.jpg)

[cheongsam.py](skills/blender-character-modeling/references/cheongsam/cheongsam.py) builds this character with the same functions: 98 meshes, all quads, in about ten seconds. It holds the numbers read off the sheet and stops at the whole figure, before closures, folds and painted colors. The [doll](skills/blender-character-modeling/references/doll/) beside it is a bare test figure, kept for the format of its files.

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

A written order alone did not hold: twice an agent read the steps, skipped the study and typed a figure from memory. The tools now look for the result of each step before they run. A later agent ran every tool and still slipped through: it cut the printed numbers out of 25 pictures with one script, opened no wireframe, called a stained coat "same" and kept 51 differences, many of them only because they were "simplified". So the results have to be real as well.

- **Codes in the pictures.** Every picture a step asks for hides five characters, at another place each time. An agent that did not look has nothing to write.
- **Pink frames.** The tool compares sheet and model itself and frames every place where color or outline differ. The agent has to say what it sees there. In that earlier model it finds 37 such places.
- **Reasons that count.** A difference stays only after a correction, when two views of the sheet contradict each other, or when you said so. "Simplified" is refused.
- **No quiet end.** In Claude Code a check runs when the agent ends its turn. It sends the agent back to the open step, and if it stops all the same, the check tells you which step is open. It belongs to the skill, changes no settings and is gone with the session. In Codex you switch the same check on [once by hand](skills/blender-character-modeling/references/tools.md#when-a-turn-ends).
- **You see what is left.** `deliver.py` writes `handover.md` and `differences.png`: the places that still differ, sheet and model side by side, and what was left out. `progress.md` lists every run with its time.

What no tool can check is whether an answer is true. A faint stain is below what can be measured, and an agent with full rights on a machine could forge files. Look at `differences.png` and turn the model once yourself.

What is asked for, step by step:

- **Before the first part.** `Figure`, `overlay.py` and `silhouette_check.py` open once every picture is listed with the code hidden in it, the rows are read and the curves of the face are traced, from the front and from the side. The pictures of how a head is done are opened too, and those of hair, body and clothes before the hair.
- **Before the hair.** `Figure.save` holds back everything beyond the face until `head_check.py` has set the bald head beside a human head at 0, 20, 40, 60 and 90 degrees, the skull and the cheek pass their measurements and the differences are written down. No front or side view shows either. The cheek is typed by hand from the human one and shrunk to the drawn outline, and `proportions.py` lays an average drawn skull, ear and nape inside the hair of the sheet.
- **The whole figure.** Before the parts are compared, `outline_check.py` lays the outline of the sheet in red and that of the model in blue over every view and writes both edges at 90 heights as a table. The agent says for every view what it changed, and what you said to the picture. In one run it had typed a skull by eye and set two views on the wrong axis, and only the user noticed.
- **Part by part.** `part_check.py` photographs the finished, colored model in the frame of every close-up and sets it beside the sheet: hair from the front and the back, hands, the back of a coat, skirt, bag, shoes. The agent writes for every item, every pink frame and the wireframe of every area what it sees, then corrects it or says why it stays.
- **Under the lines.** The outline of the whole figure waits until every part named in the list was laid under the picture by `overlay.py`, in a run whose pictures were opened.
- **Before the handover.** `deliver.py` writes the final file once those lines are settled for this very build, every listed item has its object, no part hangs free, the mesh passes, the outline fits in every view and the sheet's colors are on the model. A difference that stays is handed over with its reason.
- **After the handover.** `steps.py` goes on with steps 14 to 23 in `finish.md`: optimization, surfacing, review and reopening the file. A line is closed by the files it left, or by `not asked` and what you did ask for. An existing model gets the same list with `steps.py <project folder> --finish`.
- **Every picture counts.** The study asks for the concept and any three-quarter view as well, and stops at a drawing on the sheet that nobody entered. The outline of the head is laid over each of them.
- **At any time.** Every tool ends with the next open step and the pictures to open again. `python3 skills/blender-character-modeling/scripts/steps.py <study folder>` prints which steps are done. Run it yourself to see how far an agent is, or whether the file you received is the one that passed.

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
Nặn từng món, chỉnh tay một hai lượt rồi sang món sau, ra cả người sớm.
Chỗ chưa khớp thì ghi lại, dồn sửa một lượt ở cuối.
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
```

On Windows write `python` for `python3`, and set `BLENDER_BIN` when `blender` is not on the path. The first command uses the Python standard library. The second runs background Blender sessions with temporary fixtures. It checks packed image guides, UV islands and overlaps, projection masks, quad caps and Fixed diagonals, edge flow, outline comparison, evaluated triangle budgets, animated modifiers, matching camera framing, nonempty clay and wireframe renders, the parametric body on a small synthetic model and source preservation. It also studies, traces and builds the doll with its script, lays the lines over the model, and compares it with the sheet. It tries to build before the steps are done and to hand over an unpainted doll, one with a missing part and one whose button floats off the dress, and expects a refusal each time. The dressed character is built and audited too. Set `GNM_BODY_WEIGHTS` to a downloaded `gnm_body.npz` to compare the body with values recorded from Google's own code. It was tested with Blender 5.3.0. Set `BLENDER_BIN` to a different executable or wrapper path and `SKILL_DIR` to an installed skill directory to exercise that copy. The tests require no production assets.

Check the starting phase separately in fresh conversations. Supply only the stated input and inspect the first modeling action.

| Input and request | Expected behavior |
| --- | --- |
| One image and `$blender-character-modeling Dựng theo ảnh này.` | Study the image, fit camera and pose, list every item and find its lines, then sculpt part by part under them. Finish the detailed asset without creating a LOW copy. |
| A front and side turnaround and the same request | Study the sheet and show the lines of contour, face, hair, body, clothes and accessories before any mesh exists. Show the bald head beside a human head before the hair, and the whole figure before fine corrections. |
| The same turnaround and one short sentence, given to a fast model | Open every close-up, fill `items.md`, read the rows and trace the face before the first build. Set every part beside the sheet and write what differs before handing over the file written by `deliver.py`. |
| One image and a request for both HIGH and a 5,500-triangle LOW | Record the target. Build, save and check HIGH before allocating triangles to parts. |
| An existing detailed model and a request to optimize it | Inspect the actual source and protect it. Plan LOW against that mesh. |
| A turnaround of a character with bare arms and hands | Measure joint lengths, generate the body at those lengths, then model the head, hair and costume on their own. |
| A finished model and its turnaround | Compare the outline on every side, correct a framing shift before any geometry and list the remaining mismatches. |
| A cage that is all quads and a question about its topology | Render the wireframe and report quad shape, poles and loops. The quad count alone is not an answer. |
