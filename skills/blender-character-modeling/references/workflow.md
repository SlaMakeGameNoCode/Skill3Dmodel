# Evidence for a character build

Follow [SKILL.md](../SKILL.md) in dependency order. This page describes v5 inputs and receipts. Use the user's original wording for decisions and the user's language for observations. Keep JSON in UTF-8. Use distinct project, run, model and export paths. Run folders must have unique basenames. Do not repurpose another character's study.

## Commands and state

Set `$S` to the absolute scripts directory, `$B` to Blender and `$P` to an empty project directory containing your input copies. Use a new background process and fresh output folder for each run. The examples use PowerShell.

```powershell
$D = "$P/study"
$launch = @('--background','--factory-startup','--disable-autoexec','--python-exit-code','1')
& $B @launch --python "$S/study_sheet.py" -- --views "$P/views.json" --height 1.74 --out $D --only-sheet
python -X utf8 "$S/steps.py" $D
python -X utf8 "$S/steps.py" $D --json
```

Use `--only-sheet` only if no additional concept or view was supplied. Replace 1.74 with the agreed height in Blender units. A failed Blender command, missing evidence or nonzero final exit leaves the dependent work open. Read the first open check and resume there. A fresh study creates `study/plan.json` and `items.md` beside `views.json`. Never change `study.json`, saved reports, `steps.jsonl` or `finish-steps.jsonl`. Keep `.steps-receipts` and `.finish-steps-receipts` with their logs. The tools write and cross-check them, including actual comparison frames. A missing or altered companion is an error. The two copies catch accidental edits or a rewritten log alone. They cannot prevent an editor who controls every file and the tools from changing both. Keep the original files of all accepted checks.

Move or copy the whole project together, including hidden receipt folders. Keep the generated `project_root` unchanged. The tools first verify the original log and then resolve files inside that project against the open copy. Missing local evidence fails even if the originals still exist. Files originally outside the project remain external dependencies. Prefer project-relative paths for views and exports. Pack image maps into the delivered model or preserve their paths. Moving a folder cannot repair absolute paths stored inside Blender or a third-party export.

- Check 4 includes 4.1 and 4.2. Check 7 includes 7.0 and the head. The machine order is `1 2 3 4.1 5 6 4.2 7.0 7 8 9 10 11 12 13`, then applicable checks 14–21 and always 22–23. A locked check names its prerequisite. Failed evidence needs a new run. Missing review work is working. Optional steps outside the brief have `applicable=false`.
- In `items.md` open the file under each heading before entering its five characters. Look at every numbered teaching image in `study/how` for the active part and fill `Sheets`. For a new run put all its picture codes on its `Runs` line. Write the visible outcome on its `Reviews` line. Name the visible feature and describe its shape, position, contact, measured discrepancy or appearance on rotation. The English and Vietnamese word lists issue advisory warnings in the console and the `warnings` field of `--json`. Read each warning alongside the actual pictures. Vocabulary cannot verify the truth of a sentence. Missing, generic or reused study answers still fail. The tool also checks picture codes and measurements independently.
- When asked to show a result, embed the actual images in the conversation first. Append `-> shown, no answer yet` or `-> user: their reply` to that review. In a dedicated `user` field use the same answer without the arrow. A record of showing an image is an attestation. Picture codes and statements about showing images cannot prove that anyone inspected or understood them. Exceptions need the separate evidence below.

## 1–3. Request, cameras and inventory

Fill `Task` with `asked`, `output` and `keep`. Quote the brief. Use `nothing` for an empty preservation list. In `plan.json` fill `profile` (`human` for human anatomy even when stylized, `nonhuman` for different anatomy), `basis`, `input_review`, `topology`, `rules`, `requested` and `exports`. For nonhuman anatomy give visible structural differences in `nonhuman_evidence`. A human face and human limb structure still need the human board. Choose `clear`, `ink` or `soft` for each measured view under `clarity` based on the actual edge spread. Record the camera, pose, scale, crop, quality and missing views. Keep clean originals. Name any generated guide as `view: other`. It can only support an inference. Never relabel it as an original.

See [outline](outline.md) for `views.json` masks and anchors. A perspective entry needs `"perspective":true,"camera":"MatchedFront"` with that fitted Blender camera in every saved scene. Keep pose and original image dimensions fixed. Calibrate before tracing. Use `check_only` only to compare a repeat of a measured axis. It need not duplicate the full board, but its visible features, including unique details, still need trace and projection checks. Keep withheld evaluation images outside this study until validation.

### Decisions

