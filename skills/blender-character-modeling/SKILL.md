---
name: blender-character-modeling
description: Model detailed, editable characters in Blender from a reference picture, turnaround or video, in the order study, outline, face, hair, body, clothes, accessories. Use when asked to model a character ("dựng nhân vật 3D theo ảnh", "làm model theo turnaround"), to correct or review a character's mesh, anatomy or pose, and for requested high-to-low retopology, UVs, baking and export checks.
hooks:
  Stop:
    - hooks:
        - type: command
          command: 'f="${CLAUDE_PLUGIN_ROOT}/scripts/stop_check.py"; [ -f "$f" ] || exit 0; for p in python3 python py; do "$p" -c "" >/dev/null 2>&1 && exec "$p" "$f"; done; exit 0'
          timeout: 60
---

# Blender character modeling

**Read the picture, sculpt by hand, look, nudge, move on.** Every shape is a short list of numbers read off the picture and typed into a script written for this one character.

## Work one step at a time

This file is a map, not something to work from by memory. For a new character repeat this loop until it says that every step is closed:

1. **Ask which step is open:** `python "$SKILL/scripts/steps.py" study` (`python3` on Linux and macOS). Every bundled tool ends with the same `Next` line. Before a study exists, the open step is step 1.
2. **Open what that step names:** its row below, the page in it and the pictures. Read them now, also when you read them earlier.
3. **Do that one step** and leave its trace, the last column of the table.
4. **Ask again.** A step is closed when its trace is there, not when you remember doing it.

**Look at every picture whole.** The tools hide a code of five characters in each picture they make, at another place every time, and ask for it in `items.md`. The code is no aim of its own. It shows that somebody looked, so read the picture for the figure and pick the code up on the way. Open the pictures one by one: codes cut out of many at once skip the step, and a contact sheet shrinks every picture below what you have to see in it.

In Claude Code a check runs whenever you end a turn. While a step is open it sends you back to it once, and if you stop all the same it tells the user which step is open.

A step gets lost in one of these ways:

