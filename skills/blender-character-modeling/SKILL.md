---
name: blender-character-modeling
description: Model detailed, editable characters in Blender from a reference picture, turnaround or video, in the order study, outline, face, hair, body, clothes, accessories. Use when asked to model a character ("dựng nhân vật 3D theo ảnh", "làm model theo turnaround"), to correct or review a character's mesh, anatomy or pose, and for requested high-to-low retopology, UVs, baking and export checks.
---

# Blender character modeling

**Read the picture, sculpt by hand, look, nudge, move on.** Every shape is a short list of numbers read off the picture and typed into a script written for this one character. Build the part, lay the lines of the picture over it, change the numbers where the two part, look at its mesh, start the next part.

- **One or two nudges per part, and one repair of its mesh.** What is still off after that goes on a **leftover list** and waits for the whole figure, where a mistake shows best beside its neighbors. The list has to be empty before you deliver, not before you go on.
- **The eye decides.** The bundled scripts measure, draw over pictures and build quads. Judging a shape and choosing the next number stays with you. When a line misses, change the number you typed. Writing a program that searches for the numbers, or holding the next part back until a score passes, costs hours and ends in the same place.
- **Write code for this character only.** When a bundled function refuses the shape of a part or bends it, build that part from typed numbers with `tube`, `cloth` or `raw`, note the fault and go on. Repair and extend the bundled scripts after the figure is delivered. One run mixed the two: of nine and a half hours, six went into tools and half an hour into the character.
- **The whole figure stands early.** In the run this order comes from, the picture was read after 7 minutes, the bald head stood after 17, the hair after 30 and the whole dressed figure after 47. Folds, colors, the measured comparison and repairs followed. If an hour passes without a whole figure, leave the current part as it is and block out everything that is missing.

## The gates between the steps

Every step of a new character leaves a trace in the study folder or in `items.md`, and the next tool looks for it. A tool that says `Not yet` or `NOT READY` names the missing step and the command for it: do that step, then run the tool again.

| Tool | Opens when |
| --- | --- |
| `shape_kit.Figure`, `overlay.py`, `silhouette_check.py` | Every close-up is opened and listed, the rows are read and the curves of the face are traced, each from the front and from the side. The bold [pictures](references/pictures.md) of step 7 are opened |
| `Figure.save`, for hair and everything after it | The bald head stood beside the bundled human head at five angles, its skull and cheek passed, and `items.md` says what differs and what the user said. The bold pictures of steps 8 to 10 are opened |
| `part_check.py`, which sets every part beside the sheet | Every item names the object that carries it, `outline_check.py` has measured the whole figure in every view and `items.md` says what you changed and what the user said, the leftover list is settled and the colors of the sheet are on the model |
| `deliver.py` | Every item was compared with the sheet on this very build and is the same or stays different for a reason you wrote, no part hangs free, the head is the one that was checked, the mesh passes and the outline fits in every view |

- **Between the gates nothing is scored.** They ask whether a step is done, so a part still takes one or two nudges. The skull and the cheek of the bald head are the exceptions, because the sheet does not show them.
- **Every tool ends with `Next`**: the open step, and the pictures to open again for it. Open them before you type the numbers. Pictures are the first thing a long session loses.
- **Write the report as you go.** After every step add to a report in the user's project what was done, the numbers you read, the files it made and what is still off, with the time from `date`. The user checks a number there before it is built on, and you find your way back after a context summary.
- **The delivered file is the one `deliver.py` wrote.** Hand over that path and quote its `READY` lines.
- `python3 scripts/steps.py study` prints what is done and what comes next. Run it when you resume work and when the user asks how far you are.

## Choose the starting point

- **New character from a turnaround, or from front and side drawings.** Run Phases 1 to 3 with the commands in [Read the picture](references/outline.md) and [Sculpt the parts](references/build-parts.md).
- **New character from one illustration, a photograph or footage.** Match camera and pose first with [Reference fitting](references/reference-fitting.md). Then keep the same order, with every overlay in the source camera.
- **Existing character.** Inspect the actual file and establish its role. For an optimization request, a verified detailed source stands in for Phases 1 to 3. For a review, rank findings. For a local repair, change only the affected region. For UV-only work, preserve geometry and animation.
- **Resume.** Check saved work for this character and continue at the first unfinished requested step. Treat bundled examples and unrelated scene meshes as references. Honor requested stopping points.