Verify exceptions against a separate user response after the study began. Use one complete line per decision naming the exact item, frame code or view. Send a batch as decision lines only. Keep questions, conditions and quoted examples separate. In the originating T3 conversation the tool checks the author, thread, time and wording against local read-only history. It stores a protected receipt in `.decision-receipts` bound to this study, request and specific decision. Other terminals and conversations on this machine can reuse a verified receipt under the same account. A new decision still needs its own verification. Preserve the receipts. Never edit the history, reuse Task, treat generated text as a reply or infer agreement from silence.

When the user already responded on DOC.LAB, read the submitted round with `get_answers`. To use its local evidence, identify the exact question in the existing plan, for example `"decision_pages":{"primary.front":{"job":"figure","round":2,"tab":"angle"}}`. Use the key `action.target` with `primary`, `source`, `accept` or `omit`. The tool reads only that question under the project’s `docs/trang` directory and checks the original thread and timestamps. A short view label such as `Hình trước (khuyến nghị)` can identify the primary view only when selected and submitted on a matching view-choice tab such as `Chọn góc`. Copy the exact label. A short chat message alone cannot do this. A written qualification takes precedence over a selection. A draft, an unanswered question or an unavailable record cannot authorize an exception. Keep the decision open if no verified reply is available. Do not create a page just to verify an existing chat reply.

- Inspect `source-info.json`. A guide the agent generated belongs under `view: other`. If the user explicitly adopts a supplied, flagged design, record the actual reply in `plan.json`, for example `"source_designs":{"front":"Dùng góc trước làm ảnh mẫu gốc"}`. Metadata can identify some generators. Missing or stripped metadata proves nothing about origin.
- Compare `registered-*.png` and `view-disagreements.json` for each pair of orthographic views on the same axis. More than 2.5% of exterior samples beyond the edge floor plus a half-pixel diagonal in either direction requires action. Correct registration in a fresh study or ask which view controls the disputed shape. A reply such as `Chọn góc trước làm chuẩn` goes in `"primary_views":{"x":{"view":"front","quote":"Chọn góc trước làm chuẩn"}}`. Use `y` for the side axis. Only the measured conflicting exterior is adjusted. The original outline, untouched regions and internal detail checks remain available. Re-register before changing an approved alignment.
- Examples of separate replies include `Bỏ miệng đi`, `Không cần miệng`, `Đồng ý khung K2W7M`, `Lấy hình trước làm chuẩn` and `Dùng góc trái làm ảnh mẫu gốc`. Copy only what the user actually said for the target. Questions, negations, conditional language and decisions for other targets leave the check open.

For each new feature write `- item name: attachment, overlap, underlying surface -> Carrier` under the closest image. Use a unique name per feature. If the object does not exist yet, leave off the arrow and add it before checking that unit. List every visible finger, lock, trim and fastener. Only genuinely repeated close-ups may say `nothing new`. Every `outline-*.png` needs a specific observation and code.

Run `python -X utf8 "$S/steps.py" $D --templates` to draft an inventory map when needed. Fill `plan.json`. These are excerpts for one front view, not a complete character.

```json
{
  "parts":{"faceBase":"head","cap":"mass","bangs":"fringe","torso":"trunk","arms":"arms","hands":"hands","legs":"legs","feet":"feet","tunic":"layer","pin":"prop"},
  "silhouette":{"front":["rim","armGap"]},
  "items":{
    "Left eye":{"part":"faceBase","group":"face","feature":"eye","mode":"mesh","views":{"front":["lidL","lashL"]},"visible_at":{"front":[[325,88]]}},
    "Left cuff":{"part":"tunic","group":"clothes","feature":"cuff","mode":"mesh","views":{"front":["cuffL"]}}
  },
  "absent":{"back":"The crop shows a shaved nape","locks":"The fringe ends in a single blunt edge"},
  "contacts":{"pin":["tunic"]}
}
```

The keys of `parts` are stable ids. Their order within each step is the build order. Use one `head`, then hair `mass`, `fringe`, `back`, `locks`, then `trunk`, `arms`, `hands`, `legs`, `feet` or a nonhuman `body`, then separate `layer`, `shoes` and `prop` units from skin outward. Repeat a role with different ids for separate garments or independent units. Add direct fit dependencies on earlier units in `contacts`. Never collapse the human body into one check. List genuinely absent groups, hair types and features in `absent` with visual reasons. Treat a humanoid face with paired, articulated limbs as human even if the character is a doll. Left and right labels on paws, legs or wings do not determine the species. Keep those labels for animals and machines and give the visible structural differences. For a creature or machine keep an item for each visible branch, appendage, joint housing and terminal piece. Trace both visible flanks. The three overall dimensions of a shared body cannot certify those items.