- **A tool says `Not yet` or `NOT READY`.** Do the step it names, then run it again. Do not go around it: no guessed codes, no hand-written lines in `steps.jsonl` or `study.json`, no `--finished` on your own build, no saving past `Figure.save` or `deliver.py`.
- **A command does not start.** That is a fault of the setup, not a reason to drop the step. Use the full path of Blender and the name Python has here, see [Run the tools](references/tools.md#run-the-tools). If a tool itself is broken, tell the user which step stays unchecked.
- **The user is in a hurry or the part looks simple.** Take one nudge in place of two and fewer details per part. Only the user drops a step or an item. Write their words behind it, `-> left out: user: ` or `-> not asked: `, and repeat it in the handoff. "Simpler", "minor" or "good enough" is refused as a reason, because it says how you felt about the work and nothing about the sheet.
- **The session was summarized or resumed.** Read this file again and run `steps.py` before you touch the model.
- **Another agent does part of the work.** Give it the path of this file, the study folder and the number of its step, and have it read the step here instead of your retelling. Run `steps.py` yourself when it returns.

Where a step says **show the user**, send the picture and keep building. Write what they said, or `shown, no answer yet`, and ask once more at the handoff.

## Choose the starting point

| You have | Start |
| --- | --- |
| A turnaround, or front and side drawings | Step 1, with the commands in [Read the picture](references/outline.md) and [Sculpt the parts](references/build-parts.md) |
| One illustration, a photograph or footage | [Reference fitting](references/reference-fitting.md) for camera and pose, then step 1 with every overlay in the source camera |
| A finished detailed model to optimize, unwrap, texture or export | Inspect the file, confirm it is the source, then the first requested step from 14 on. `steps.py PROJECT --finish` keeps the list of steps 14 to 23 without a study |
| A model to review or repair | [Diagnose a revision](#diagnose-a-revision). Rank findings for a review. Change only the affected region for a repair |
| Unfinished work | `steps.py` on its study, then the open step. Honor the stopping point the user asked for |

Build the detailed character (HIGH) first, also when the request names a triangle budget: record the budget for step 14. If the user explicitly wants direct low-poly modeling without HIGH, study and outline the design, then sculpt to that target. Bundled examples and unrelated scene meshes are references, never the character. Match the user's language. Build the actual asset when asked to model.

## Phases 1 to 3, steps 1 to 13: the detailed model

| Step | Do | Its trace |
| --- | --- | --- |
| **Phase 1, study** | | |
| 1 Subject | Tell design, style and topology references apart. Settle pose, output (still, editable, deformable) and what must survive, such as a rig or painted UVs | `Task` in `items.md`: the request in the user's own words, what you hand over, what must survive |
| 2 Inputs | Work in a new file, name every attempt anew. Where pictures can be generated, get the [bare figure and the bald head](references/outline.md#two-pictures-worth-asking-for) drawn now | The new files |
| 3 List | Enter every picture you were given in `views.json`, run `study_sheet.py`, open every close-up and [list each item](references/outline.md#look-and-list): what it is, how it is attached, what lies under it, observed or inferred | `items.md`: the code in each picture and its items |
| 4 Rows | [Read the picture row by row](references/outline.md#read-the-rows-as-text) with `measure_sheet.py`, front and side, and the plain color of every item | Rows over 80% of the height |
| **Phase 2, outline** | | |
| 5 Lines | [Find every item](references/outline.md#find-the-lines-of-every-item) in the line pictures: outer contour, face, hair, body, clothes, accessories. Type the points of a missing line beside its item. **Show the user** | Each `outline-` picture in `items.md`: every item found or its points written |
| 6 Face curves | [Draw the curves of the face](references/outline.md#draw-the-curves-of-the-face) with `trace_sheet.py`. Take what hair covers from the bald head or from [average proportions](references/proportions.md) | Curves traced in front and side, the codes of those pictures under `Runs` |
| **Phase 3, sculpt**, from the inside out | | |
| 7 Bald head | Open the step's pictures. Build skull, jaw, neck, ears, then eyes, lids, brows, nose, lips. [Type the cheek](references/build-parts.md#type-the-cheek), then [set the head beside a human one](references/build-parts.md#set-it-beside-a-human-head) with `head_check.py`. **Show the user** before any hair | `Bald head` in `items.md` answered, or `- none: ` and why for a character without a human face |
| 8 Hair | A shell round the skull, then locks from root to tip | Objects behind the items, an `overlay.py` run that holds them, its codes under `Runs` |
| 9 Body | Hands from the [parametric body](references/parametric-body.md) or an existing quad hand, arms, legs. The [trunk](references/proportions.md#body) first where clothes hide the hips | The same |
| 10 Clothes | From the skin outward, one part per layer, then shoes, trim, accessories | The same |
| 11 Whole figure | [Measure its outline](references/build-parts.md#measure-the-whole-figure) with `outline_check.py`, **show the user**, correct what it proves wrong, measure again. Look at the four turned sides. Settle the leftovers in one pass: silhouette, face, gaps, mesh | `Outline` answered for every view, each leftover ended with `-> what you did` |
| 12 Colors | Flat colors from the rows, then [folds and shading](references/build-parts.md#colors-and-folds) projected with `project_colors.py` | A material that carries the picture |
| 13 Compare | [Every part beside the sheet](references/build-parts.md#set-every-part-beside-the-sheet) with `part_check.py`: say what every pink frame shows, what differs in every item and what the wireframe does, correct all of it in one build, look again. A difference stays only [with a reason that counts](references/build-parts.md#what-may-stay). Then [`deliver.py`](references/tools.md#hand-over-the-model) on that build | `READY`, `handover.md` and the file it wrote |

**For every part of steps 7 to 10** read its page before you type a number: [head and face](references/parts/head.md), [eyes, mouth, ears](references/parts/eyes-mouth-ears.md), [hair](references/parts/hair.md), [body](references/parts/body.md), [hands and feet](references/parts/hands-feet.md), [clothes, shoes, accessories](references/parts/clothes.md). [Pictures for every step](references/pictures.md) names the pictures. Then:

1. Type its numbers and build.
2. Lay the lines of the picture over it with `overlay.py` and open the pictures, the turned ones too. Change the number where the two part, once or twice. The codes are asked for once, of the last run that holds every part.
3. [Read its wireframe](references/tools.md#audit-edge-flow) and repair it once. A fan that closes on one point or a latitude-longitude sphere is repaired at once, because the next parts repeat it.
4. Write its objects behind the item in `items.md`, and what is still off under `Leftovers`. Start the next part.

Small parts can share one round. How to spend the time:

- **The whole figure stands early.** In the run this order comes from, the head stood after 17 minutes and the dressed figure after 47. If an hour passes without a whole figure, leave the part as it is and block out what is missing.
- **The eye decides.** The tools measure and show. Do not write a program that searches for the numbers, and do not hold the next part back until a score passes.
- **Write code for this character only.** When a bundled function refuses a shape, build it with `tube`, `cloth` or `raw`, note the fault and go on. Repair the tools after the figure is delivered.
- **The record writes itself.** Every tool enters its run in `progress.md` beside `items.md`, with the time. Write no report of your own during the work.

HIGH is done when `deliver.py` says `READY`, the user has seen the pictures it lists, and the file it wrote is kept. Its `handover.md` names what still differs, with the sheet and the model side by side in `differences.png`. Follow [Sculpt and deformation](references/sculpt-and-deformation.md) for anatomy and loops.

## Phases 4 to 6, steps 14 to 23: optimize, surface, deliver

After `READY`, and for an existing model with `--finish`, `steps.py` writes `finish.md` with one line per step. End each with `-> ` and the files it left. Steps 14 to 21 run only when asked for, and otherwise end with `-> not asked: ` and what the user did ask for. Steps 22 and 23 always run.

| Step | Do | Its trace |
| --- | --- | --- |
| **Phase 4, optimize**, on request | Confirm the detailed source by file or collection. A picture, a guide scene or a rough blockout is no bake source. If it is missing, finish step 13 or ask for the model | |
| 14 Plan LOW | [Low-poly optimization](references/low-poly-optimization.md): map HIGH parts to LOW parts, share out the triangles by silhouette, motion, contact and paint. [Mesh of a game character](references/game-mesh.md) shows where edges go | The budget table |
| 15 Topology | Preserve HIGH. Fit continuous quad loops. Never substitute edge collapse for requested retopology. The [cat](references/jade-guardian.md) is an example, not a target | The quad master |
| 16 Cage | Wireframe and silhouette beside HIGH at matched angles, face and hands too. Pass the [edge flow audit](references/tools.md#audit-edge-flow) before faces are split | The audit and its pictures |
| 17 Deformation | For a moving character bind a prototype and bend it: blinks, head, fingers, clothes, at middle and extreme poses. [Joints](references/game-mesh.md#joints) shows the rows. If step 14 was not asked for, test the mesh you deliver | Pictures of the poses |
| **Phase 5, surface**, on the mesh the user receives | | |
| 18 Normals | Smoothing and sharp edges, [calmer ones](references/game-surface.md#normals) for a cel-shaded face and hair. Check transferred normals against HIGH | A shaded view |
| 19 UVs | [Surfacing and delivery](references/surfacing-and-delivery.md) for density, distortion, overlap and padding, the [seam table](references/game-surface.md#where-to-cut) for the cuts. Respect existing paint | The layout and the overlap report |
| 20 Triangles | Split a delivery copy with the requested diagonals and keep the quad master. Recheck corner UVs and normals | The delivery copy |
| 21 Texture | Paint or set up the materials. Bake against the final split, look for misses before padding, inspect color, normals and outlines apart | The maps |
| **Phase 6, deliver**, always | | |
| 22 Review | Final views beside the design: silhouette, details, seams, poses, corrected regions | The pictures. For a still HIGH those of `deliver.py` do |
| 23 Reopen | Open the saved file again and import every export into a clean scene. Compare scale, materials, textures, rig, morphs and triangle counts | The report of the reopened file. For a .blend alone the `reopened.json` of `deliver.py` does |

## Diagnose a revision

When the user supplies a mesh midway through a build, retain three distinct states if available. Compare the last pre-reference version, the supplied mesh and the revision in matched cameras. Record differences in pose or accessories and attribute changes only where the evidence supports them. Flag missing baselines instead of recreating an imagined earlier result.

Reproduce the exact problem pose, crop and lens first. Lock unaffected landmarks. Test the smallest plausible correction on a duplicate or shape key. Compare the original angle, the opposite side, a previously correct view and a withheld view when available. If the fix damages another angle, revisit the underlying volume or pose. Keep an untouched evaluation view when iterating against validation images.

For a static reference, rotations you create reveal inconsistencies but cannot verify hidden geometry. For footage, report the scope of any holdout, its units, sample count and regressions. Distinguish measured 2D agreement from 3D accuracy. Do not claim a 1:1 reconstruction from unobserved surfaces.

## Tools and handoff

The [tool guide](references/tools.md) lists every script with its command, inputs and limits. Give the commands absolute paths. Take the format of `views.json`, `curves.json` and `items.md` from the [doll](references/doll/), nothing of its look. [cheongsam.py](references/cheongsam/cheongsam.py) is the script of a whole dressed figure.

Use Blender directly, through an available integration, or as a background process. Keep untrusted scene auto-execution off. Render on the CPU, and run one GPU-rendering Blender process at a time: several can hang the driver and freeze the user's desktop.

Before you write the handoff run `steps.py` once more. Deliver the requested files. For a new character that is the file `deliver.py` wrote: give its path, show `differences.png`, name `handover.md` and repeat what it lists, in the user's language. Include the most revealing before/after angle for a correction. Name every step that was left out or not asked for, what was measured, what was inferred, which poses and exports were tested, and which limits remain. Distinguish a static reconstruction, a model with limited shape keys, and a skinned character with an animation rig.
