# Read the picture and outline every item

Phases 1 and 2 of the [skill](../SKILL.md) for a character drawn from the front and from the side without perspective. At the end you hold four things: a list of items, the lines of every item over the original picture, the numbers of every shape, and the curves of the face. The tools that build and compare open once all four exist.

```bash
run() { blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python "$SKILL/scripts/$1.py" -- "${@:2}"; }
run study_sheet --views "$PWD/views.json" --height 1.6 --out "$PWD/study"
run measure_sheet --study "$PWD/study" --view front --rows 180:300:4 --split 0.12 --out "$PWD/rows-head"
run trace_sheet --study "$PWD/study" --curves "$PWD/face.json" --out "$PWD/face-01"
python3 "$SKILL/scripts/steps.py" study
```

`SKILL` is the skill's directory. If `blender` or `python3` is not found, see [Run the tools](tools.md#run-the-tools). Each command takes seconds and writes a new directory, so number the attempts. Give Blender absolute paths and work outside `/tmp`: a sandboxed Blender, such as the Flatpak, starts in its own folder and has a `/tmp` of its own. The last command prints which steps are done and the exact command for the next one, and so does the end of every tool. The [doll](doll/), a bare test figure, holds a finished `views.json` and `curves.json` to copy the format from. Its height is 1. It draws every item by hand to show each kind of curve, which a character does not need. Its [items.md](doll/items.md) is a finished list.

**Coordinates.** Positions are `[across, z]` in Blender units. Across is X in a front or back view and Y in a side view. The character faces negative Y, its left side lies at positive X and the ground at Z 0. A number read here goes into the character script as it is.

## Two pictures worth asking for

A sheet hides the trunk under clothes and the skull under hair. An image generator, yours or the user's, draws both from the sheet in a few minutes, and what it draws can be measured. Ask for them before the first number is read:

1. **The bare figure.** An edit of the sheet on the same canvas, with the same views, pose, height and hand and foot positions: a neutral mannequin, bald, in a plain fitted top and plain shorts, barefoot, in flat colors with outlines.
2. **The bald head.** Front, 45 degrees and side next to each other at one scale, with eyes, nose tip, mouth, chin and crown on the same horizontal lines, orthographic, both ears showing.

Check each against the sheet before you use it: chin, wrist, knee and sole within 4 pixels, the eyes as far apart as on the sheet. Have it redrawn up to twice. A view that sits sideways as a whole is usable with an `axis_x` of its own.

- Give each its own folder with its own `views.json`, study it there and print its rows with `measure_sheet.py`. Put the 45 degree head into the `views.json` of the character as well, as an `other` view with `turn`, `eye` and `chin`.
- **The sheet wins wherever it shows something.** These pictures count only for what it hides, and what you take from them is marked inferred. The hidden body stays a few pixels inside the clothes.
- **Read depth in pairs.** A corner of the eye, an end of the brow, a corner of the mouth or the front of the ear appears in the front and in the side view of the bald head. The front view gives its place across, the side view its depth. Those pairs carry the front of the face.
- **Take depth from the side view, not from a generated normal map.** Such a map has the look and lacks the slopes. One that looked flawless was solved back into depth: the outer corner of the eye came out 2 to 5 pixels behind the middle of the face, where the side view showed 22.

Without a generator, [average proportions](proportions.md) fill the same gaps.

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
| `check_only` | True for a view that repeats another direction, such as the back |
| `perspective` | True for a posed or perspective picture, whose outline no orthographic view can match. Nothing is measured there, so the study refuses it for views that share one scale |
| `turn` | Only with `perspective`: the degrees round the character from which the picture shows it, 0 for the front and 45 for its front left. The model later stands beside it from that side |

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

Name each item as you will want to compare it: at the end every line comes back beside a picture of that part on your model. An item seen again under another heading needs no second line. A picture that only repeats items takes `- nothing new`. The list stays when you study the sheet again, and only new close-ups are added to it.

