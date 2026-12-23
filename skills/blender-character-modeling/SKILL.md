---
name: blender-character-modeling
description: Model detailed, editable characters in Blender from a reference picture, turnaround or video, in the order study, outline, face, hair, body, clothes, accessories. Use when asked to model a character ("dựng nhân vật 3D theo ảnh", "làm model theo turnaround"), to correct or review a character's mesh, anatomy or pose, and for requested high-to-low retopology, UVs, baking and export checks.
---

# Blender character modeling

**Read the picture, sculpt by hand, look, nudge, move on.** Every shape is a short list of numbers read off the picture and typed into a script written for this one character. Build the part, lay the lines of the picture over it, change the numbers where the two part, look at its mesh, start the next part.

- **One or two nudges per part, and one repair of its mesh.** What is still off after that goes on a **leftover list** and waits for the whole figure, where a mistake shows best beside its neighbors. The list has to be empty before you deliver, not before you go on.
- **The eye decides.** The bundled scripts measure, draw over pictures and build quads. Judging a shape and choosing the next number stays with you. When a line misses, change the number you typed. Writing a program that searches for the numbers, or holding the next part back until a score passes, costs hours and ends in the same place.
- **Write code for this character only.** When a bundled function refuses a part or bends it out of shape, build that part from typed numbers with `tube`, `cloth` or `raw`, note the fault and go on. Repair and extend the bundled scripts after the figure is delivered. One run mixed the two: of nine and a half hours, six went into tools and half an hour into the character.
- **The whole figure stands early.** In the run this order comes from, the picture was read after 7 minutes, the bald head stood after 17, the hair after 30 and the whole dressed figure after 47. Folds, colors, the measured comparison and repairs followed. If an hour passes without a whole figure, leave the current part as it is and block out everything that is missing.

## Choose the starting point

- **New character from a turnaround, or from front and side drawings.** Run Phases 1 to 3 with the commands in [Read the picture](references/outline.md) and [Sculpt the parts](references/build-parts.md).
- **New character from one illustration, a photograph or footage.** Match camera and pose first with [Reference fitting](references/reference-fitting.md). Then keep the same order, with every overlay in the source camera.
- **Existing character.** Inspect the actual file and establish its role. For an optimization request, a verified detailed source stands in for Phases 1 to 3. For a review, rank findings. For a local repair, change only the affected region. For UV-only work, preserve geometry and animation.
- **Resume.** Check saved work for this character and continue at the first unfinished requested step. Treat bundled examples and unrelated scene meshes as references. Honor requested stopping points.

Build the detailed character (HIGH) first, also when the request names a triangle budget: record the budget and defer it to Phase 4. Skip Phase 4 unless the user asks for optimization, retopology or a LOW deliverable. If the user explicitly wants direct low-poly modeling without HIGH, study and outline the design, then sculpt to that target.

Match the user's language. Build the actual asset when asked to model.

## Phase 1 — Study the picture

1. **Identify the subject and output.** Distinguish design, style and topology references. Resolve the pose and whether the user needs a still, an editable model or a deformable asset. Identify what must survive, such as a rig, shape keys or painted UVs. Use reversible assumptions for unspecified details and disclose them at delivery.
2. **Protect inputs.** Work in a new file and give every attempt its own name. Preserve source meshes, transforms, materials, UVs and rig.
3. **Look at every area enlarged 4 to 7 times**, from head to sole, front first, then side, then back, hands and shoes on their own. Write the list of items: what it is, how it is attached, what lies under it.
4. **Read the numbers.** Hold all views to one center line, top and ground. Then print the picture row by row as text, from which column to which column it is hair, skin or cloth, and read the plain color of every item.

The study is done when the views agree on their shared landmarks, every close-up has been opened and everything seen in them is on the list, marked as observed or inferred.

## Phase 2 — Outline every item

5. **Find the lines of every item.** The study has already drawn them over the picture in every view, the outer contour in red and all inner lines in blue. Go through the list in one order: outer contour, face, hair, body, clothes, accessories. Eyes, irises, lashes, brows, nose, lips and ears come before any lock of hair. Where a line is missing or broken, read its points off the enlarged picture and write them beside the item.
6. **Draw the curves of the face**, the only ones a building function needs before the first part. Compare them with the enlarged picture.

This phase is done when every item on the list has been found in the line pictures or has its points written down, and the curves of the face lie on the face. Show the user the line pictures before you build.

## Phase 3 — Sculpt