Give each visible left/right counterpart, iris, pupil, lash, brow and small accessory its own item. For eyes, irises, pupils, brows, lashes, ears, arms, hands, legs and feet visible from the front or back, account for both sides. Use the character's own left/right, such as `Left hand` and `Right hand`, or set each item's `side` to `left` or `right`. A hidden counterpart keeps its own mapped base. For a genuinely absent counterpart use the anatomical key such as `right_hand` under both `absent` and `absence_views`. A left wrist cannot establish the absence of a right hand. For a human without a usual part or feature, first check every image. Use `hidden` for covered anatomy. For a genuine absence give the reason in `absent`. Record the user's exact `user: ...` decision if supplied. Otherwise give `absence_views` for each view with a visible neighboring feature of the same anatomical region and the observed evidence. For a front-only mitten the entry could be `"finger":{"front":{"item":"Left mitten","observed":"A single curved mitten edge encloses the entire hand"}}`. Account for the other hand too if the evidence differs. Never infer an absence solely because a template lacks the part.

For human heads, follow the continuous jaw and chin even where the ink stops. Trace a visible nose in profile. The absence of a separate stroke or the presence of an adjacent eye or neck cannot excuse these measurements. A fully covered landmark needs `hidden` naming the actual visible covering item for each relevant view. The cover's traced outline must reach the claimed region. The assembly must also show that the covering surface is in front. A side lock beside the cheek leaves the exposed jaw measurable. An intentional omission requires a verified user decision.

Use `head` for skull, jaw, chin and neck. Use `face` for eye, iris, brow, nose, mouth and ear. Use the exact singular feature words `skull jaw chin neck eye brow nose mouth ear finger` where present. Group the remaining items under `hair body clothes accessories`. Give each item a path list per view, or `{"hidden":"covered by the left sleeve"}` for that view. Use `mode` as follows.

| Mode | Required evidence |
| --- | --- |
| `mesh` | Actual object names, comma-separated. `Lid` can cover `Lid.L` and `Lid.R`. No wildcard. For visible eyes, irises, accessories and sheer garments mark one or more interior source pixels per view in `visible_at`. Each point must lie on the subject inside that item's own traces. Closed outlines are checked separately. Open strokes use their combined bounds. The frontmost surface must be an intended carrier. |
| `paint` | Trace visible marks, give `why`, write `-> texture` and include the actual painted surface in the color review. Keep a mesh carrier in the unit. A painted stripe needs a consistent contrast direction across the boundary along the stroke. Split a multicolor motif where that direction genuinely changes. A row of nearby alternating checks cannot establish a missing stripe. |
| `hidden` | Give `why` and an occluder in every view. Still build the hidden base volume and map its object. A part declared completely hidden in a view must expose zero pixels in the assembled projection there. |
| `omit` | Quote the user's [verified decision](#decisions) in `why` starting with `user:` and copy that same value after `-> left out:`. A visible part cannot simply be omitted for convenience. |

For translucent clothing add `"sheer":{"under":"Left leg","visibility":"skin visible between alternating strands"}`. Trace both boundaries wherever visible. Measure clearance separately. Verify the underlying carrier and ray distance. At color and delivery the tool switches only a copy of the backing between black and white with and without the cloth. Inspect `contacts.fabric_contrast` in the color report. It records the visible fraction of the backing's contrast over a 3×3-pixel neighborhood. An undetectable response blocks a claimed see-through point. Judge the strength against the original close-up. This local render test cannot infer a physical opacity from a single picture.

## 4.1, 5 and 6. From pixels to seven contour groups

```powershell
& $B @launch --python "$S/measure_sheet.py" -- --study $D --view front --rows 7:1001:1 --split 0.12 --out "$P/rows-front-01"
& $B @launch --python "$S/trace_sheet.py" -- --study $D --curves "$P/paths-01.json" --out "$P/trace-01"
```

Use the actual first and last figure rows of **each** view. At least 80% distinct rows per view must contain samples. After a tool update, resample into a new output directory. Only current measurements count and each fresh complete set supersedes older samples. Nearby rows, columns and multiple reads of the same row add no coverage. Inspect runs across seams and slanted limbs. Review the row images before tracing.

Read `study/candidates.json` and inspect the outlines. Explicitly assign each useful detection. In `paths-01.json` keys under each view must match the plan exactly. Use `{"detected":0}` for a verified detection or draw missing segments in Blender units.

```json
{"front":{"rim":{"detected":0},"lidL":{"points":[[0.012,1.60],[0.033,1.612],[0.052,1.605]],"snap":"ink"}}}
```

