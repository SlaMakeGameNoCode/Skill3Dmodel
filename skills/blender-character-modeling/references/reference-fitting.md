# Reference fitting and validation

## Decide what each source can establish

Use the strongest matching evidence **per feature**. A stylized drawing may define the expression better than a rough scan. A mesh may reveal cranial depth while carrying broken topology or baked lighting. Record conflicts and the design choice you made. Do not transfer an unrelated character's anatomy simply because the reference contains more views.

### One illustration or photograph

- Save the uncropped image and its pixel dimensions. Mark ground contacts, crown of skull, hair apex, chin, eye corners, clavicles, acromia, elbow axes, wrist creases, pelvis, knees and malleoli where visible. Annotate occlusion and confidence.
- Estimate yaw, pitch, roll and perspective. Block the weight-bearing leg, contrapposto, foreshortening and head tilt. Change camera distance and focal length together to test perspective while keeping image occupancy stable. Keep an observed pose and a neutral working pose when useful.
- Give the picture to [`study_sheet.py`](outline.md) as one `front` view with `"perspective": true`, and any other picture of the character as `"view": "other"`. The items, rows and curves of the face are then kept in the plane of the picture, and `Figure` opens on them. Give its angle as `"turn"`. `part_check.py` then sets the model beside the picture from that side, area by area, and asks for a line per item. It measures nothing there, so compare your render from the source camera as well.
- List the visible items and trace each one over the picture in the order outer contour, face, hair, body, clothes, accessories. Keep the traces as curves in the plane of the source camera. After each group overlay the model on them in that camera, then run the [edge flow audit](tools.md#audit-edge-flow) before the next group.
- Compare a posed render in the source camera. Do not infer rest arm length from the projected fingertip of a flexed arm. A pocket hides the wrist and palm. Build their articulation in the neutral pose before checking the pocket pose.
- For a consequential hidden form, try two plausible volumes while pinning visible landmarks. For example, vary occipital depth while keeping the facial plane and hairline fixed. Rotate both candidates and check the jaw angle, ear clearance, nape and cervical insertion. Record the choice as an inference.
- Auxiliary sketches or generated views can suggest a design. Keep them separate from independent observations. Never turn an invented back view into a measured accuracy target.

### Turnaround sheets

For a front and a side drawing without perspective, [Study and outline a sheet](outline.md) carries out this section with commands. Normalize each view independently. Match ground, a common top landmark and centerline with uniform scale and translation. Recheck the eye line, shoulders and pelvis. Retain residual disagreements instead of stretching individual body regions to force alignment. Confirm whether left and right describe the subject or the viewer. Run the [outline comparison](tools.md#compare-the-outline-with-a-reference-view) as soon as a blockout exists. Edges that all miss in one direction come from the frame, not from the proportions.

For a front view of height H measured between the same two landmarks, report widths as w/H and vertical position as (ground_y − y)/H for downward-positive image coordinates. For a shoulder-to-hair check, record the shoulder sampling height and the widest visible hair span. Compare the two widths separately before changing head scale. Ratios are design-specific. An accessory, ear tip or lifted heel can change the normalization.

### Turntable footage and synchronized crops

1. Check whether the body holds a rigid pose. Detect cuts, moving cloth and camera changes. Separate full-body and portrait panels and calibrate each panel's crop, scale, lens model, target and viewing direction. Keep a mapping between timestamps, source frame indices and Blender's frame numbers.
2. Reserve validation segments before fitting. Use contiguous ranges around diagnostic views, with a guard band at each boundary. Account for temporal filters, repeated angles and wraparound in looping footage. Reserve whole angular neighborhoods if near-identical angles recur at distant timestamps. Log which stages used the held-out frames.
3. Segment foreground silhouettes. Check fringe tips, translucent cards, costume gaps, pale details against pale backgrounds and shadows by hand. Evaluate camera residuals on several separated landmarks. A narrow crop cannot establish whole-body scale.
4. With consistent, calibrated views, intersect back-projected silhouette volumes to estimate a visual hull. Voxel carving and Marching Cubes can provide a dense starting surface. A visual hull cannot recover a hidden concavity. Inspect sections at hair against skin, sleeves against torso or a tail against a skirt. Separate accidentally fused shells before smoothing or retopology.
5. Measure local profiles in the original pixel grid. For the mandibular contour, pin the eyes, nose and lips, adjust cheek and chin depth, then inspect the neck shadow independently. For bangs, track how much of the eyelid is visible as yaw changes. For eyes, inspect the lid–iris boundary even when the exterior mask is unchanged.
6. Recheck validation views once the candidate is frozen. If you tune against those views, mark them as development views. If the base mesh or calibration used the complete clip, a downstream holdout tests only the subsequent fitting stage.

### Existing FBX, GLB or Blender scene

- Import into a separate collection or isolated file. Inspect unit scale, axis conversion, negative transforms, rest pose, modifiers, UV sets, material assignments, embedded textures, shape keys and armatures.
- Decide whether the user wants reference-only measurements, a repair of the original topology, or a new asset. For a repair, preserve indices and bindings unless incompatible changes were requested. Before transferring textures, verify correspondence. Matching vertex counts alone do not prove polygon or corner order.
- Align the same pose and origin with a documented similarity transform. Use the same camera, scale, visible layers and outline setting. Compare skull, hair, garment and anatomical shoulder widths separately. Exclude unmatched props from both masks or report them separately.
- For surface depth, align landmarks and sample shared rays on exposed skin. Record units, region and valid hits. Hair, eyeballs, collars and the neck can intercept a ray. Inspect outliers and the opposite profile before accepting an average.

## Make measurements interpretable

- Silhouette intersection over union equals intersection area divided by union area. Track local gaps and internal boundaries separately. A near-perfect external silhouette can hide a broken eyelid or fused fingers.
- A vertical contour error uses corresponding visible columns. Use a normal-direction distance or equivalent landmark measurement where the boundary is nearly vertical or not single-valued. Use consistent visibility masks and sampling for all candidates.
- Aggregate absolute errors over all valid samples. Weight frame means by valid point count. Report frame-level regressions and the number of valid points at the worst angle. A large residual on nine points merits inspection before an anatomical change.
- A lower pixel error at one crop does not establish physical depth, rig quality or identity. Validate the intended motion separately.