Work from the inside out, because hair needs the skull under it and cloth needs the body under it. For every part: type its numbers, build, lay the lines of the picture over it, nudge once or twice, then [read its wireframe](references/tools.md#audit-edge-flow), repair it once and go on. Repair a fan that closes on one point or a latitude-longitude sphere at once, because the next parts repeat it. A few skewed quads go on the leftover list.

7. **Bald head.** Skull, jaw, neck and ears, then eyes, lids, brows, nose and lips. The skull follows human proportions, about 0.66 of its height wide and 0.86 long, and sits inside the hair with an even gap. Show the user the bald head from the front, side and three-quarter.
8. **Hair.** A shell around the skull first, then locks laid on it from root to tip.
9. **Hands, arms, legs.** Hands come from the [parametric body](references/parametric-body.md) or an existing quad hand, scaled to the measured length.
10. **Clothes, from the skin outward**, one part per layer, then shoes, trim and accessories.
11. **Whole figure.** Set it beside the reference in every view and turn it to the four three-quarter sides that the picture leaves out. Show the user. Add what you see to the leftover list, then settle the list in one pass over all parts, the silhouette and the face first, the mesh last.
12. **Colors and folds.** Flat colors from the picture, light that turns with the camera, then folds and shading projected from the reference onto the cloth.
13. **Final check of HIGH.** Audit the edge flow of the whole figure on the saved file and repair it until it [passes](references/sculpt-and-deformation.md#close-and-join-a-quad-cage). Measure the [outline](references/tools.md#compare-the-outline-with-a-reference-view) once in every view, correct what stands out, and name the differences that remain with their reasons.

HIGH is done when every item on the list is built, the leftover list is empty, the audit passes on the saved file, and the user has seen the overlay, the wireframe and the turned views. Follow [Sculpt and deformation](references/sculpt-and-deformation.md) for anatomy and loops. Preserve the detailed mesh in a saved file or collection with comparison views.

## Phase 4 — Optimize only when requested

Before a **HIGH → LOW** conversion, identify the actual detailed source for this character by file or collection and check it against the reference or intended pose. If it is missing during a new build, finish Phase 3 first. If the user asked to optimize an existing model and the source is unavailable, request that model. A picture, guide scene or rough blockout alone cannot establish a bake source.

14. **Plan LOW.** Now use [Low-poly optimization](references/low-poly-optimization.md). Map HIGH components to independent LOW parts or texture receivers. Allocate triangles by silhouette, motion, contact and paint needs. Respect the requested budget, UV policy and method limits.
15. **Build topology.** Preserve HIGH. For quad-based work, fit continuous loops to the forms. Never substitute edge collapse for requested retopology. The [illustrated cat example](references/jade-guardian.md) shows face rows, finger webs, pole caps and UV layout. Its counts, pose and texture sizes are example-specific.
16. **Check the editable cage.** Compare wireframes and silhouettes at matched angles, including face and hands. Inspect manifoldness, intersections and per-part counts. Pass the [edge flow audit](references/tools.md#audit-edge-flow). Save the quad master before splitting faces.
17. **Test required deformation.** For a moving character, prototype binding and check blinks, head motion, finger flexion and garment clearance at intermediate and extreme poses. Fix clipping, volume loss and shading breaks before final UVs.

## Phase 5 — Surface the requested model

Work on the mesh the user asked to receive. If it needs motion and Phase 4 was skipped, test deformation on that mesh before final UVs.

18. **Normals.** Check smoothing and sharp edges. For LOW, verify any transferred normals against HIGH.
19. **UVs.** Follow [Surfacing and delivery](references/surfacing-and-delivery.md) for texture sets, seams, texel density, distortion, overlap and mip padding. Respect existing paint and UV requirements.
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

Resolve paths relative to this skill's directory. The [doll](references/doll/) is a small finished example of Phases 1 to 3: a sheet, its curves and the script that builds it. [cheongsam.py](references/cheongsam/cheongsam.py) is the script of a whole dressed figure.

- `scripts/study_sheet.py` separates the figures of a sheet, holds the views to one frame, draws the lines of every view and writes the close-ups.
- `scripts/measure_sheet.py` prints positions, edges and colors along rows, columns or slanted lines.
- `scripts/trace_sheet.py` lays the curves you typed over the picture, pulls them onto the drawn lines beside them and shows them enlarged. Use it for the face and for any other curve worth checking before it is built.
- `scripts/shape_kit.py` is the import for a character script: quad heads, locks, tubes, cloth, plates, trim, materials and saving.
- `scripts/overlay.py` shows the reference, the model and the lines of the picture over the model, plus the model from its turned sides.

The [tool guide](references/tools.md) gives commands, input formats and limitations of the others.

- `scripts/blender_review.py` inspects a scene without saving it: edge flow, crossing shells, UV overlap, triangle budgets, bake misses, and matched clay or wireframe views.
- `scripts/silhouette_check.py` compares one side of the model with a reference image in its own pixels and tells a framing error from a shape error.
- `scripts/project_colors.py` projects the colors of the reference views onto the finished model.
- `scripts/parametric_body.py` generates a quad body, or its hands, feet, arms and legs, from measured lengths, with joint centers and an optional rig. It needs a 75 MiB download.
- `scripts/bend_check.py` compares how a detailed and a light mesh hold their shape at bent joints. `scripts/quad_loops.py` builds quad rings, capped orbs and tubes with predictable face counts.
- `scripts/reference_stage.py` builds an editable Blender reference stage from recorded landmarks. `scripts/view_checks.py` reserves frame ranges of footage and scores contour samples.

Use Blender directly or through an available Blender integration. When an integration is unavailable, use a background Blender process if installed. Keep untrusted scene auto-execution off. Render on the CPU, and run one GPU-rendering Blender process at a time. Several at once can hang the driver and freeze the user's desktop.

## Handoff

Deliver the requested files and relevant evidence. Include the most revealing before/after angle for a correction. Give the triangle count of the cage, of the model with its modifiers on and of the heaviest parts. State what was measured, what was inferred, which poses and exports were tested, and which limitations remain. Distinguish a static reconstruction, a model with limited shape keys, and a skinned character with an animation rig.
