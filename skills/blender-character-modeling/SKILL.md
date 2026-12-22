---
name: blender-character-modeling
description: Build detailed, editable characters in Blender from reference images, turnarounds or video. Start new characters with reference matching, blockout and sculpting. Also use for targeted mesh corrections, anatomy and pose review, requested high-to-low retopology, UVs, baking and export checks.
---

# Blender character modeling

**When the user says “dựng theo ảnh” or “model this character from the image”, start at Phase 1 and build the detailed character (HIGH) in Phase 2.** The first modeling work is a camera-matched blockout. Finish and check the editable character. Skip Phase 3 unless the user requests optimization, retopology or a LOW deliverable. Complete the relevant surface and delivery work for the requested model. Do not ask for a triangle budget just to start.

## Choose the starting point

- **New character from references.** Inspect the supplied images or footage, then match camera, pose and proportions. Even if a final budget or game LOD is requested, record it as a delivery constraint. Defer per-part allocation and LOW construction until the source is ready. If the user explicitly requests direct low-poly modeling without HIGH, fit and check the blockout first, then build to that target without assuming a bake source.
- **Existing character.** Inspect the actual file and establish its role. For an optimization request, a verified detailed source can satisfy Phase 2. For a review, rank findings. For a local repair, change only the affected region. For UV-only work, preserve geometry and animation.
- **Resume.** Check saved work for this character and continue at the first unfinished requested step. Treat bundled examples and unrelated scene meshes as references. Honor requested stopping points. A continuous run keeps the checks without adding approval pauses.

Match the user's language. Build the actual asset when asked to model. Use the five phases below in order for a complete high-to-low build.

## Phase 1 — Inspect references and set up

1. **Identify the subject and output.** Distinguish design, style and topology references. A video of another character can demonstrate technique without defining the target proportions. Resolve the pose and whether the user needs a still, an editable model or a deformable asset. Identify what must survive, such as a rig, shape keys or painted UVs. Use reversible assumptions for unspecified details and disclose them at delivery.
2. **Protect inputs and choose views.** Inspect the relevant Blender scene. Use a versioned file, new scene or isolated collection. Preserve source meshes, transforms, materials, UVs and rig. Save a baseline for revisions. Separate the source camera from neutral inspection views. Identify observed, measured and inferred landmarks before fitting. See [Reference fitting](references/reference-fitting.md).

## Phase 2 — Build and check the detailed character

