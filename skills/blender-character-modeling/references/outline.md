# Study and outline a sheet

Phases 1 and 2 of the [skill](../SKILL.md) for a character drawn from the front and from the side without perspective. The drawing gets a line round every item before any mesh exists. Those lines later shape the parts and judge them.

The [doll](doll/) is a finished example of every file below. Its pictures, `views.json`, `inventory.json`, `curves.json` and `parts.json` pass every command as they are, at `--height 1` and with the outlines traced into `drawing`. Copy the folder, run it once to see the results, then replace its content.

```bash
run() { blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python "$SKILL/scripts/$1.py" -- "${@:2}"; }
run study_sheet --views views.json --height 1.6 --out study
run measure_sheet --study study --view front --rows 180:300:4 --split 0.12 --out rows-head
run trace_sheet --study study --inventory inventory.json --curves curves.json --out drawing-01
```

`SKILL` is the skill's directory. Each command writes a new directory, so number the attempts and keep the earlier ones.

**Coordinates.** Positions are `[across, z]` in Blender units. Across is X in a front or back view and Y in a side view. The character faces negative Y, its left side lies at positive X and the ground at Z 0.

## Describe the views

`views.json` lists one entry per figure on the sheet.

```json
[
  {"name": "front", "view": "front", "image": "sheet.png", "crop": [0, 40, 726, 1056],
   "sheet": {"axis_x": 361, "top_y": 153, "ground_y": 1044,
             "landmarks": {"Chin": [361, 291], "Cuff": [120, 342], "Hem": [361, 664]}}}
]
```

| Key | Meaning |
| --- | --- |
| `view` | The side the camera looks from: `front`, `back`, `side_pos_x` with the nose pointing to screen left, or `side_neg_x` |
| `sheet` | Pixel frame. `axis_x` is the center line, `top_y` the top of the hair, `ground_y` the sole of the standing foot. `landmarks` name the same spots in the front and side views |
| `crop` | Pixels `[x0, y0, x1, y1]` that hold this figure |
| `ignore` | Boxes to leave out, such as a label or a neighbor's hand |
| `solid` | Boxes inside the figure that share the background color, such as a white shirt |
| `guide_rows` | Rows `[first, last]` of a rule line printed across the figure |
| `tolerance`, `mask` | Color distance from the background, 0.07 by default, or a white-on-black mask for a busy one |
| `check_only` | True for a view that repeats another direction, such as the back. It checks the model and needs no full outline |

Read `axis_x` from three features on the midline, such as nose tip, chin and collar point. In a side view take the ankle. Give the front and side at least three shared landmarks, one of them named `Chin`.

`study_sheet.py` stops when the views disagree on a landmark, on the top of the figure or on the center line, and prints the correction. Correct the frame in `views.json` and run it again. Every later measurement inherits this frame.

The study is good when the red line in each `outline-<view>.png` runs round the whole figure and follows the gaps between arms, body and legs. A red line that cuts through the figure asks for `solid`. One that includes a label asks for `ignore`.

## Look, measure, list

Open **every** close-up the study lists. They show the head, the face and each band of the body enlarged under a grid of Blender units. Note each thing you see, how it is attached and what covers it. Look for second layers, linings, folds, seams, trim, laces, buckles, chains, soles and the inside of collars.

Read positions as text before you draw. `measure_sheet.py --rows FIRST:LAST:STEP --split 0.12` prints where each row changes color, for example hair, skin, hair, with both edges and the color of every run. Use a step of 4 pixels on the head and 8 on the body, `--columns` for an outstretched arm, `--along X0 Y0 X1 Y1 STEP` across a slanted limb and `--grid STEP` for a picture. A number read here goes straight into a curve or a part.

`inventory.json` then lists every item in five groups. Later groups cover earlier ones.

```json
{
  "face": [
    {"name": "Skull", "outlines": {"front": ["Jaw", "Neck"], "side": ["Profile", "Throat", "Jawline"]}, "color_at": ["front", 0.0, 0.80]},
    {"name": "Eye white", "outlines": {"front": ["Eye"], "side": ["Eye"]}, "color_at": ["front", 0.0305, 0.823]},
    {"name": "Iris", "outlines": {"front": ["Iris"]}, "on": "Eye white", "color_at": ["front", 0.0385, 0.825]}
  ],
  "hair": [], "body": [], "clothes": [], "accessories": [],
  "absent": {"accessories": "the design carries none"}
}
```

| Key | Meaning |
| --- | --- |
| `outlines` | The curves that surround the item, by view. An item seen from one direction needs a second one, `on` or `assumed` |
| `on` | The earlier item it lies on |
| `assumed` | Why no view shows it and where its shape comes from |
| `painted` | True for a flat marking. It is outlined and colored, and becomes texture instead of a part |
| `color_at` | `[view, across, z]` on its plain color, away from ink and shadow |

