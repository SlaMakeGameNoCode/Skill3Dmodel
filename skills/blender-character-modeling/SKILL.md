---
name: blender-character-modeling
description: Build, sculpt, refine, or review editable 3D characters in Blender from concept art, a single image, turnarounds, turntable footage, or an existing mesh. Use for reference matching, anatomy and silhouette corrections, retopology, UVs, stylized shading, and character deformation or export checks.
---

# Blender character modeling

Use the requested deliverable to set the scope. Build the actual asset when asked to model. For a review, diagnose and rank findings. For a localized fix, keep the existing design and change only the affected regions. Match the user's language in conversation and keep technical labels unambiguous.

## Start with the evidence

1. Inspect the supplied files and the current Blender scene if relevant. Identify the target character, style reference, geometry reference, intended pose, and requested output. A video of a different character may illustrate rendering style without supplying the target's proportions.
2. Separate a pose-matched still, an editable sculpt, and a deformable game asset. Resolve requirements that change the build, such as facial animation, finger articulation, engine, LOD budget, or preservation of shape keys. Use a reversible assumption for unspecified details. State it at delivery.
3. Preserve source files. Work on a versioned copy, new scene, or isolated collection. Save a baseline at the reported camera and pose. Keep the original mesh, UVs, transforms and rig available for comparison. Never reset an occupied live scene to run a helper.
4. Choose evidence and validation views **before fitting**. Mark each important landmark as observed, measured from a 3D reference, or inferred. Keep the source camera separate from neutral orthographic inspection views. See [Reference fitting](references/reference-fitting.md) for single images, multiview footage, FBX and GLB.

## Build and check in passes

| Pass | Action | Check before spending more detail |
| --- | --- | --- |
| Camera and pose | Fit the ground plane, center of rotation, perspective, head tilt, shoulder line, rib cage and pelvis with simple masses. | Reproject the blockout. A shared drift across the head, shoulders and feet warrants a camera or pose check. |
| Proportions | Establish the skull, jaw, neck insertion, clavicles, joints and support foot. Block hair volume and garment shells alongside the body. | Compare landmark heights, widths, negative spaces and cross-sections in front, profile and three-quarter views. Separate scalp from hair and acromion from costume. |
| Sculpt | Resolve the brow, orbit, cheek, nose, muzzle, lips and jaw-to-neck transition. Check hair overlap and the thumb base early. | Inspect a neutral clay pass, an unlit color pass and the intended outline. Check inner contours as well as the outer silhouette. |
| Deformation | Prototype the required blinks, head motion, finger flexion and garment clearance. Plan edge flow, retopology and binding around those tests. | Scrub intermediate and extreme poses before committing final UVs or bakes. Look for clipping, volume loss and shading breaks. |
| Surface | Lay out UV islands by texture set. Budget texel density, pad seams, bake or paint and tune the stylized shader and ink. | Recheck the same views with color, normals and outlines isolated. Inspect seams at the target mip level. |
| Delivery | Reopen the saved asset. Reimport requested exchange files in a clean scene and compare the same cameras, morphs and poses. | Verify scale, silhouette, materials, texture dependencies, rig, vertex order where required, and evaluated triangle budget per LOD. |

Use [Sculpt and deformation](references/sculpt-and-deformation.md) for anatomy, hair, eyes, hands and retopology. Use [Surfacing and delivery](references/surfacing-and-delivery.md) for UV repair, texture projection, shading and export. Apply the passes relevant to the assignment. A UV-only request should preserve geometry and animation.

When the user supplies a mesh midway through a build, retain three distinct states if available. Compare the last pre-reference version, the supplied mesh and the revision in matched cameras. Record differences in pose or accessories and attribute changes only where the evidence supports them. Flag missing baselines instead of recreating an imagined earlier result.

## Diagnose a revision

Reproduce the exact problem pose, crop and lens first. Lock unaffected landmarks. Test the smallest plausible correction on a duplicate or shape key. Compare the original angle, the opposite side, a previously correct view and a withheld view when available. If the fix damages another angle, revisit the underlying volume or pose. Keep an untouched evaluation view when iterating against validation images.

For a static reference, rotations you create reveal inconsistencies but cannot verify hidden geometry. For footage, report the scope of any holdout, its units, sample count and regressions. Distinguish measured 2D agreement from 3D accuracy. Do not claim a 1:1 reconstruction from unobserved surfaces.

## Optional tools

Resolve paths relative to this skill's directory. The [tool guide](references/tools.md) gives commands, input formats and limitations.

- `scripts/reference_stage.py` builds an editable Blender reference stage from manually recorded landmarks, with optional packed image empties and orthographic cameras.
- `scripts/view_checks.py` reserves contiguous frame ranges and scores matched contour samples or per-frame mean absolute errors with point weighting.
- `scripts/blender_review.py` inspects a scene without saving it, reports mesh and UV indicators, tests UV overlap within a specified texture set, and optionally renders consistent orthographic clay views.

Use Blender directly or through an available Blender integration. When an integration is unavailable, use a background Blender process if installed. Keep untrusted scene auto-execution off. Start unusually heavy work with a small preview and use CPU rendering if the graphics driver is unreliable.

## Handoff

Deliver the requested files and relevant evidence. Include the most revealing before/after angle for a correction. State what was measured, what was inferred, which poses and exports were tested, and which limitations remain. Distinguish a static reconstruction, a model with limited shape keys, and a skinned character with an animation rig.
