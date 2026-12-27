# Read the picture and outline every item

Use [workflow](workflow.md) for steps 1 to 6, including the commands, dependencies, mandatory seven trace groups, form fields and numbered measurement board. This guide explains how to read the drawing and choose the anchors. Preserve originals, draw and inspect the combined contours, show them to the user, then check the board before the rough mesh.

**Coordinates.** Positions are `[across, z]` in Blender units. Across is X in a front or back view and Y in a side view. The character faces negative Y, its left side lies at positive X and the ground at Z 0. A number read here goes into the character script as it is.

## Evidence behind occlusion

Start with the supplied originals. A performer or character seen from another angle may reveal the anatomy behind a garment or the skull beneath hair. Use measured front and side anchors for the corner of an eye, brow or lip and for the ear root. Separate perspective from orthographic projections. Never use a generated normal map as a depth measurement.

Treat generated guides and [average proportions](proportions.md) only as possible explanations for a hidden form. Identify the basis of each inference. Keep auxiliary files under `view: other` and visibly distinguish the inferred regions on review. Where the original shows a mark, use its actual pixels, including the chin tip, eye opening and jaw.

## Set the frame

`views.json` lists one entry per figure on the sheet.

```json
[
  {"name": "front", "view": "front", "image": "sheet.png", "crop": [0, 40, 726, 1056],
   "sheet": {"axis_x": 361, "top_y": 153, "ground_y": 1044,
             "landmarks": {"Chin": [361, 291], "Cuff": [120, 342], "Hem": [361, 664]}}},
  {"name": "concept", "view": "other", "image": "concept.png", "crop": [1215, 5, 1510, 260],
   "turn": 20, "eye": [1341, 146], "chin": [1372, 225]}
]
```

