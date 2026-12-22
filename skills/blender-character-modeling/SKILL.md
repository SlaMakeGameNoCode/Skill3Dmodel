---
name: blender-character-modeling
description: Build detailed, editable characters in Blender from reference images, turnarounds or video. A new character starts with a study of the picture and an outline of every feature, then is modeled part by part against those outlines. Also use for targeted mesh corrections, anatomy and pose review, requested high-to-low retopology, UVs, baking and export checks.
---

# Blender character modeling

**When the user says “dựng theo ảnh” or “model this character from the image”, start at Phase 1 and build the detailed character (HIGH) through Phase 3.** Work in this order every time: study the picture, outline every item on it, then model one group of parts at a time and match it to its outlines and audit its mesh before starting the next. Skip Phase 4 unless the user requests optimization, retopology or a LOW deliverable. Complete the relevant surface and delivery work for the requested model. Do not ask for a triangle budget just to start.

## Choose the starting point

- **New character from a turnaround, or from front and side drawings.** Run every phase with the commands in [Study and outline a sheet](references/outline.md) and [Build the parts](references/build-parts.md). A command that finds a step incomplete refuses to continue. Settle its complaint in the drawing or in the part, and leave the check as it is.
- **New character from one illustration, a photograph or footage.** Match camera and pose first with [Reference fitting](references/reference-fitting.md). Then keep the order of Phases 1 to 3 by hand: list the items, trace each over the picture, and compare each group in the source camera before the next.
- **Existing character.** Inspect the actual file and establish its role. For an optimization request, a verified detailed source can satisfy Phases 1 to 3. For a review, rank findings. For a local repair, change only the affected region. For UV-only work, preserve geometry and animation.
- **Resume.** Check saved work for this character and continue at the first unfinished requested step. Treat bundled examples and unrelated scene meshes as references. Honor requested stopping points. A continuous run keeps the checks without adding approval pauses.

Record a requested budget or game LOD as a delivery constraint and defer LOW construction until the source is ready. If the user explicitly requests direct low-poly modeling without HIGH, outline the design first, then build to that target without assuming a bake source.

Match the user's language. Build the actual asset when asked to model.

## Phase 1 — Study the picture

1. **Identify the subject and output.** Distinguish design, style and topology references. A video of another character can demonstrate technique without defining the target proportions. Resolve the pose and whether the user needs a still, an editable model or a deformable asset. Identify what must survive, such as a rig, shape keys or painted UVs. Use reversible assumptions for unspecified details and disclose them at delivery.
2. **Protect inputs.** Use a versioned file, new scene or isolated collection. Preserve source meshes, transforms, materials, UVs and rig. Save a baseline for revisions.
3. **Look and measure.** Put every view in one frame, open every close-up from head to sole, and read positions and colors as numbers. List every item, how it is attached and what covers it. This phase is done when the views agree on their shared landmarks, every close-up has been opened and everything seen in them is on the list. Mark what is observed and what is inferred.

## Phase 2 — Outline every item

4. **Draw over the picture in one order: outer contour, face, hair, body, clothes, accessories.** Eyes, irises, lashes, brows, nose, lips and ears are outlined before any lock of hair. Each item gets its own closed or open curve in every view that shows it.
5. **Check the outlines on the original picture.** Compare each one at close range. This phase is done when every item on the list has its outlines, every border between two colors has an owner and the curves lie on the drawn lines. Show the user the outlines over the picture.

## Phase 3 — Model against the outlines