Build the detailed character (HIGH) first, also when the request names a triangle budget: record the budget and defer it to Phase 4. Skip Phase 4 unless the user asks for optimization, retopology or a LOW deliverable. If the user explicitly wants direct low-poly modeling without HIGH, study and outline the design, then sculpt to that target.

Match the user's language. Build the actual asset when asked to model.

## Phase 1 — Study the picture

1. **Identify the subject and output.** Distinguish design, style and topology references. Resolve the pose and whether the user needs a still, an editable model or a deformable asset. Identify what must survive, such as a rig, shape keys or painted UVs. Use reversible assumptions for unspecified details and disclose them at delivery.
2. **Protect inputs.** Work in a new file and give every attempt its own name. Preserve source meshes, transforms, materials, UVs and rig. When you or the user can generate pictures, get the [bare figure and the bald head](references/outline.md#two-pictures-worth-asking-for) drawn on the same frame now. They replace the guesses under hair and clothes.
3. **List every picture you were given** in `views.json`, also a concept, a pose or a three-quarter view. Those show the cheek, which no front or side view does. Then **look at every area enlarged 4 to 7 times**, from head to sole, front first, then side, then back, hands and shoes on their own. Open every close-up of the study and write into `items.md` the number printed above it and each item you see: what it is, how it is attached, what lies under it.
4. **Read the numbers.** Hold all views to one center line, top and ground. Then print the picture row by row as text, from which column to which column it is hair, skin or cloth, and read the plain color of every item.

The study is done when `steps.py` shows every close-up listed and the rows read, and nothing you see in the close-ups is missing from the list. Mark each item as observed or inferred.

## Phase 2 — Outline every item

5. **Find the lines of every item.** The study has already drawn them over the picture in every view, the outer contour in red and all inner lines in blue. Go through the list in one order: outer contour, face, hair, body, clothes, accessories. Eyes, irises, lashes, brows, nose, lips and ears come before any lock of hair. Where a line is missing or broken, read its points off the enlarged picture and write them beside the item.
6. **Draw the curves of the face**, the only ones a building function needs before the first part. Compare them with the enlarged picture. For the skull, an ear or a nape that hair covers, take the lines of the bald head you had drawn, or [lay an average drawn head over the sheet](references/proportions.md).

This phase is done when every item on the list has been found in the line pictures or has its points written down, and the curves of the face lie on the face. Show the user the line pictures before you build.

## Phase 3 — Sculpt

Work from the inside out, because hair needs the skull under it and cloth needs the body under it. For every part: type its numbers, build, lay the lines of the picture over it, nudge once or twice, then [read its wireframe](references/tools.md#audit-edge-flow), repair it once, write its object behind the item in `items.md` and go on. Repair a fan that closes on one point or a latitude-longitude sphere at once, because the next parts repeat it. A few skewed quads go on the leftover list.

**Every step has its pictures.** [Pictures for every step](references/pictures.md) names them, the pages beside them say what to look for: [head and face](references/parts/head.md), [eyes, mouth, ears](references/parts/eyes-mouth-ears.md), [hair](references/parts/hair.md), [body](references/parts/body.md), [hands and feet](references/parts/hands-feet.md), [clothes, shoes, accessories](references/parts/clothes.md). Read the page of a part and open its pictures before you type the part. Each page ends with a short list of views to look at before you go on.

7. **Bald head.** Skull, jaw, neck and ears, then eyes, lids, brows, nose and lips. The skull is a [human one](references/proportions.md#head) in a drawn character too, 0.66 to 0.70 of its height wide and 0.86 long. The height the hair adds stays with the hair. How deep the cheek is stands in no front or side view, so [type it by hand](references/build-parts.md#type-the-cheek), starting from the human head. Then set the head [beside the human head](references/build-parts.md#set-it-beside-a-human-head) with `head_check.py`. A face that comes out bigger than the drawing is shrunk by its measured outline. Show the user that picture before any hair.
8. **Hair.** A shell around the skull first, then locks laid on it from root to tip.
9. **Hands, arms, legs.** Hands come from the [parametric body](references/parametric-body.md) or an existing quad hand, scaled to the measured length. Where clothes hide the hips, build the [trunk](references/proportions.md#body) first and run the legs up into it.
10. **Clothes, from the skin outward**, one part per layer, then shoes, trim and accessories.
11. **Whole figure.** As soon as every part stands, [measure its outline](references/build-parts.md#measure-the-whole-figure) with `outline_check.py`: the outline of the sheet in red and yours in blue over every view, and a table of both edges at 90 heights. Show the user that picture, correct the numbers it proves wrong and run it again. Then turn the figure to the four three-quarter sides that the picture leaves out. Add what you see to `Leftovers` in `items.md`, then settle the list in one pass over all parts, the silhouette and the face first, the mesh last.
12. **Colors and folds.** Flat colors from the picture, light that turns with the camera, then folds and shading projected from the reference onto the cloth.
13. **Every part beside the sheet, then the final check of HIGH.** Run `part_check.py` on the colored build. It [sets every area next to the sheet](references/build-parts.md#set-every-part-beside-the-sheet), enlarged: hair from the front and the back, face, hands, back of the coat, skirt, bag, shoes. Open each picture and write item by item what differs. Correct all of it in one build, look again at the pictures that changed, and give what stays a reason. Then run [`deliver.py`](references/tools.md#hand-over-the-model) on that build. It audits the [mesh](references/sculpt-and-deformation.md#close-and-join-a-quad-cage), measures the outline in every view and writes the file to hand over once all of it holds.

HIGH is done when `deliver.py` says `READY` and the user has seen the pictures it lists: the overlays, the wireframe and the turned views. Follow [Sculpt and deformation](references/sculpt-and-deformation.md) for anatomy and loops. Preserve the detailed mesh in a saved file or collection with comparison views.

## Phase 4 — Optimize only when requested

Before a **HIGH → LOW** conversion, identify the actual detailed source for this character by file or collection and check it against the reference or intended pose. If it is missing during a new build, finish Phase 3 first. If the user asked to optimize an existing model and the source is unavailable, request that model. A picture, guide scene or rough blockout alone cannot establish a bake source.

14. **Plan LOW.** Now use [Low-poly optimization](references/low-poly-optimization.md). [The mesh of a game character](references/game-mesh.md) shows where studios put their edges, how they change the count and how many rings each part gets. Map HIGH components to independent LOW parts or texture receivers. Allocate triangles by silhouette, motion, contact and paint needs. Respect the requested budget, UV policy and method limits.
15. **Build topology.** Preserve HIGH. For quad-based work, fit continuous loops to the forms. Never substitute edge collapse for requested retopology. Take the loops of face, hair, hands, feet and clothes from the pictures of step 15. The [illustrated cat example](references/jade-guardian.md) shows face rows, finger webs, pole caps and UV layout. Its counts, pose and texture sizes are example-specific.
16. **Check the editable cage.** Compare wireframes and silhouettes at matched angles, including face and hands. Inspect manifoldness, intersections and per-part counts. Pass the [edge flow audit](references/tools.md#audit-edge-flow). Save the quad master before splitting faces.
17. **Test required deformation.** For a moving character, prototype binding and check blinks, head motion, finger flexion and garment clearance at intermediate and extreme poses. [Joints](references/game-mesh.md#joints) shows the rows that keep a knee, an elbow and a shoulder in form. Fix clipping, volume loss and shading breaks before final UVs.

## Phase 5 — Surface the requested model

Work on the mesh the user asked to receive. If it needs motion and Phase 4 was skipped, test deformation on that mesh before final UVs.

18. **Normals.** Check smoothing and sharp edges. A cel-shaded face and its hair need [calmer ones](references/game-surface.md#normals). For LOW, verify any transferred normals against HIGH.
19. **UVs.** Follow [Surfacing and delivery](references/surfacing-and-delivery.md) for texture sets, texel density, distortion, overlap and mip padding, and the [seam table](references/game-surface.md#where-to-cut) for where to cut each part. Respect existing paint and UV requirements.
20. **Delivery triangles when needed.** Keep the editable master. Apply the requested diagonal convention on the delivery copy and recheck corner UVs and normals.
21. **Texture and shade.** Paint or set up the requested materials. For high-to-low baking, align verified donor and receiver copies, bake against the final split, check for projection misses before padding and inspect color, normals and outlines separately.

## Phase 6 — Verify and deliver

22. **Review the result.** Compare final views with the design, including any corrected regions. Recheck silhouette, details, seams and required poses.
23. **Reopen and export.** Reopen the saved asset and reimport requested exchange files into a clean scene. Compare scale, materials, texture dependencies, rig, morphs, vertex order where required and actual triangle counts per requested LOD.

## Diagnose a revision

When the user supplies a mesh midway through a build, retain three distinct states if available. Compare the last pre-reference version, the supplied mesh and the revision in matched cameras. Record differences in pose or accessories and attribute changes only where the evidence supports them. Flag missing baselines instead of recreating an imagined earlier result.

Reproduce the exact problem pose, crop and lens first. Lock unaffected landmarks. Test the smallest plausible correction on a duplicate or shape key. Compare the original angle, the opposite side, a previously correct view and a withheld view when available. If the fix damages another angle, revisit the underlying volume or pose. Keep an untouched evaluation view when iterating against validation images.

For a static reference, rotations you create reveal inconsistencies but cannot verify hidden geometry. For footage, report the scope of any holdout, its units, sample count and regressions. Distinguish measured 2D agreement from 3D accuracy. Do not claim a 1:1 reconstruction from unobserved surfaces.

## Tools

Resolve paths relative to this skill's directory, and give the commands absolute paths. [cheongsam.py](references/cheongsam/cheongsam.py) is the script of a whole dressed figure, the one in the [pictures](references/pictures.md) of the steps. The [doll](references/doll/) is a bare test figure: take the format of `views.json`, `curves.json` and `items.md` from it, nothing of its look.

- `scripts/study_sheet.py` separates the figures of a sheet, holds the views to one frame, draws the lines of every view and writes the close-ups.
- `scripts/measure_sheet.py` prints positions, edges and colors along rows, columns or slanted lines.
- `scripts/trace_sheet.py` lays the curves you typed over the picture, pulls them onto the drawn lines beside them and shows them enlarged. Use it for the face and for any other curve worth checking before it is built.
- `scripts/proportions.py` lays an average drawn skull and body over the sheet for what hair and clothes hide, and writes the lines as numbers.
- `scripts/shape_kit.py` is the import for a character script: quad heads, locks, tubes, cloth, plates, trim, materials and saving.
- `scripts/head_check.py` sets the bald head beside a human head at five angles and beside every angled picture you were given, and measures the skull and the cheek.
- `scripts/overlay.py` shows the reference, the model and the lines of the picture over the model, plus the model from its turned sides.
- `scripts/outline_check.py` measures the outline of the whole figure in every view, draws it over the sheet and writes both edges at every height as a table.
- `scripts/part_check.py` sets every area of the finished model beside the same area of the sheet, opens a line for each item and names parts that hang free.
- `scripts/deliver.py` checks the finished model against its study and writes the file to hand over.

The [tool guide](references/tools.md) gives commands, input formats and limitations of the others.

- `scripts/blender_review.py` inspects a scene without saving it: edge flow and crossing shells with a pass or a fail, UV overlap, triangle budgets, bake misses, and matched clay or wireframe views.
- `scripts/silhouette_check.py` looks into one view alone, also without a study, and tells a framing error from a shape error.
- `scripts/project_colors.py` projects the colors of the reference views onto the finished model.
- `scripts/parametric_body.py` generates a quad body, or its hands, feet, arms and legs, from measured lengths, with joint centers and an optional rig. It needs a 75 MiB download.
- `scripts/bend_check.py` compares how a detailed and a light mesh hold their shape at bent joints. `scripts/quad_loops.py` builds quad rings, capped orbs and tubes with predictable face counts.
- `scripts/reference_stage.py` builds an editable Blender reference stage from recorded landmarks. `scripts/view_checks.py` reserves frame ranges of footage and scores contour samples.

Use Blender directly or through an available Blender integration. When an integration is unavailable, use a background Blender process if installed. Keep untrusted scene auto-execution off. Render on the CPU, and run one GPU-rendering Blender process at a time. Several at once can hang the driver and freeze the user's desktop.

## Handoff

Deliver the requested files and relevant evidence. For a new character that is the file `deliver.py` wrote, its triangle counts and everything it asks you to tell the user. Include the most revealing before/after angle for a correction. State what was measured, what was inferred, which poses and exports were tested, and which limitations remain. Distinguish a static reconstruction, a model with limited shape keys, and a skinned character with an animation rig.