| Key | Meaning |
| --- | --- |
| `view` | The side the camera looks from: `front`, `back`, `side_pos_x` with the nose pointing to screen left, or `side_neg_x` |
| `sheet` | Pixel frame. `axis_x` is the center line, `top_y` the top of the hair, `ground_y` the sole of the standing foot. `landmarks` name the same spots in the front and side views |
| `crop` | Pixels `[x0, y0, x1, y1]` that hold this figure |
| `ignore` | Boxes to leave out, such as a label or a neighbor's hand |
| `solid` | Boxes inside the figure that share the background color, such as a white shirt |
| `gaps` | Pixels `[x, y]` of background that the figure closes in, such as between the legs, inside a handle or under a bent arm |
| `shadow` | The soft shadow on the floor is left out by itself. False keeps it, for pale shoes drawn without an outline |
| `guide_rows` | Rows `[first, last]` of a rule line printed across the figure |
| `tolerance`, `mask` | Color distance from the background, 0.07 by default, or a white-on-black mask for a busy one |
| `check_only` | True only for a repeat of a measured axis. It contributes comparison evidence without demanding another full measurement set. Still trace its visible features. Resolve contradictory outer boundaries at [step 2](workflow.md#decisions). |
| `perspective`, `camera` | Set true and name a calibrated perspective camera in the saved .blend. Use the original full frame and crop after projection. |
| `turn` | Descriptive viewing angle in degrees. Fit the actual camera before measuring. |

**Every other picture you were given** goes in as `"view": "other"`: the concept, a pose, a face at an angle, one entry per figure or face with its own `crop`. The study enlarges it for the list. A face at an angle also takes `turn`, the degrees round the character from 0 to 360: 45 shows its front left with the nose pointing to screen left, 315 its front right. [Measure it](proportions.md#the-angle-of-a-drawn-face) by the distance between the eyes, also when the artist wrote an angle beside the face. With `eye`, the pixel between the two eyes, and `chin`, the pixel at the tip of the chin, the outline of your head is later drawn over that picture, tilted as it is drawn. When the sheet is the only picture, say so with `--only-sheet`.

The study stops at a large drawing on the sheet that no entry holds, such as a fourth view or a weapon drawn apart. It also names the pictures in the same folder that no entry names, and the user is told of those at the handover.

Read `axis_x` from three features on the midline, such as nose tip, chin and collar point. In a back view take the middle between the outer edges of the two legs at several heights, in a side view the ankle. Estimated by eye, a back view came out 2.5 pixels off and a second side view 6. Give the front and side at least three shared landmarks, one of them named `Chin`.

`study_sheet.py` stops when the views disagree on a landmark, the top of the figure or the center line, and prints the correction, because every later number inherits this frame. It also stops at an area that the figure closes in and that has the color of the background, because a gap and a white shirt look the same to it. Look at the sheet there, then add the pixel to `gaps` or a box to `solid`. The red line in each `outline-<view>.png` has to run round the whole figure and follow the gaps between arms, body and legs. Where it cuts through the figure, such as a pale shoe with a broken outline, add `solid`. Where it includes a label, add `ignore`.

## Look and list

![Close-ups with a ruler, rows read as numbers](pictures/03-study.jpg)

A is a close-up of the head under a grid. It comes in two halves because the plaits reach far out. B is the face from the side, enlarged further. In C every row of the front view is marked where the color changes, which is what [the rows](#read-the-rows-as-text) print as text.

The study writes `items.md` beside `views.json`. Fill in `## Task` first: the request in the user's own words, what you will hand over, and what must survive. Below it stands one heading per picture. Open every picture, in this order: head from the front, face, head from the side and back, torso, hips, legs, shoes, hands, then the back, and the `outline-` pictures with [the next steps](#find-the-lines-of-every-item). Cut your own where 4 to 7 times is not enough, for example an eye at 20 times.

A code of five characters stands somewhere in each picture, at another place every time. Look at the picture area by area and you come across it. Write it behind `code:`, then one line per item: its name, what it is attached to, what covers it, what lies under it. Look for second layers, linings, folds, seams, trim, laces, buckles, chains, soles and the inside of collars. The list is complete when nothing in the close-ups is missing from it.

Under `## Sheets` stand the [pictures of how it is done](pictures.md) that the tools ask for. Open each one in `study/how` and write its code behind its name: those of step 7 before the first part, those of steps 8 to 10 before the hair.

```markdown
## 03-body-front+left.png
code: JN73C
- Belt: around the waist, over the dress, observed
- Belt loop: on the dress, under the belt, observed on the left, inferred on the right
```

Use one unique item name throughout the project. Only a repeated detail crop can say `- nothing new`. Every outline requires a specific observation, saved paths and verified item ownership. Inspect all the new codes when the source changes.

## Read the rows as text

Use `--rows FIRST:LAST:1 --split 0.12` for every measured figure. At least 80% of its distinct rows must yield samples in each view. Supplement those with `--columns FIRST:LAST:1` for outstretched arms and `--along X0 Y0 X1 Y1 STEP` across slanted limbs. Read color on a plain spot away from ink and shadow. Preserve rows and inspect the coded images. Approval of the regional board and the full blockout still follows.

`--trace NAME AT` follows one run through all rows and prints it as a table. The table of the front view and the table of the side view go into `loft` as they are, which is the fastest way to a torso, a skirt or a trouser leg.

For the other parts write a short table from the rows. Each line is one section: height, half width from the front view, front edge and back edge from the side view. Six to twelve sections carry a torso, a sleeve or a skirt. Put them where the outline bends.

## Find the lines of every item

![Lines of every item, curves of the face](pictures/05-lines.jpg)

In A and B the outer contour is red, every inner line blue. C and D are the curves of the face as you type them, each lying in the middle of its ink stroke or on the border of its color.

Open `outline-<view>.png`. Red and blue detections are candidates. Explicitly map the silhouette, skull/jaw/neck, facial features, hair, body, individual layers and accessories, in that order. Fill `paths.json` with selected candidate ids and corrected hand paths. Inspect the separate group overlays and the combined image.

- Where a line is missing or broken, inspect it under the ruler and trace the visible segments. Document the occluder for invisible portions.
- Classify unmapped long marks as shading or print only after checking the enlargement. Add features the inventory missed.
- Hair locks, badges, fingers and trim each need their own trace wherever visible. Painted boundaries count too.

## Draw the curves of the face

The head function takes these curves by role, so draw them before the first build. Name them as you like.

| Role | View | Draw it |
| --- | --- | --- |
| `profile` | side | From the chin over lips and nose up to the hairline |
| `throat` | side | From the same chin point back under the jaw and down the front of the neck |
| `nape` | side | The back edge of the neck, where it shows |
| `jawline` | side | From under the chin along the jaw to the front of the ear lobe |
| `jaw` | front | From the center of the chin up along the cheek to the hair |
| `neck` | front | The outer edge of the neck |
| `eye`, `eye_side` | front, side | The closed opening between the lids |
| `brow`, `brow_side` | front, side | The closed shape of the brow. Leave `brow_side` out when hair covers one end of it |
| `mouth`, `mouth_side` | front, side | The line between the lips, corner to corner |
| `ear`, `ear_front` | side, front | The closed ear, and its outer edge from the front |

Draw one side of a symmetric face, the left side of the character at positive X. Where hair covers a line, such as an ear, the nape or the back of the jaw, take it from [`proportions.py`](proportions.md), which lays an average drawn head over the sheet and writes those lines as curves.

```json
{
  "front": {
    "Jaw": {"points": [[0.0, 0.7], [0.044, 0.728], [0.086, 0.806]]},
    "Eye": {"points": [[0.022, 0.824], [0.048, 0.84], [0.07, 0.828], [0.046, 0.81]], "closed": true}
  },
  "side": {"Profile": {"points": [[-0.088, 0.7], [-0.105, 0.739], [-0.127, 0.776], [-0.1165, 0.903]]}}
}
```

Place points within 2.5 pixels of the drawn line. `trace_sheet.py` pulls the curve onto it.

| Key | Meaning |
| --- | --- |
| `closed` | True for a shape that runs back to its first point. Leave the repeated point out |
| `snap` | Choose `ink` for a dark stroke, `edge` for a color boundary, `light` for a light stroke or `outline` for the exterior. `none` has no visible evidence and is rejected. |
| `sharp` | Degrees from which a bend is a corner. Corners are found without it |
| `mirror` | True to draw `<name> mirrored` on the other half of a front or back view |

- **Space the points by the bend.** A nose tip or an eye corner needs one every few pixels, a cheek three in all.
- **Read small shapes off a close-up.** Use `--close VIEW,A0,A1,Z0,Z1` for the iris, pupil, glints and lid folds. Use detected paths or snap to the actual visible ink, edge, light or outline. Zoom in and verify both neighbors when lines are close. Keep hidden construction guides separate from visible paths.

Open every group overlay and a `--close` of both eyes and the mouth. Verify the curve follows its own source mark. Fix rounded corners, displaced anchors, wrong assignments and missing coverage. Enter each code under `Runs` and the result under `Reviews`. Embed the combined picture in chat before 3D. Review the facial paths again under `Identity`.

Keep the combined `curves.json` for construction. Use [the regional board](workflow.md) before proceeding to the rough volumes.

## When two views disagree

- **Everything is off by the same amount in one direction.** The frame is wrong. Correct `axis_x`, `top_y` or `ground_y`.
- **The trunk is off one way and the legs the other.** The artist drew them on two axes. Keep the first side view as the truth, set the axis of the other between the two and tell the user.
- **One feature differs at one height.** Ask first whether there are two layers, such as a tight band under a gathered skirt. Outline both.
- **The arms or a strap sit differently in the front and back views.** Model the front and side poses. Use the back for what only the back shows: nape, back seam, back of the shoes.
- **The artist was inconsistent.** Let the front decide the shape, meet the side halfway, and tell the user.