Use `ink`, `edge`, `light` or `outline` for visible paths. Leave unsnapped and proxy guides outside accepted traces. Split a hair path where it runs onto an ear. Require at least 97.5% of every silhouette loop and 90% source-edge support for other paths. Long unsupported runs fail even above those totals. Trace small enclosed islands, hardware and prints individually.

Read `regions.json` alongside the image. Each detected color patch needs a named item with supporting local strokes. Inspect all ambiguous contacts. Use `"region_owners":{"front":{"12":"Left eye"}}` only if that patch belongs to those existing nearby traces. Draw any missing part before retrying. At assembly verify the owner against the visible model surface. Similar colors, highlights and very small marks can merge or split. Inspect the actual picture even when the list is empty. Review the proposed owner and `eligible` list at shared edges, especially the iris against the white of the eye. Correcting a supported assignment uses those original strokes. Restating the same owner keeps progress. A real reassignment requires a fresh assembly and dependent checks. An unsupported choice needs a different owner or the missing traces.

Inspect `unclaimed.json` and `unclaimed-*.png` on failure. Successful runs keep gap counts, positions and region owners in `curves.json` and draw missed samples in `gaps-*.png`. Only an open, low-contrast lighting change on the same surface may use `other_borders`, keyed by view and detected line id. Include `kind` (`shadow` or `highlight`), the nearby visible `item` and a local `why` of at least six distinct words. Resolve real background in the source mask. A lighting note never replaces a color patch or a real boundary.

Inspect each present group separately. The order is 5.1 silhouette in red, 5.2 head and 5.3 face in orange, 5.4 hair in yellow, 5.5 body in green, 5.6 clothing and shoes in blue and 5.7 accessories in purple. Every applicable group gets a separate numbered image. The head and face enlargements share the head extent so an untraced mouth stays in the inspection area. Look for it even when no face stroke points to it. A documented absence needs no invented trace. Retain `curves.json` with the source pixels, Blender coordinates, ownership and measured fit. **Embed each combined image before 3D.** Fill `Identity / curves` using the original features from 5.2 and 5.3.

## 4.2. Regional measurements and observations

Run `steps.py STUDY --templates` again after completing the inventory. Fill `study/measurements.json` and `study/observations.json`. Keep every generated row. Add extra rows such as `faceBase.jaw@132` or `hands.hand_width@right`. Use absolute top-left image pixels for anchors, including crop offsets. To resume contour review, read step 5 in `--json`. Each group lists the pictures still to inspect in `remaining`. The combined picture and the observation are required even after individual groups pass.

```json
{
  "faceBase.jaw":{"source":"measured","view":"front","lines":["jawL","jawR"],"a":[287,132],"b":[324,132]},
  "faceBase.depth":{"source":"unknown","why":"The only source is a straight frontal drawing"},
  "torso.chest_depth":{"source":"inferred","view":"front","estimate_px":48,"basis":"fold clearance","why":"An opaque coat hides the ribcage"}
}
```

If the whole crown is hidden by hair or headwear, keep bare head height and skull dimensions inferred or unknown. Measure `whole.covered_height` from the visible top of the main hair mass or covering layer to the chin. Bind those two endpoints on the rough and dressed models. The report calls this ratio `covered_ratio` and never treats the hair as measured skull. Measure the width and profile of the exposed head using its actual visible features.

Direct anchors must touch the original paths. A `derived` row also requires `from` with at least two measured keys of the same quantity on distinct calibrated orthographic views. Perspective checks stay separate. `inferred` and `unknown` rows never count as matched measurements. Do not invent a hidden size. If a required landmark cannot be established from the supplied evidence, report precisely which view or clearer reference would resolve it.

If a region is visible and a particular landmark cannot be measured, give `view`, `item`, `unseen` and a unique `why` with at least six distinct words. For `covered`, point at the visible occluder. For `no_landmark` or `subpixel`, point at the local visible item. A hidden unit or a depth with no usable view may simply state why. For required visible dimensions, measure the actual local feature in each applicable view. A side width, an unrelated carrier or an `unknown` entry cannot replace a measurable front width. Measure `whole.span` when both hands are visible together in a front or back view. Record unresolved axes as unknown.

For every unit answer `shape`, `count`, `bounds`, `relief`, `hidden`, `asymmetry`, `surface` and `turn`. Give counts and `[left,top,right,bottom]` boxes per view, using `0` and `null` for a hidden group. Explain projection, recess, left/right details, geometry versus paint and the most revealing rotation. The machine compares counts and boxes to the actual paths. Check the other observations against the images yourself. Edits to descriptive wording alone preserve valid measurements. A change to the counts or boxes needs a new board.

```powershell
& $B @launch --python "$S/board_check.py" -- --study $D --out "$P/board-01"
```

