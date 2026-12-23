# Read the picture and outline every item

Phases 1 and 2 of the [skill](../SKILL.md) for a character drawn from the front and from the side without perspective. At the end you hold three things: a list of items, the numbers of every shape, and a curve round every item on the original picture.

```bash
run() { blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python "$SKILL/scripts/$1.py" -- "${@:2}"; }
run study_sheet --views views.json --height 1.6 --out study
run measure_sheet --study study --view front --rows 180:300:4 --split 0.12 --out rows-head
run trace_sheet --study study --curves curves.json --out drawing-01
```

`SKILL` is the skill's directory. Each command writes a new directory, so number the attempts. The [doll](doll/) holds a finished `views.json` and `curves.json` to copy from. Its height is 1.

**Coordinates.** Positions are `[across, z]` in Blender units. Across is X in a front or back view and Y in a side view. The character faces negative Y, its left side lies at positive X and the ground at Z 0. A number read here goes into the character script as it is.

## Set the frame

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
| `check_only` | True for a view that repeats another direction, such as the back |

Read `axis_x` from three features on the midline, such as nose tip, chin and collar point. In a side view take the ankle. Give the front and side at least three shared landmarks, one of them named `Chin`.

`study_sheet.py` stops when the views disagree on a landmark, the top of the figure or the center line, and prints the correction, because every later number inherits this frame. The red line in each `outline-<view>.png` has to run round the whole figure and follow the gaps between arms, body and legs. Where it cuts through the figure, add `solid`. Where it includes a label, add `ignore`.

## Look and list

Open every close-up the study wrote, in this order: head from the front, face, head from the side and back, torso, hips, legs, shoes, hands, then the back. Cut your own where 4 to 7 times is not enough, for example an eye at 20 times.

For each item write one line: its name, what it is attached to, what covers it, what lies under it. Look for second layers, linings, folds, seams, trim, laces, buckles, chains, soles and the inside of collars. The list is complete when nothing in the close-ups is missing from it.

## Read the rows as text

This step makes the first build land close. `measure_sheet.py` prints where each row changes color, for example hair, skin, hair, with both edges and the color of every run.

| Area | Use |
| --- | --- |
| Head | `--rows FIRST:LAST:4 --split 0.12` in the front and in the side view |
| Torso | A step of 5 pixels |
| Legs | A step of 8 pixels |
| Outstretched arm | `--columns FIRST:LAST:6` |
| Slanted limb | `--along X0 Y0 X1 Y1 STEP`, square to its direction |
| Color of an item | The run color on a plain spot, away from ink and shadow |

From the rows write a short table per part. Each line is one section: height, half width from the front view, front edge and back edge from the side view. Six to twelve sections carry a torso, a sleeve or a skirt. Put them where the outline bends.

## Draw the outlines

Draw in one order: **outer contour, face, hair, body, clothes, accessories**. The study supplies the outer contour. Run `trace_sheet.py` after each group and look before you draw the next.

```json
{
  "front": {
    "Jaw": {"points": [[0.0, 0.7], [0.044, 0.728], [0.086, 0.806]], "mirror": true},
    "Eye": {"points": [[0.022, 0.824], [0.048, 0.84], [0.07, 0.828], [0.046, 0.81]], "closed": true, "mirror": true}
  },
  "side": {"Profile": {"points": [[-0.088, 0.7], [-0.105, 0.739], [-0.127, 0.776], [-0.1165, 0.903]]}}
}
```

Place points within 2.5 pixels of the drawn line. The command pulls the curve onto it.

| Key | Meaning |
| --- | --- |
| `closed` | True for a shape that runs back to its first point. Leave the repeated point out |
| `snap` | What the curve sits on: `ink` the middle of a dark line, `edge` the border between two colors, `light` the middle of a light line, `outline` the outer contour between the first and last point, `none` your points as given. Open curves default to `ink`, closed ones to `edge` |
| `sharp` | Degrees from which a bend is a corner. Corners are found without it |
| `mirror` | True to draw `<name> mirrored` on the other half of a front or back view |

- **Draw what the view shows**, on both halves. Use `mirror` where the halves match, and separate curves for an uneven fringe or a one-sided pocket.
- **Space the points by the bend.** Three points fix a straight edge. A nose tip or an eye corner needs one every few pixels.
- **Read small shapes off a close-up.** For the iris, pupil, glints and lid folds use `--close VIEW,A0,A1,Z0,Z1,STEP`, place the points from its grid and set `"snap": "none"`. Do the same where two ink lines run less than 3 pixels apart, because a curve can jump to its neighbor.
- **Draw a lock, ribbon or strap as two edges** from root to tip, in both views when both show it.
- **Draw a thin line once.** A lid fold, seam or lip line is one open curve.

The head function reads these curves by role. Name them as you like.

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

## Compare the curves with the picture

Open each `<view>.png` and take a `--close` picture of both eyes, the mouth, an ear, a hand, the hairline and every accessory. Correct each curve that rounds off a corner, skips a lock or runs on the wrong side of a stroke.

The command prints two hints. `look at NAME` means that part of the curve sits on no line. `no curve near` gives the longest color borders without a curve, which is how a forgotten item shows. Both only tell you where to look. A printed pattern or a shadow needs no curve.

The outlines are finished when every item on the list has its curve and you have compared each one at close range. Show the pictures to the user.

## When two views disagree

- **Everything is off by the same amount in one direction.** The frame is wrong. Correct `axis_x`, `top_y` or `ground_y`.
- **One feature differs at one height.** Ask first whether there are two layers, such as a tight band under a gathered skirt. Outline both.
- **The arms or a strap sit differently in the front and back views.** Model the front and side poses. Use the back for what only the back shows: nape, back seam, back of the shoes.
- **The artist was inconsistent.** Let the front decide the shape, meet the side halfway, and tell the user.