6. **Skull and face.** Build the bald head first. Its breadth, length and crown follow human proportions inside the hair volume, and the drawn profile, jaw, neck, eyes, brows, mouth and ears decide the rest. Show the user the bald head, then the same views with hair.
7. **One group at a time: face, hair, body, clothes, accessories.** For each group lay the outlines over the model in every view, audit the mesh from several angles, and write down what the edge loops follow. Start the next group once both are good. Color comes after shape and mesh. Follow [Sculpt and deformation](references/sculpt-and-deformation.md) for anatomy and loops, and [Parametric body](references/parametric-body.md) for hands, feet, bare limbs or a body under clothing.
8. **Validate HIGH.** Compare the whole outline and every area with each view, then inspect both front three-quarter, rear three-quarter and top views that the picture leaves out. This phase is done when every item is built, every outline is matched, the [edge flow audit](references/tools.md#audit-edge-flow) passes and each remaining difference is named with its reason. Preserve the detailed mesh in a saved file or collection with comparison views.

## Phase 4 — Optimize only when requested

Before a **HIGH → LOW** conversion, identify the actual detailed source for this character by file or collection and check it against the reference or intended pose. If it is missing during a new build, finish Phase 3 first. If the user asked to optimize an existing model and the source is unavailable, request that model. A picture, guide scene or rough blockout alone cannot establish a bake source.

9. **Plan LOW.** Now use [Low-poly optimization](references/low-poly-optimization.md). Map HIGH components to independent LOW parts or texture receivers. Allocate triangles by silhouette, motion, contact and paint needs. Respect the requested budget, UV policy and method limits.
10. **Build topology.** Preserve HIGH. For quad-based work, fit continuous loops to the forms. Never substitute edge collapse for requested retopology. The [illustrated cat example](references/jade-guardian.md) shows face rows, finger webs, pole caps and UV layout. Its counts, pose and texture sizes are example-specific.
11. **Check the editable cage.** Compare wireframes and silhouettes at matched angles, including face and hands. Inspect manifoldness, intersections and per-part counts. Pass the [edge flow audit](references/tools.md#audit-edge-flow). Save the quad master before splitting faces.
12. **Test required deformation.** For a moving character, prototype binding and check blinks, head motion, finger flexion and garment clearance at intermediate and extreme poses. Fix clipping, volume loss and shading breaks before final UVs.

## Phase 5 — Surface the requested model

Work on the mesh the user asked to receive. If it needs motion and Phase 4 was skipped, test deformation on that mesh before final UVs.

13. **Normals.** Check smoothing and sharp edges. For LOW, verify any transferred normals against HIGH.
14. **UVs.** Follow [Surfacing and delivery](references/surfacing-and-delivery.md) for texture sets, seams, texel density, distortion, overlap and mip padding. Respect existing paint and UV requirements.
15. **Delivery triangles when needed.** Keep the editable master. Apply the requested diagonal convention on the delivery copy and recheck corner UVs and normals.
16. **Texture and shade.** Paint or set up the requested materials. For high-to-low baking, align verified donor and receiver copies, bake against the final split, check for projection misses before padding and inspect color, normals and outlines separately.

## Phase 6 — Verify and deliver

17. **Review the result.** Compare final views with the design, including any corrected regions. Recheck silhouette, details, seams and required poses.
18. **Reopen and export.** Reopen the saved asset and reimport requested exchange files into a clean scene. Compare scale, materials, texture dependencies, rig, morphs, vertex order where required and actual triangle counts per requested LOD.

## Diagnose a revision

When the user supplies a mesh midway through a build, retain three distinct states if available. Compare the last pre-reference version, the supplied mesh and the revision in matched cameras. Record differences in pose or accessories and attribute changes only where the evidence supports them. Flag missing baselines instead of recreating an imagined earlier result.

Reproduce the exact problem pose, crop and lens first. Lock unaffected landmarks. Test the smallest plausible correction on a duplicate or shape key. Compare the original angle, the opposite side, a previously correct view and a withheld view when available. If the fix damages another angle, revisit the underlying volume or pose. Keep an untouched evaluation view when iterating against validation images.

For a static reference, rotations you create reveal inconsistencies but cannot verify hidden geometry. For footage, report the scope of any holdout, its units, sample count and regressions. Distinguish measured 2D agreement from 3D accuracy. Do not claim a 1:1 reconstruction from unobserved surfaces.

## Tools

Resolve paths relative to this skill's directory. Four scripts carry Phases 1 to 3 for a sheet with front and side views. The [doll](references/doll/) is a small finished example of their files.

- `scripts/study_sheet.py` separates the figures, holds the views to one scale and center line and writes the close-ups and the outer contours.
- `scripts/measure_sheet.py` prints positions, edges and colors along rows, columns or slanted lines.
- `scripts/trace_sheet.py` pulls rough points onto the drawn lines and refuses a drawing with missing or loose outlines.
- `scripts/build_parts.py` builds quad parts from the outlines group by group, overlays each on every view, audits its mesh and stops at the first fault.

The [tool guide](references/tools.md) gives commands, input formats and limitations of the others.

- `scripts/project_colors.py` bakes the colors of the reference views onto the finished model. `scripts/bend_check.py` compares how a detailed and a light mesh hold their shape at bent joints.
- `scripts/reference_stage.py` builds an editable Blender reference stage from manually recorded landmarks, with optional packed image empties and orthographic cameras.
- `scripts/silhouette_check.py` compares one side of the model with a reference image in its own pixels. It tells a framing error from a shape error and lists where the outlines differ.
- `scripts/view_checks.py` reserves contiguous frame ranges and scores matched contour samples or per-frame mean absolute errors with point weighting.
- `scripts/quad_loops.py` builds reusable quad rings, capped orbs and tubes with predictable face counts.
- `scripts/parametric_body.py` generates a quad body, or its hands, feet, arms and legs, from measured lengths, with joint centers and an optional rig. It needs a 75 MiB download. [Parametric body](references/parametric-body.md) has the commands.
- `scripts/blender_review.py` inspects a scene without saving it, tests UV overlap, and optionally renders matched clay views. Use `--edge-flow` with `--wire` to judge a cage, `--target-tris` for per-mesh counts and topology checks, `--soundness` for crossing or inverted shells, or `--bake-mask` with a UV domain to locate projection misses.

Use Blender directly or through an available Blender integration. When an integration is unavailable, use a background Blender process if installed. Keep untrusted scene auto-execution off. Start unusually heavy work with a small preview and use CPU rendering if the graphics driver is unreliable. Run one GPU-rendering Blender process at a time. Several at once can hang the driver and freeze the user's desktop.

## Handoff

Deliver the requested files and relevant evidence. Include the most revealing before/after angle for a correction. Give the triangle count of the cage, of the model with its modifiers on and of the heaviest parts. State what was measured, what was inferred, which poses and exports were tested, and which limitations remain. Distinguish a static reconstruction, a model with limited shape keys, and a skinned character with an animation rig.