Read the indexed board and each annotated image. Check both endpoints. The initial size targets are 0.5% for full height, 1% for head count and vertical joint placement, 2% for head, face, limb length and torso width, 3% for torso depth, hands, feet, hair and clothing. The tool uses the reference span, face region or figure height specified per row. The limit is the larger of that percentage and 1, 2 or 3 source pixels for clear, ink or soft edges. Report `resolution_limited` when the floor dominates. Do not claim subpixel certainty. Both size and placement must pass independently. A whole-figure score never cancels a failed region.

The board also lists `part.trace@viewIndex-itemIndex` for every visible item in every view. Find the exact key in `board.md` or `profiles.json`. Audit its item, view, named paths and extent now. This supplies specific checks for both irises, each ear, each lock and every small detail, including items without their own anatomical field. Never type a target for these automatic rows.

The comparison samples each path about every 0.85 source pixel using the calibrated camera and visible depth. Projection alone cannot establish a buried feature. Each path needs at least 85% support and must also pass the peak error and continuous-gap limits. The distance scale uses the local transverse span with the source floor and a half-pixel diagonal for rasterization. Review `local_span_px`, `peak_miss_px`, `hard_limit`, `max_missed_run`, `verified_samples` and `awaiting_assembly`. A deferred interior sample needs physical surface support. Recheck it with occluders at 10 or, for painted edges, the colored render at 12.

Trace both visible sides of arms, hands, legs and feet along their length. The tool pairs repeated cuts across the part and checks width, center, isolated peaks, consecutive deviations and uniform widening or narrowing. Inspect the whole exposed span of each item even on a shared mesh. On sufficiently long and broad visible parts, fewer than three cuts or a spread under 20% of the visible length fails. Aim for the entire visible extent. A single good landmark cannot certify a limb. Check facial details on their own surfaces and compare their full extent at the head stage.

## 7.0. Blockout

Save one simple complete rough figure. Bind the visible placeholders in a JSON file. Each selector is an exact object name or `Object@VertexGroup` with weight above 0.5. Give each anatomical region distinct named groups on a continuous object. Supply `units` for all major volumes including a hair shell and each garment. Leave fringe, back locks, detail and props for later. Use the following format, extending it to the full scope.

```json
{
  "units":{"faceBase":["Head","Neck"],"torso":["Torso"]},
  "blocks":{"skull":"Head@Skull","jaw":"Head@Jaw","neck":"Neck","shoulders":"Torso@Shoulders"},
  "measure":{"faceBase.height":"Head","faceBase.jaw":"Head@Jaw","faceBase.chin_tip":"Head@ChinTip",
             "faceBase.neck_length":{"a":{"on":"Neck","pick":"top"},"b":{"on":"Neck","pick":"bottom"}}}
}
```

Human `blocks` must cover skull, jaw, neck, shoulders, ribcage, waist, pelvis, upper_arm, forearm, hand, thigh, calf and foot when present. Supply a selector or a list per block. Where two units have one role, qualify the keys, e.g. `leftArm.forearm`. Each block needs distinct vertices. If units share one skin, assign separate vertex groups that together cover that skin. Each measurement selects vertices within the named region. For dimensions specify the measured region in `measure`. Width and height use projected extrema. A row slices actual edges. A level uses the center of a narrow landmark group. For length, slope and clearance specify both endpoints with `pick` set to `left right top bottom center` or a zero-based vertex index within that selector. Bind the chin and jaw separately from the neck.

The tool takes arm, hand, thigh, knee and calf widths where the measured line cuts the projected surface. Only the connected interval containing the measured midpoint counts. A separate limb across empty space cannot enlarge the section. Object bounds for the primary dimensions of a rigid body or nonhuman head take precedence over a chosen subset. Check the full arm and hand paths on both sides even when a single unit contains both limbs. The same cross-section test covers visible mesh items under `body`. On resolved long spans the report includes a local width check over seven consecutive cuts with the typical ink offset removed. Review the signed width bias, position, measured span and number of cuts. A single section at the wrist cannot certify an entire arm.

For each separate eye, iris, pupil, eyelash, eyebrow or mouth use the exact carrier in `items.md`. On a continuous head bind distinct vertex groups in the binding file, for example `"items":{"Left eye":"Head@Eye.L","Right eye":"Head@Eye.R"}`. A whole skull reused as an eye or a group reused under two labels fails. For a real painted feature use `paint`, trace it, assign the material to its unit and check the rendered color edges. Keep local measurement anchors on the receiving mesh. For a painted mouth give `-> texture` and bind width and level to vertices near the lip ends and row. At step 12 inspect `visible_color` for the actual stroke length and endpoints in source pixels. The head bounds cannot measure a painted mark. Nearby ink may merge with a tiny feature, so inspect the local contrast and full-size crop too. Closed, sufficiently resolved pupil meshes also have a two-sided diameter check. Examine both eyes even when the source resolution prevents a reliable diameter estimate.