The face needs items named after the skull, eye, iris, lash, brow, nose, mouth and ear, the hair group one named after the hair, the body one named after the hand. Put a feature or group the design lacks under `absent` with the reason.

## Draw the outlines

Draw in one order: **outer contour, face, hair, body, clothes, accessories**. The study supplies the outer contour. `trace_sheet.py` rejects curves of a later group while an earlier one is incomplete, so run it after each group.

```json
{
  "front": {
    "Jaw": {"points": [[0.0, 0.7], [0.044, 0.728], [0.086, 0.806]], "mirror": true},
    "Eye": {"points": [[0.022, 0.824], [0.048, 0.84], [0.07, 0.828], [0.046, 0.81]], "closed": true, "mirror": true}
  },
  "side": {"Profile": {"points": [[-0.088, 0.7], [-0.105, 0.739], [-0.127, 0.776], [-0.1165, 0.903]]}}
}
```

Place rough points within 2.5 pixels of the drawn line. The command pulls the curve onto it.

| Key | Meaning |
| --- | --- |
| `closed` | True for a shape that runs back to its first point. Leave the repeated point out |
| `snap` | What the curve sits on: `ink` the middle of a dark line, `edge` the border between two colors, `light` the middle of a light line, `outline` the outer contour between the first and last point, `none` your points as given. Open curves default to `ink`, closed ones to `edge` |
| `sharp` | Degrees from which a bend is a corner. Corners are found without it |
| `mirror` | True to draw `<name> mirrored` on the other half of a front or back view |

- **Outline what the view shows.** Leave a hidden end out. The parts file carries it as a guide or an extension. A line that has to stay whole, such as the side of a dress behind an arm, runs on evenly between the two places where it shows.
- **Follow the picture on both halves.** Use `mirror` where the two halves match. Give an uneven fringe or a one-sided pocket its own curves.
- **Space the points by the bend.** Three points fix a straight edge. A nose tip or an eye corner needs one every few pixels.
- **Read small shapes off a close-up.** For the iris, pupil, glints and lid folds use `--close VIEW,A0,A1,Z0,Z1,STEP`, place the points from its grid and set `"snap": "none"`. Do the same where two ink lines run less than 3 pixels apart, because a curve can jump to its neighbor.
- **Draw a lock, ribbon or strap as two edges** from root to tip, in the same direction and without crossing. When both a front and a side view show it, draw both edges in both views.
- **Draw a thin line once.** A lid fold, seam or lip line is one open curve.

The head part reads these curves. Name them freely and assign them later.

| Line | View | Draw it |
| --- | --- | --- |
| `profile` | side | From the chin over lips and nose up to the hairline |
| `throat` | side | From the same chin point back under the jaw and down the front of the neck |
| `nape` | side | The back edge of the neck, where it shows |
| `jawline` | side | From under the chin along the jaw to the ear lobe |
| `jaw` | front | From the center of the chin up along the cheek to the hair |
| `neck` | front | The outer edge of the neck |
| `eye`, `eye_side` | front, side | The closed opening between the lids |
| `brow`, `brow_side` | front, side | The closed shape of the brow |
| `mouth`, `mouth_side` | front, side | The line between the lips, corner to corner |
| `ear`, `ear_front` | side, front | The closed ear, and its outer edge from the front |

## Finish the drawing

The command answers in this order. Settle the first complaint, then run it again.

1. **Missing outlines.** Draw the group it names.
2. **`leaves the drawing`.** Less than 70% of the curve sits on a line. Move its points, or check whether the feature is really there.
3. **Lines between two colors that no curve follows.** At most 15% may remain in a view without `check_only`. The list gives the longest ones with their colors and places. Each belongs to an item that is missing from the inventory or to a flat marking that should be `painted`.

Then look at the result yourself. The command finds a curve on *some* line and cannot tell whether it is the right one. Open each `<view>.png`, and take a `--close` picture of both eyes, the mouth, an ear, a hand, the hairline and every accessory. Correct each curve that rounds off a corner, skips a lock or runs on the wrong side of a stroke.

The drawing is finished when the command says it is complete and every one of these pictures has been opened. Show them to the user.

## When two views disagree

- **Everything is off by the same amount in one direction.** The frame is wrong. Correct `axis_x`, `top_y` or `ground_y`.
- **One feature differs at one height.** Ask first whether there are two layers, such as a tight band under a gathered skirt. Outline both.
- **The arms or a strap sit differently in the front and back views.** Outline the front and side poses. Keep the back `check_only`.
- **The artist was inconsistent.** Keep both outlines. The front view decides the shape, and the parts file records the difference with its reason.
