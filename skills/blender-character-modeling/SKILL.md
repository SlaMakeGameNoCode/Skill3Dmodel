---
name: blender-character-modeling
description: Build and verify an editable Blender character from an image, turnaround or footage. Use for “dựng nhân vật 3D theo ảnh”, reference matching, local anatomy or mesh corrections, and requested retopology, rig, UV, bake and export checks.
---

# Blender character modeling

Study the original, trace every visible feature, measure, then build. A whole-body overlap score cannot excuse a wrong eye, jaw, hand, garment or accessory. For each new character follow the **nine phases** below. All 23 step numbers stay stable. Step 4 has two checks and step 7 starts with the rough full figure.

## Pick the route

| Request | Route |
| --- | --- |
| New character | Read [workflow and exact formats](references/workflow.md) through the current phase and [outline](references/outline.md). Start at step 1. Build the actual asset. |
| Photo, illustration or footage | Start with [camera and pose fitting](references/reference-fitting.md). Use the same measured camera for every comparison. Reserve held-out views separately. |
| Existing checked HIGH supplied for finishing | Use [existing source and finish](references/workflow.md#finish-and-reopen). Record who supplied the source and which finishing tasks they requested. A finish-only report leaves 1–13 unverified. |
| Review or repair only | Use [diagnose a revision](#diagnose-a-revision). Respect the supplied scope. Reproduce the fault and test the changed regions, directly affected contacts and previously good views. Do not claim a complete new build. |
| Resume | Re-read this file and run the status command on the same study before touching the model. See [migration](references/workflow.md#migration) for older studies. |

## Check before moving on

Use absolute paths, a fresh project directory and a fresh output name per attempt. Preserve the original, every revision used as evidence and user-edited work. Keep untrusted scene auto-execution off. Use a CPU render and one GPU-rendering Blender process at a time. Use the user's language for progress and handoff. Preserve both logs, their companion receipt folders and verified decisions in `.decision-receipts`. Use a separate project marked `.character-test` only for automated fixtures.

Run `python -X utf8 "$SKILL/scripts/steps.py" STUDY` after each step. Read the first open check, its page and the relevant [pictures](references/pictures.md). The tools derive `LOCKED`, `WORKING`, `FAILED` and `PASSED` from evidence. Out-of-scope steps have separate applicability. A full report is available with `--json`. The common completion test in **both Claude and Codex** is `steps.py STUDY --check` with exit code 0. A host reminder is supplementary.

- Inspect every required image individually, full size. Enter its random five-character code as you look. Never use scripts, crops of codes, contact sheets or guessed codes to replace inspection. The code confirms access only. Describe and cross-check eight observations per important region.
- **Show** means embed the requested pictures directly in a message now, record the response or `shown, no answer yet`, and continue unless the user required approval. A file path alone is insufficient. Revisit unanswered points in the handoff. A decision to omit a feature, retain a difference, select a primary view or measure a flagged source must be a [separate verified reply](references/workflow.md#decisions). Never substitute the brief.
- Missing evidence, omitted items, wrong proportions, hidden missing structure, invalid layers, stale measurements and violations of the brief block dependent work. Use fresh files and repeat the affected checks after corrections. Never manually edit the event log, change the test, reuse approval on a different build or use review mode for a new asset.
- Audit every piece visible in the render, including the original HIGH, each pose and reopened exports. On a preserved working copy convert visible curves, hair and text to mesh, realize instances and apply procedural geometry. Match camera, viewport, modifier and render visibility. Inspect the audited names and counts. A partial collection cannot certify the character.
- No time limit or fixed repair count determines acceptance. After three measured attempts without improvement, inspect source scale, camera, occlusion and construction method and document the diagnosis. If the evidence cannot resolve the discrepancy, report the exact blocker, affected parts and measured deltas. Only the user can reduce scope. Keep any stricter user or project limit on revision rounds.
- A cosmetic issue may be listed as `cosmetic` under Leftovers while building. Resolve it or explicitly justify it at the final comparison. Critical measurement failures cannot be deferred or explained away. Report a broken tool as an unchecked step.

## Nine phases and 23 checks

| Phase | Step | Work and evidence required to advance |
| --- | --- | --- |
| 1. Brief | 1 Subject | Quote the request, output and preservation constraints in Task. Record the anatomy, target mesh type, requested downstream steps and exports in the plan. HIGH is the default. Direct LOW needs the user's request. |
| | 2 Inputs | Verify every image, calibration, crop, pose, scale and lens. Inspect source metadata and registered outlines. Resolve conflicting directions before measuring. Generated guides can suggest hidden structure only. |
| 2. Study | 3 Inventory | Run `study_sheet.py`. Inspect every enlargement. List left and right features separately, including every visible eye element, finger, lock, garment layer and accessory. Record attachment, overlap, carrier and paths or occluder per view. Back up genuine omissions with observations per view or the user's explicit request. |
| | 4.1 Samples | Run `measure_sheet.py` on each view. At least 80% of actual distinct rows must be sampled per view. Inspect the color runs and row images. |
| 3. Draw | 5.1–5.7 Contours | Select and correct actual source paths with `trace_sheet.py`. Split paths that cross from one item to another. Inspect silhouette, skull/jaw/neck, enlarged face, hair, body, garments and accessories separately. Trace small enclosed marks and surface prints. Review every unassigned color region and gap. Each region needs a local owner. **Show the combined overlay before any 3D.** Keep the saved coordinates. |
| | 6 Identity curves | Reuse the visible paths from 5.2 and 5.3. Check facial or creature landmarks and record Identity / curves. Use original evidence for every visible mark. |
| 4. Proportions | 4.2 Board | Verify both anchors, every regional observation and every item/view row in `board.md` from `board_check.py`. Check side, layer and feature assignments against the original. Distinguish direct, derived, inferred and unknown values. Measure required widths in each applicable view. Verify distributed cross-sections along both edges of each visible limb. |
| 5. Blockout | 7.0 Rough whole | Build only broad volumes. Run `stage_check.py --stage blockout`. Check real cross sections and every projected path at source scale. Track interior segments awaiting assembly. **Show** the rough fit. Detail waits for a pass. |
| 6. HIGH | 7 Head | [Head](references/parts/head.md) and [eyes, mouth and ears](references/parts/eyes-mouth-ears.md). Inspect anatomy separately with `head_check.py` or the nonhuman structural check. Check character likeness against the original, including the chin tip. **Show** the bald head and measured result before hair. |
| | 8 Hair | [Hair](references/parts/hair.md). Check mass first, then separate fringe, rear and lock cycles when present. **Show** the hair mass. Check occlusion of eyes, ears and shoulders. |
| | 9 Body | [Body](references/parts/body.md) and [hands and feet](references/parts/hands-feet.md). Check trunk, arms, hands, legs and feet independently. For creatures and machines, trace both flanks of each distinct appendage and check its local widths even in a shared body. Preserve an inspectable HIGH base under clothing. |
| | 10 Layers | [Clothes and accessories](references/parts/clothes.md) from skin outward. Check every isolated garment, shoe and prop. Reconcile each contact, visible pin and previously obscured trace with the assembled model. Every item declared fully hidden in a view must expose zero pixels there. **Show** the neutral base, dressed figure and isolated layers. |
| 7. Verify HIGH | 11 Whole figure | Run `outline_check.py` against all original views, including fitted perspective. Inspect the largest edge gap even when the median is zero. Reconcile the overlay with the turned views. **Show** the full overlay. |
| | 12 Color | Apply the reference colors, folds and shading. Check the saved colored file with `stage_check.py --stage colors`. Measure painted features on their own visible strokes. Inspect the five extra turns for stains, gaps and color bleeding. Check every region listed as too small or hidden to sample. |
| | 13 Compare | Run `part_check.py` on the exact colored version. Inspect every pink frame and wireframe. Verify small marks, fasteners, knots, pupils and ink contacts at native resolution even with no frames. Cite the passing measurement for each identity feature. Fix head and face differences unless the user explicitly accepts each frame. Improvement alone leaves a difference open. Run `deliver.py` to audit and reopen HIGH. |
| 8. Requested finish | 14 Plan | [Low-poly plan](references/low-poly-optimization.md). Map HIGH to LOW and distribute the budget per part. |
| | 15 Master | [Game mesh](references/game-mesh.md). Build a deformable master with deliberate loops. Retain HIGH. Respect constraints on joins, eyelids, UVs, rig and shape keys. Map shallow baked details in `evidence["15"].texture_receivers` and check the actual painted result. |
| | 16 Cage | Compare [edge flow](references/tools.md#audit-edge-flow), silhouette, face and hands beside HIGH in the same cameras. Inspect each local surface discrepancy and the front, side and back difference images. |
| | 17 Motion | Check neutral, intermediate and extreme poses and close-ups of joints, blinks, fingers and clothing. |
| | 18 Normals | Check normals, shading and hard edges against HIGH per [game surface](references/game-surface.md). |
| | 19 UV | Inspect [UVs](references/surfacing-and-delivery.md), density, seams, padding, overlap and collapsed faces. |
| | 20 Split | Triangulate a delivery copy, preserve the master, and recheck corner UVs, normals, count and deformation. |
| | 21 Texture | Paint or bake on the intended delivery mesh. Check undilated coverage, maps, shading, seams and outlines. |
| 9. Deliver | 22 Final review | Always inspect and **show** final matched views, wireframes, poses and corrected regions. |
| | 23 Reopen | Reopen the saved file and import every export into a clean scene. Check size, geometry and the attributes supported by each format. Mark STL as geometry only. Compare FBX action ranges before applying any timing adjustment. Run the final `--check`. |

For **each major part** in 7–10 follow [one part at a time](references/workflow.md#one-part-at-a-time). Reopen source, close-ups, tutorial images, traces and measurements. Activate the unit, build that unit, render from the source cameras and rotated views, measure, inspect, correct and recheck. Only minor items of the same type and layer share a cycle. A general overlay cannot close several units. The [construction guide](references/build-parts.md) and [sculpt and deformation guide](references/sculpt-and-deformation.md) cover forms and editable loops. [Mesh policy](references/workflow.md#mesh-policy) governs triangle examples in training material.

## Diagnose a revision

When the user supplies a mesh midway through a build, retain three distinct states if available. Compare the last pre-reference version, the supplied mesh and the revision in matched cameras. Record differences in pose or accessories and attribute changes only where the evidence supports them. Flag missing baselines instead of recreating an imagined earlier result.

Reproduce the exact problem pose, crop and lens first. Lock unaffected landmarks. Test the smallest plausible correction on a duplicate or shape key. Compare the original angle, the opposite side, a previously correct view and a withheld view when available. If the fix damages another angle, revisit the underlying volume or pose. Keep an untouched evaluation view when iterating against validation images.

For a static reference, rotations you create reveal inconsistencies but cannot verify hidden geometry. For footage, report the scope of any holdout, its units, sample count and regressions. Distinguish measured 2D agreement from 3D accuracy. Do not claim a 1:1 reconstruction from unobserved surfaces.

## Handoff

Read [tools](references/tools.md) when invoking a helper. Examples illustrate individual techniques and coordinate formats only. Never submit an example as the requested character. If someone else carries out part of an authorized job, give them this file, the study and the active unit, then verify the results yourself. Treat tutorial meshes as ungraded examples. Trace the supplied character from scratch. Never transfer a tutorial's omissions, proportions, approvals or image codes to a production study.

Report the final gate result, actual files, handover page, most revealing comparisons, what remains different, source uncertainty and resolution-limited measurements. Name excluded steps and user omissions, poses tested, every reopened export and whether the asset is static, uses shape keys or has a working rig. If stopped early, state the last verified check and the exact open one. Keep partial candidates clearly labeled.