```powershell
& $B @launch "$P/rough-01.blend" --python "$S/stage_check.py" -- --study $D --stage blockout --bindings "$P/rough-01.json" --out "$P/rough-fit-01"
```

Inspect `report.json`, the matched views and rotations. Show the blockout. Repair outliers before details. After three attempts without improvement, revisit scale, reference, camera and construction and supply the diagnosis via `--diagnosis`. A diagnosis never waives a failed dimension.

## One part at a time

1. Reopen original close-ups, the relevant teaching images, named outlines and board. Run `python -X utf8 "$S/steps.py" $D --begin faceBase` with the actual unit id.
2. Build only this new unit and keep previously accepted geometry. Keep the rough scene separate. For the bundled toolkit use `Figure(looks, Drawing(trace_file), stage=unit, bindings=bindings_path)`. The rough stage is `blockout`. Other Blender modeling methods use the very same saved-file checks.
3. For a human head first run `head_check.py --study STUDY --head Head --out NEW` on the bald file. For external heads supply `--levels CHIN,MOUTH,NOSE,EYE,BROW` in Blender heights. Inspect the three angles, show the result and answer `Bald head`. For a nonhuman describe the actual skull, eye supports, jaw and connection in `Structure / anatomy`. Both require measured identity and `Identity / likeness`. Check jaw cuts from 10% above the chin toward the eye and check the tip height separately. Use `--explain "NUMBER=reference-specific reason"` per numbered stylization only. Fix drawing deviations.
4. Reopen the saved file. Use `stage_check.py` as above, replacing `blockout` with the active id and using its current bindings. Include earlier units in `units`. Map each item to the actual object in `items.md`. Check the specific unit's overlay, rotations, dimensions and errors. Show head and hair mass at their own checks. Repeat from `--begin` after editing a unit. Reuse accepted evidence only for unchanged inputs.
5. Run the same command with `--stage layers` on the complete model. Inspect and show the neutral HIGH base, dressed figure and every isolated layer, shoe and prop. Resolve penetration and visibility errors. For hidden anatomy report the basis and limitations of the fit.

For intentional openings, attachments or lining, read `contacts` in the failed layer run's `report.json`. Inspect the reported pair, location, faces and surrounding images. First fix any exposed skin, clipping or unplanned overlap. Only for a verified joint append a record to `plan.json` under `joins` with `outer`, `inner`, the exact `contact` signature, `kind` (`opening`, `attachment`, `lining`) and a location-specific `why` of at least six distinct words. Recheck layers. A moved crossing or stale record blocks the check. Do not copy a decision across pairs. Each accepted joint appears in the handover. The tool can reproduce the crossing, while the reviewer must judge whether it belongs there. A joint exception never permits visibility through a layer declared opaque and covering that item.

## 11–13. Compare the assembled model

```powershell
& $B @launch "$P/dressed.blend" --python "$S/outline_check.py" -- --study $D --out "$P/outline-01"
& $B @launch "$P/painted.blend" --python "$S/stage_check.py" -- --study $D --stage colors --bindings "$P/dressed.json" --out "$P/color-01"
& $B @launch "$P/painted.blend" --python "$S/part_check.py" -- --study $D --out "$P/look-01"
& $B @launch "$P/painted.blend" --python "$S/deliver.py" -- --study $D --out "$P/delivery-01" --save "$P/character-HIGH.blend"
```

Stop between commands. At 11 inspect and show the model and reference outlines without a source image beneath the face. Apply materials before 12. For genuinely flat source colors use `--flat "observed reason"` at colors, `--flat` at comparison and `--explain "colors=observed reason"` at delivery. Compare the exact colored revision. Fill every `Look` line including pink frames and wire flow. Cite `checked <key>` followed by the observed likeness for each identity item. Choose its own passing dimensional or trace key. Every traced path in every visible view for the item must also pass. For a truly hidden item use `hidden` followed by its occluder, evidence and fit. Never claim a hidden surface was measured.

At 12 inspect `contacts.turned_color` in the stage report. The tool samples the front, side and back interiors per object and checks 45°, 135°, 225°, 270° and 315° for unexpected regions. It reports the angle, object, bounding box and pixel count. Inspect the inner legs, sleeves, jaw, ears and back of the neck at full size. Small or concealed surfaces, existing colors in the wrong place, lighting and intentional markings visible only from a new angle require judgment. Resolve any flagged region before delivery. For each `stains, gaps and the rest` line give `clear` followed by a distinct observation of at least four words if clear. Otherwise describe the actual difference and fix or document it. A bare `same` leaves that check open.