3. **Block out.** Fit the ground plane, center of rotation, perspective, head tilt, shoulder line, rib cage and pelvis with simple masses. Reproject into the source camera. Shared drift across the head, shoulders and feet warrants a camera or pose check. When a humanoid design shows bare limbs, hands or feet, or needs a body under its clothing, generate them at the measured lengths with [Parametric body](references/parametric-body.md). For a blockout-only task, verify and deliver this stage.
4. **Refine proportions and sculpt.** Establish skull, jaw, neck, clavicles, joints and support foot alongside hair volume and garment shells. Compare landmark heights, widths and cross-sections. Separate scalp from hair and shoulder from costume. Resolve brows, lids, cheeks, muzzle, nose, mouth, fingers, thumb base and accessories. Follow [Sculpt and deformation](references/sculpt-and-deformation.md). Keep the geometry editable and give each part segments in proportion to its size on screen.
5. **Validate HIGH.** Compare the character to the supplied references in matched views. On a turnaround, run the [outline comparison](references/tools.md#compare-the-outline-with-a-reference-view) for every side. Inspect front, profile and three-quarter silhouettes, then the rear three-quarter and top views that a turnaround leaves out. Check negative spaces, anatomy, face and hands in neutral clay and with available color. Correct visible mismatches. Where the character is built from cages, pass the [edge flow audit](references/tools.md#audit-edge-flow). Quad counts and closed meshes do not show whether the topology is usable. Preserve the detailed mesh in a saved file or collection with comparison views.

## Phase 3 — Optimize only when requested

Before a **HIGH → LOW** conversion, identify the actual detailed source for this character by file or collection and check it against the reference or intended pose. If it is missing during a new build, finish Phase 2 first. If the user asked to optimize an existing model and the source is unavailable, request that model. A picture, guide scene or rough blockout alone cannot establish a bake source.

6. **Plan LOW.** Now use [Low-poly optimization](references/low-poly-optimization.md). Map HIGH components to independent LOW parts or texture receivers. Allocate triangles by silhouette, motion, contact and paint needs. Respect the requested budget, UV policy and method limits.
7. **Build topology.** Preserve HIGH. For quad-based work, fit continuous loops to the forms. Never substitute edge collapse for requested retopology. The [illustrated cat example](references/jade-guardian.md) shows face rows, finger webs, pole caps and UV layout. Its counts, pose and texture sizes are example-specific.
8. **Check the editable cage.** Compare wireframes and silhouettes at matched angles, including face and hands. Inspect manifoldness, intersections and per-part counts. Pass the [edge flow audit](references/tools.md#audit-edge-flow). Save the quad master before splitting faces.
9. **Test required deformation.** For a moving character, prototype binding and check blinks, head motion, finger flexion and garment clearance at intermediate and extreme poses. Fix clipping, volume loss and shading breaks before final UVs.

## Phase 4 — Surface the requested model

Work on the mesh the user asked to receive. If it needs motion and Phase 3 was skipped, test deformation on that mesh before final UVs.

10. **Normals.** Check smoothing and sharp edges. For LOW, verify any transferred normals against HIGH.
11. **UVs.** Follow [Surfacing and delivery](references/surfacing-and-delivery.md) for texture sets, seams, texel density, distortion, overlap and mip padding. Respect existing paint and UV requirements.
12. **Delivery triangles when needed.** Keep the editable master. Apply the requested diagonal convention on the delivery copy and recheck corner UVs and normals.
13. **Texture and shade.** Paint or set up the requested materials. For high-to-low baking, align verified donor and receiver copies, bake against the final split, check for projection misses before padding and inspect color, normals and outlines separately.

## Phase 5 — Verify and deliver

14. **Review the result.** Compare final views with the design, including any corrected regions. Recheck silhouette, details, seams and required poses.
15. **Reopen and export.** Reopen the saved asset and reimport requested exchange files into a clean scene. Compare scale, materials, texture dependencies, rig, morphs, vertex order where required and actual triangle counts per requested LOD.

## Diagnose a revision

When the user supplies a mesh midway through a build, retain three distinct states if available. Compare the last pre-reference version, the supplied mesh and the revision in matched cameras. Record differences in pose or accessories and attribute changes only where the evidence supports them. Flag missing baselines instead of recreating an imagined earlier result.

Reproduce the exact problem pose, crop and lens first. Lock unaffected landmarks. Test the smallest plausible correction on a duplicate or shape key. Compare the original angle, the opposite side, a previously correct view and a withheld view when available. If the fix damages another angle, revisit the underlying volume or pose. Keep an untouched evaluation view when iterating against validation images.

For a static reference, rotations you create reveal inconsistencies but cannot verify hidden geometry. For footage, report the scope of any holdout, its units, sample count and regressions. Distinguish measured 2D agreement from 3D accuracy. Do not claim a 1:1 reconstruction from unobserved surfaces.

## Optional tools

Resolve paths relative to this skill's directory. The [tool guide](references/tools.md) gives commands, input formats and limitations.

- `scripts/reference_stage.py` builds an editable Blender reference stage from manually recorded landmarks, with optional packed image empties and orthographic cameras.
- `scripts/silhouette_check.py` compares one side of the model with a reference image in its own pixels. It tells a framing error from a shape error and lists where the outlines differ.
- `scripts/view_checks.py` reserves contiguous frame ranges and scores matched contour samples or per-frame mean absolute errors with point weighting.
- `scripts/quad_loops.py` builds reusable quad rings, capped orbs and tubes with predictable face counts.
- `scripts/parametric_body.py` generates a quad body, or its hands, feet, arms and legs, from measured lengths, with joint centers and an optional rig. It needs a 75 MiB download. [Parametric body](references/parametric-body.md) has the commands.
- `scripts/blender_review.py` inspects a scene without saving it, tests UV overlap, and optionally renders matched clay views. Use `--edge-flow` with `--wire` to judge a cage, `--target-tris` for per-mesh counts and topology checks, or `--bake-mask` with a UV domain to locate projection misses.

Use Blender directly or through an available Blender integration. When an integration is unavailable, use a background Blender process if installed. Keep untrusted scene auto-execution off. Start unusually heavy work with a small preview and use CPU rendering if the graphics driver is unreliable. Run one GPU-rendering Blender process at a time. Several at once can hang the driver and freeze the user's desktop.

## Handoff

Deliver the requested files and relevant evidence. Include the most revealing before/after angle for a correction. Give the triangle count of the cage, of the model with its modifiers on and of the heaviest parts. State what was measured, what was inferred, which poses and exports were tested, and which limitations remain. Distinguish a static reconstruction, a model with limited shape keys, and a skinned character with an animation rig.