## Read the rows as text

This step makes the first build land close, and `Figure` opens once the rows cover the height of the figure in front and from the side. `measure_sheet.py` prints where each row changes color, for example hair, skin, hair, with both edges and the color of every run.

| Area | Use |
| --- | --- |
| Head | `--rows FIRST:LAST:4 --split 0.12` in the front and in the side view |
| Torso | A step of 5 pixels |
| Legs | A step of 8 pixels |
| Outstretched arm | `--columns FIRST:LAST:6` |
| Slanted limb | `--along X0 Y0 X1 Y1 STEP`, square to its direction |
| Color of an item | The run color on a plain spot, away from ink and shadow |

`--trace NAME AT` follows one run through all rows and prints it as a table. The table of the front view and the table of the side view go into `loft` as they are, which is the fastest way to a torso, a skirt or a trouser leg.

For the other parts write a short table from the rows. Each line is one section: height, half width from the front view, front edge and back edge from the side view. Six to twelve sections carry a torso, a sleeve or a skirt. Put them where the outline bends.

## Find the lines of every item

![Lines of every item, curves of the face](pictures/05-lines.jpg)

In A and B the outer contour is red, every inner line blue. C and D are the curves of the face as you type them, each lying in the middle of its ink stroke or on the border of its color.

Open `outline-<view>.png`. The study drew the outer contour in red and every inner line in blue over the picture. Go through your list in one order: **outer contour, face, hair, body, clothes, accessories**, and find each item in it. These lines are what the overlay lays over the model later, so nothing has to be drawn twice.

- **A line is broken or missing**, such as a brow under the fringe or black trim on black cloth. Read its points off the close-up, whose grid is in Blender units, and write them beside the item on your list.
- **Lines without an item** are folds, shadows, prints or something you forgot. Look and decide.
- **Hair locks, badges and trim** need no curve here. Their edges are typed into the character script as `[across, z]` points when the part is built.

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
| `snap` | What the curve sits on: `ink` the middle of a dark line, `edge` the border between two colors, `light` the middle of a light line, `outline` the outer contour between the first and last point, `none` your points as given. Open curves default to `ink`, closed ones to `edge` |
| `sharp` | Degrees from which a bend is a corner. Corners are found without it |
| `mirror` | True to draw `<name> mirrored` on the other half of a front or back view |

- **Space the points by the bend.** A nose tip or an eye corner needs one every few pixels, a cheek three in all.
- **Read small shapes off a close-up.** For the iris, pupil, glints and lid folds use `--close VIEW,A0,A1,Z0,Z1`, place the points from its grid and set `"snap": "none"`. Do the same for covered lines and where two ink lines run less than 3 pixels apart, because a curve can jump to its neighbor.

Open the pictures and a `--close` of both eyes and the mouth. The curves count once the codes of that run stand under `## Runs` in `items.md`, as in `- face-02: K7PTX C3RNH LMY9F`. Correct a curve that rounds off a corner or runs on the wrong side of a stroke. `look at NAME` in the output means that part of the curve sits on no line, which is right for a covered one. One round is enough: what is still off shows on the bald head.

The same file format takes any other curve you want to check on the picture before you build it, such as a crest or a lapel. `Drawing.line(view, name)` hands it to the script.

## When two views disagree

- **Everything is off by the same amount in one direction.** The frame is wrong. Correct `axis_x`, `top_y` or `ground_y`.
- **The trunk is off one way and the legs the other.** The artist drew them on two axes. Keep the first side view as the truth, set the axis of the other between the two and tell the user.
- **One feature differs at one height.** Ask first whether there are two layers, such as a tight band under a gathered skirt. Outline both.
- **The arms or a strap sit differently in the front and back views.** Model the front and side poses. Use the back for what only the back shows: nape, back seam, back of the shoes.
- **The artist was inconsistent.** Let the front decide the shape, meet the side halfway, and tell the user.