At 11 inspect the median, 95th percentile, largest gap and nonzero edge sample count. At 13 check both extra and missing marks. A thin ink seam can be supported when both neighboring colors agree on the appropriate sides. Inspect two-pixel design bands and three-color junctions such as knots. Check both the source inventory and the final image for very small marks. A stroke through a flat field needs visible stroke evidence. Check light reflections as well as dark marks. A color boundary inside a garment can share an edge with a print only if that print is traced, rendered on the same part and has directional contrast. The exterior still requires geometry. Compare the source close-ups against the actual carrier list, including tiny details that change only a few pixels. The absence of a pink frame cannot prove that an unlisted detail exists.

A pink frame touching the head or face requires correction or a [verified user decision](#decisions). Record the actual reply under Reviews, Bald head or Outline. End the relevant Look line with `-> stays: user: exact words` naming this frame's code. Elsewhere the same rule applies except for a measured source conflict. Use `-> stays: conflict KEY_A KEY_B` and a local explanation. Cite measured rows for the same quantity and item in comparable orthographic views. Their calibrated limits must disagree at this location. For paired regions resolve both sides. Improvement alone, typed pixel claims, a generic reason and the original task cannot settle frames. Show the final matched images and wires.

## Mesh policy

| Target | Editable surface and handoff |
| --- | --- |
| HIGH | Editable subdivision cage. Quads only, no radial fan or pole of eight or more edges. Check curvature and deformation loops. The default. |
| LOW | Deforming cage. Clean loops, no n-gons. Only named, justified triangle faces outside moving folds. Set `direct_low_request` to the user's words for a direct LOW job. |
| GAME | Separate triangulated copy at step 20. Count the evaluated result, compare UVs, normals, rig and movement. Preserve the editable master. |

Set `rules` according to the brief. `quad_only:true` forbids triangle exceptions on the editable master. `triangles` maps exact mesh names to `{"faces":[3,4],"why":"rigid underside clear of bending loops"}` with zero-based face ids. `budget` is the total LOW or GAME triangle cap. `joined` is a list of connected mesh names. `integral_eyes` takes `{"mesh":"Head","groups":["Lid.L","Lid.R"]}`. Verify placement and loops visually too. `keep_mesh`, `keep_uv`, `keep_rig` and `keep_morphs` each take `{"source":"original.blend","sha256":"...","objects":["Body"]}`. `reference` takes `file`, `sha256` and `observed` for the actual construction reference.

## Finish and reopen

For a new study use `requested` as a sorted array of requested step numbers 14–21. A LOW master includes 16. List all exports as actual file paths. The delivered HIGH initializes `finish.json` beside `items.md`. Keep its scope equal to the plan. If a new accepted revision replaces the source, set `source` to the new approved absolute file. Never overwrite the old asset. For HIGH alone with no exports, inspect all `review-*.png` copies in the delivery directory for 22. Embed the clean images and wireframes, fill `Runs` and `Reviews` for the delivery folder and record the response. Step 23 checks the independent saved-file reopen report.

For a user-supplied existing model only, work in a separate project and run `python -X utf8 "$S/steps.py" $P --finish`. In `finish.json` give the exact `asked`, `source`, `source_provenance` (who supplied the existing file and what finishing they requested), `profile`, `basis`, mesh policy, requested steps and exports. Keep a new build attached to its own study. A successful separate finishing check reports `scope: finish_only`, `full_character_verified: false` and unverified steps 1–13.

Run each applicable step in order in a fresh process. Use `--study $D` instead of `--project $P` for a new study.

```powershell
& $B @launch "$P/source.blend" --python "$S/finish_check.py" -- --project $P --step 14 --out "$P/budget-01"
```

Use string step keys in `evidence` and `reviews`. Each review takes `observed` and `codes` mapping every image filename to its actual code. At 22 include `shown` after embedding the pictures. A step’s `collection` and the source’s `source_collection` are allowed only when the selection covers every renderable mesh. Make all these meshes visible to the audit layer. In a separate saved audit copy realize collection instances, convert visible curves, hair, text and other render geometry to meshes, and apply Geometry Nodes and particles. Match camera visibility and subdivision levels. Preserve the editable original. If conversion would lose required behavior, report the named blocker and keep the check open. Hide unrelated objects in both the viewport and the render. Inspect the names and counts in `coverage`, `source_coverage` and the reopened records. Use a clean character scene with unrelated material outside the render. A diagnostic subset cannot certify a delivery.

| Step | Evidence and checks |
| --- | --- |
| 14 | On the source, distribute `parts` by object name and integer triangle budget. A zero allocation is allowed only for an object mapped in `evidence["15"].texture_receivers`. |
| 15–16 | Separate LOW master and cage. Check loops, silhouettes, face and hands against HIGH. Inspect `reference-candidate-*.png` at fixed front, side and back cameras. The two-way distance test uses each object's shorter principal surface span, bounded below by 1/256 of overall span. Its 95th percentile must be within 3% and its largest sampled distance within 6% of that local span. Inspect thin pieces separately. |
| 17 | Give `frames` for neutral, middle and extreme. Require distinct evaluated deformations and inspect close-ups. |
| 18 | Inspect corner normals, shading and seams, including hard edges. |
| 19 | Check all UVs. Optional material regex `domains` and an explicit `shared_uv` reason for deliberate stacking. |
| 20 | Preserve the master. Check a separate fully split copy. |
| 21 | Check actual image maps. Supply `bake` as the undilated hit-mask path for a bake. |
| 22 | Compare delivery, wireframes and approved exceptions with the source. Review registered renders and difference maps again, including color where applicable. For solid geometry checks the tool temporarily excludes recognized inverted ink outlines. Actual reversed faces still fail. |
| 23 | Use the exact step 22 file. Reopen it and reimport each declared export into a clean scene. Compare geometry, size and the attributes each format supports. For STL verify geometry only. For supported rich formats compare materials, maps, UVs, skeleton and morph counts as applicable. Flag unsupported formats. |

For LOW detail transfers, map **exact HIGH object names** to textured LOW receiver meshes in `finish.json`. Keep all source objects in the step 14 budget. A shallow lip or brow can share the head UV map. For example, add `"15":{"texture_receivers":{"Lip line":"Head","Brow.L":"Head","Brow.R":"Head"}}` inside `evidence`. Keep existing entries such as `collection`. At 15, 16 and 22 the tool checks surface distance, actual visible footprint, receiver coverage and local color against the HIGH. Inspect `audit.texture_receivers`. A blank, missing, deeply displaced or unobservable transfer fails. Keep silhouette, motion and contact geometry. At 22 review all eight views. At 23 each mapped export must reproduce the painted appearance. An STL cannot carry these marks.

For animated FBX, record the source action range and the export options. Import with the defaults first and compare the action range before checking each pose from step 17. With Blender 5.2.2 the test animation at 1–25 returned at 1–25 with default export and import. Setting `anim_offset=0.0` there shifted it to 0–24. With both All Actions and NLA Strips disabled at export, default import returned 2–26. Only for that observed one-frame delay did `anim_offset=0.0` restore 1–25. Check that an action was actually imported. Report missing motion, any correction and any remaining discrepancy. Geometry and bone counts alone cannot verify timing.

Finish with `python -X utf8 "$S/steps.py" $D --check` or `python -X utf8 "$S/steps.py" $P --finish --check`. Both hosts require success. The Claude Stop reminder is supplementary. It considers only the latest active character command in this turn. Mark disposable test projects with a `.character-test` file at their root. Never mark a real build. No global Codex setting is required or changed.

## Migration

A v3 or v4 study opens as read-only history. It receives no v5 pass. Preserve the old project. For a full rebuild copy only original inputs into a fresh directory, rerun the study, transfer observations after checking them again, and use new codes. Keep old invented or unsnapped curves as construction hints only. For a local repair of an existing mesh follow [diagnose a revision](../SKILL.md#diagnose-a-revision).

For v5 keep the study and accepted evidence. An active revision invalidates that unit. Geometry changes invalidate its direct contact checks and the affected assembly. A horizontal change to an inline `sheet.axis_x` keeps the original pixel traces. Refresh the rough projections and affected unit views. Reuse unchanged view panels only if their earlier review and geometry are still valid. A new source image, crop, mask or scale requires a fresh study. Changing tools, topology, UV inputs or the actual final files invalidates the corresponding later checks. Preserve the old evidence until the replacement has passed. A punctuation-only brief edit does not discard contours or geometry. An added export changes the finish scope. Update the matching export list in `finish.json`. A moved visibility pin or edited seam requires rechecking the assembled model from step 10. A changed source path or feature mapping can require a new board. Preserve the preceding record and create new output directories.

Valid wording changes to an unknown or inferred row, a lighting note or a join keep the geometric results. Reasons are still checked. Changing a measured anchor, contact signature or actual region owner reopens the corresponding checks. A saved handover records what was reviewed at the time of export. Generate the next handover from the current wording.
