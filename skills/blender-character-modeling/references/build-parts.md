# Sculpt the parts

Phase 3 of the [skill](../SKILL.md), once the items are listed, the rows are read and the [lines](outline.md) of every item are found. You write one Python script for this character. It holds the numbers you read, builds every part in a few seconds and saves a .blend.

## The character script

```python
import sys
sys.path.insert(0, SKILL + "/scripts")
from shape_kit import Drawing, Figure, ball, band, cloth, host, loft, plate, strip, tube

d = Drawing("face-01/curves.json")
f = Figure({"Skin": {"color": "#f6d7bd"}, "Dress": {"color": "#b8374a"}, "Trim": {"color": "#e0b44c"}}, d)

dress = f.add("Dress", tube([
    [0.28, 0.130, -0.110, 0.112], [0.40, 0.098, -0.082, 0.090], [0.50, 0.066, -0.050, 0.058], [0.63, 0.080, -0.048, 0.080],
], around=32, along=16, thickness=0.004), "Dress")
f.add("Badge", plate(host(dress), [[0.02, 0.56], [0.045, 0.575], [0.06, 0.55], [0.04, 0.53]], "front", thickness=0.003), "Trim")
f.save("build-01.blend")
```

```bash
blender --background --factory-startup --python-exit-code 1 --python "$PWD/character.py" -- "$PWD/build-01.blend"
on() { blender --background --disable-autoexec "$PWD/$1" --python-exit-code 1 --python "$SKILL/scripts/$2.py" -- "${@:3}"; }
on build-01.blend overlay --study "$PWD/study" --close front,-0.14,0.14,0.68,1.01 --close 45,-0.15,0.15,0.68,1.01 --out "$PWD/look-01"
on build-01.blend blender_review --exclude-modifier '^(Outline|Subdivision)$' --edge-flow --soundness --clay --wire --size 1024 --out "$PWD/mesh-01"
```

`Figure` takes the curves of the face as its second argument and finds the study through them. `Not yet` means that a step of [Read the picture](outline.md) is open. The message names it.

[cheongsam.py](cheongsam/cheongsam.py) is a complete script of this kind: a dressed character of 98 meshes in about 220 lines, with plaits, ribbons, trousers cut along a line, bracelets and platform shoes. It stops at the whole figure, before closures, folds and painted colors. Take its way of writing, not its numbers. Put each group of parts in its own function, and number every build. The [doll](doll/doll.py) calls each function once, in 70 lines, on a bare test figure.

`overlay.py` writes one picture per view with three panels: the reference, the model, and the lines of the picture over the model. `turned.png` shows the four three-quarter sides. `--close VIEW,A0,A1,Z0,Z1` enlarges an area under a grid in Blender units, so the gap between a line and the model is read off as the number to change. VIEW is a view of the sheet or degrees round the model: 45 is its front left. `--curves face-01/curves.json` shows your own curves in place of the lines found in the picture.

A code stands in each of these pictures. While you nudge single parts, look and go on. Once the file holds every part, open all pictures of one last run and write their codes under `## Runs` in `items.md`, as in `- look-09: K7PTX C3RNH LMY9F T4KXP`. A part counts as compared once it was in such a run.

## One part at a time

Open [its pictures](pictures.md) first and read the page beside them.

1. Type its numbers from the rows and the close-ups.
2. Build, then open the overlay in every view that shows the part and one turned close-up.
3. Where the line leaves the model, change that number by the gap you see. Do this once or twice.
4. Open its wireframe. Bad quads are red. Say in words what the loops follow at each opening, joint, border and tip, and compare with the [loop table](sculpt-and-deformation.md#close-and-join-a-quad-cage). Repair it once.
5. End the line of the item in `items.md` with the objects that carry it, such as `-> Belt, Belt loop`. An item painted into a texture ends with `-> texture`, one the user does not want with `-> left out: user: ` and their words. A part that no view shows, such as a sock inside a boot, takes `-> left out: ` and that reason.
6. Write what is left under `## Leftovers` in `items.md` with the part and the place, and start the next part.

Two or three builds per part, then go on. Group small parts and look at them together: all trim of a coat in one build, both shoes in one. With the rows of every part read and the head standing, you can also type all other parts before the next build and take the leftovers from its overlay. A run that worked this way had a dressed figure of 96 meshes six minutes after the curves of the face, and two rounds of corrections took seven more. Show the user the head check, then the overlay and the wireframe after the hair and for the whole figure, and keep building while they look.

## Measure the whole figure

Do this on the first build that holds every part, before any detail. The eye passes a jacket that is 5 pixels too deep and a skull that runs to a point. The two lines do not.

```bash
on build-05.blend outline_check --study "$PWD/study" --out "$PWD/outline-01"
```

Open `lines.png`, sheet in red and model in blue. Under `Outline` in `items.md` write the code that stands in it, for every view where the lines part and which numbers you changed for it, and behind `user:` what the user said to the picture. `outline.md` has the edges at every height in the units you type, and how far the model stands out on each side.

| You see | Change |
| --- | --- |
| The middle of trunk and legs is off by the same amount | `axis_x` of that view, then study and measure again |
| Trunk and legs are off in opposite directions | Nothing on the model. [The sheet has two axes](outline.md#when-two-views-disagree) |
| `Out` is positive or negative over a run of heights | The rows of that part there. Subtract what lies on top first: a strap, a zipper, the ink line |
| Blue on one side and red on the other, such as a bag | The views contradict each other. Follow the front and tell the user |
| The red line runs through the figure or bridges a gap | The mask is wrong, not the model: `solid` or `gaps` in `views.json` |

Correct everything it proves wrong in one build and measure that one. It is not a score to climb: once the lines run together apart from contradictions of the sheet, go on.

## The leftover list

![Sheet, model, lines over the model, turned sides](pictures/11-whole-figure.jpg)

A shows the sheet, the model and the lines of the sheet over the model, B the four turned sides that no sheet shows, C the head at 45 degrees. Write down what you see in all three.

Once the whole figure stands, settle the list in one pass over all parts: first what changes the silhouette, then the face, then gaps and layers that poke through, then red quads. Change every number you can see to be wrong, build once, look once. A second pass covers what the first one uncovered. End each settled line with `-> ` and what you did. Then paint the [colors](#colors-and-folds), [set every part beside the sheet](#set-every-part-beside-the-sheet) and [hand over the model](tools.md#hand-over-the-model).

## Pick the function

| Form | Function | Numbers |
| --- | --- | --- |
| Torso, skirt, sleeve, trouser leg, boot, scabbard | `tube(rows)` | One section per row, from one end to the other |
| Outstretched arm, shoe, sole, a part that lies along an axis | `tube(rows, axis="x")` or `axis="y"` | One section per stop of `--columns`, with its depth from the other view |
| Limb with joints or rounded ends, hair shell, cap cut along a hairline | `loft(front, side)` | Rows `[z, low, high]` for each view, `path`, `joints`, `round_start`, `end="crown"`, `lower=(1, line)` |
| Coat panel, lapel, collar, cape, coat tail, ribbon | `cloth(points)` | Rows of XYZ points, 3 to 6 across |
| Hair lock, free ribbon | `band(edges, on, view)` | Its two edges from root to tip, as `[across, z]` points |
| Piping, seam, lid fold, lip line, strap | `strip(on, line)` | A line on the surface with `width` and `thickness` |
| Iris, brow, badge, pocket, buckle, flat ornament | `plate(on, outline, view)` | A closed curve with `thickness` and `offset` |
| Bead, button, toe cap, bun | `ball(center, radius)` | One radius, or one per axis |
| Bracelet, ring, rope, chain link, loop of a bow | `hoop(line, radius)` | The points of a closed center line, with one radius or one per point |
| Hand or a part made elsewhere | `bring(path, object, seat)` | Wrist point and fingertip point |
| Anything else | `raw(points, faces)` | Your own quads |

- **A section** is `[z, half width, front y, back y]` for a part on the center line, `[z, x0, x1, y0, y1]` beside it, `[x, low z, high z, front y, back y]` along X, `[y, x0, x1, low z, high z]` along Y, or four points `outer, front, inner, back` for a part that leans. `Drawing.rows(heights, front=[...], side=[...])` reads such rows off your curves. `power` is the roundness: 1.7 a front that runs back to the temples, 2 an ellipse, 2.3 a soft box for cloth, 3 to 4 a boxy pelvis or a sole. `tube` takes one number or one per section, `loft` one number or rows `[z, front, back]`.
- **`host(part, ...)`** is what a plate, strip or lock lies on. `swollen(part, amount)` gives a belt, lining or cuff from the garment it hugs. `edge_of(part, "bottom", inset)` gives the line for a trim along an edge: `top` and `bottom` rim of a tube or loft, also one cut along a drawn line, and `top`, `bottom`, `left` and `right` of a cloth in the order its rows and points were typed. A strip round a whole rim takes `closed=True`.
- **`start` and `end`** of a tube close it with a square grid, so no fan meets in one point.
- `f.add(..., mirror=True)` builds both sides. Draw the left side of the character, positive X.
- `f.borrow("head-07.blend")` takes finished parts from an earlier file, so a build stays quick.

## Bald head

Look first: [Head and face](parts/head.md), [Eyes, mouth, ears](parts/eyes-mouth-ears.md).

```python
CHEEK = {"chin": [25, 44, 61, 77, 91], "mouth": [28, 52, 70, 84, 95], "nose": [34, 57, 81, 95, 98], "eye": [30, 54, 78, 92, 99], "brow": [27, 51, 74, 91, 98]}
volume = host(loft(front, side, end="crown", rings=24, around=40))
face = fitted(Face({"profile": d.line("side", "Profile"), "jaw": d.line("front", "Jaw"), ...}, volume, gap=0.01, cheek=CHEEK))
f.add("Head", head(face), "Skin")
skin = host(dense_head(face))
```

- `Face` takes the curves by [role](outline.md#draw-the-curves-of-the-face) and the hair shell. The skull is human by default and stays `gap` inside the hair. Print `face.report()` and compare with 0.66 to 0.70 for breadth and 0.86 for length. A skull that bulges at the back or towers over the brow makes skin show through the hair later. Pass the `eyes=` that [`proportions.py`](proportions.md) printed: it is how far up from the chin to the crown the eyes sit, 0.44 on average in a drawn girl, 0.47 in a man, 0.40 at the least. The default is 0.45.
- Ear, nape, throat, jawline and neck that hair covers come from the [`hidden.json`](proportions.md) of the same tool. The nape line runs up to the base of the skull, level with the ear lobe. One that stops lower cuts the back of the head off.
- `look at the eye` or `the mouth` in the output means that the side view draws it at another depth, which many sheets do. The cheek decides. An eye pulled forward to meet the side view fills its socket and leaves the cheek hollow. Check `axis_x` of both views once, then go on.
- The drawn profile is the middle line only. Nose and lips stand on it as a narrow ridge, so the face beside them stays flat where the side view shows a muzzle. `nose=0.8` narrows a nose that looks heavy from 40 degrees.
- Stylized eyes are pieces of their own behind the lid opening: white, iris, pupil, glint, each a plate 1 mm in front of the last on a person-sized figure. Let the white reach 4 mm behind the lids.
- The upper lid line is a solid with thickness, so it still shows from the side. The brow gets its own plate.

### Type the cheek

Front and side views draw the edge of a face and nothing of what lies between. Type that part by hand: five rows, one per height, each with how wide the face already is 5, 15, 30, 50 and 75 percent of the way back from its middle line to the ear. The numbers are percent of its half width at that height, so the table keeps its form when you move a line. A bigger number is a fuller face.

| Row | Height | Human head | Drawn girl, from the [cheongsam](cheongsam/cheongsam.py) |
| --- | --- | --- | --- |
| `chin` | Below the mouth, nearly halfway to the chin | 33 52 73 91 96 | 25 44 61 77 91 |
| `mouth` | The line between the lips | 23 54 79 94 100 | 28 52 70 84 95 |
| `nose` | The tip of the nose, where the cheek is fullest | 32 68 85 94 99 | 34 57 81 95 98 |
| `eye` | The middle of the eye | 57 70 81 92 98 | 30 54 78 92 99 |
| `brow` | The brow | 38 59 74 89 97 | 27 51 74 91 98 |

Start between the two columns, near the right one for a drawn face and near the left one for a realistic one. Then let the pictures of the character decide.

### Set it beside a human head

![The bald head beside a human head](pictures/07-human-head.jpg)

The upper row is your head, here the one of the cheongsam, the lower one the human measure at the same angle. Read 20, 40 and 60 degrees first: forehead, dip at the eye, cheek, chin. Her hair hides this skull completely, and it still keeps to the red line at 90 degrees.

```bash
on build-01-head.blend head_check --study "$PWD/study" --out "$PWD/head-01"
```

`Figure.save` writes `<name>-head.blend` by itself, with the head and what lies on the face, while the check is open. So the character script can hold every part from the start. A build without a head from `head(face)` is called `<name>-unchecked.blend` until the head you built is checked with `--head` and `--levels`, or the line `- none: ` under `Bald head` says why the character has no human face.

`head.png` shows your head at 0, 20, 40, 60 and 90 degrees, a human head at the same angles below it, then every angled picture of the character with the outline of your head in red. Compare each pair of pictures. Write the code that stands in the picture and one line for 20, 40 and 60 degrees under `Bald head` in `items.md`, and behind `user:` what the user said to it, or `shown, no answer yet`.

**The human head is the measure of form, not of size.** It is wider and flatter in front than a drawn one. When the face comes out big, shrink it by its outline: the check prints how far it stands outside the drawn lines and how far the cheek stands past the eye socket, and the red line shows the rest. Pull in the line or lower the row at that height, and keep the cheek past the socket.

At 90 degrees a red line shows a human skull of the height of yours. Hair hides a wrong skull and the user still sees it: correct it here.

| At 90 degrees you see | Change |
| --- | --- |
| The back runs in under the red line on its way to the neck | Run `Nape` up to 0.21 above the chin and 0.67 behind the forehead, in shares of chin to crown |
| The dome rises high over the brow | A larger `eyes=`, 0.44 for a drawn girl |
| The back stands far outside the red line | `length=0.86` |

| From 20 to 60 degrees you see | Change |
| --- | --- |
| The outline runs straight from the eye to the chin, a triangle | Raise 15 and 30 in `nose` |
| A hollow under the cheekbone, or a ridge along the jaw | Raise 15, 30 and 50 in `mouth` and `chin` until every column changes evenly from row to row |
| Swollen round the mouth, heavy jowls | Lower 15 and 30 in `mouth` and `chin` |
| Flat as a mask between the eyes and the cheekbones | Lower 5 and 15 in `nose` and `eye` |
| The red outline stands outside the drawn cheek | Lower 30 and 50 at that height, or pull in `Jaw` |

One or two rounds are enough. A later nudge under a fortieth of the way from chin to eye keeps the check. A bigger one asks for it again. Your lines stay in `items.md` then: write the new code and correct what no longer holds.

## Hair

Look first: [Hair](parts/hair.md).

1. **Shell.** Sections of the whole hair mass, inside the drawn outline by the thickness of the locks. It carries every lock, so that a lock is placed by where it lies on the head and hugs it by itself.
2. **Cap and scalp.** The shell cut along the hairline, plus `scalp(face)` in hair color, so no skin shows between two locks.
3. **Locks, large to small.** Crown, back, sides, fringe, then flicks. Read the two edges of each lock off the close-up of the head and type four to eight points per edge. With both views use `band(two_views(front, side))`. With one view lay it on the shell, or give `depth` as rows `[fraction of the run, depth]`.
4. **Roots.** `extend=[x, y, z]` roots a lock at a point inside the mass, behind the end it grows from. Locks of one group share a whorl.
5. **Overlap.** `lift` or `layer` stacks locks, `tuck` widens one under its neighbor. Check 30 and 60 degrees on both sides for skin between locks, and the side view for a lock that covers the ear.

Tips stay narrow and follow the direction of the lock. Fine strands belong to the texture.

## Hands, arms and legs

Look first: [Body](parts/body.md), [Hands and feet](parts/hands-feet.md).

- Take the hand from the [parametric body](parametric-body.md): cut it at the wrist, scale it to the drawn length, turn it until the longest finger and the thumb lie on the picture in both views, and bend the fingers by eye.
- Arms and legs: one section every few centimeters, and three to four rows close together at elbow and knee. Carry each limb a little into the sleeve, skirt or shoe that hides its end.
- Hips under a skirt, a coat or wide trousers: type the trunk that [`proportions.py`](proportions.md#body) printed, with a waist or a hem the sheet shows pinned by `--at`, and start the legs inside it.

## Clothes and shoes

Look first: [Clothes, shoes, accessories](parts/clothes.md).

- Build from the skin outward: shirt, vest, trousers, coat, collar, belt. Each layer reads the one below, with 3 to 5 mm between them.
- When two views disagree about one garment at one height, look for a second layer before you average.
- A coat front, a tail or a lapel is a `cloth` of its own with thickness. Give the inside a lining where it shows.
- A layer that pokes through the one above goes back behind it: move only the points in front of the upper layer.
- Shoes: sections along the foot, then a sole from its outline seen from below, with its top and bottom heights along the length. The heel and the arch leave a gap to the ground.
- Trim, seams and piping come after the garment holds, as strips on it.

## Accessories

Set each one on the part that carries it. Thin flat pieces such as a guard or a badge get their own plane first: three points read from two views, then a plate in that plane. Keep a one-sided piece unmirrored.

## Colors and folds

- Take flat colors from the measured rows. Every view of a sheet is lit alike, so light the scene from the camera.
- Project folds and soft shading from the reference onto the cloth and skin with [`project_colors.py`](tools.md#project-the-reference-colors). Trim, metal and eyes keep their own materials, because small shapes blur when projected.
- **Two flat tones** need the shading as a shape, not as a picture. Sort every pixel of a cloth into lit or shade by the nearer of its two measured colors, fill ink and whatever covers the cloth from the nearest sorted pixel, and project that map at four times the size of the sheet. The two colors stay flat and the edge stays crisp. Clear the shade that belongs to an item which sits elsewhere on your model, such as the strip along a strap.
- Type stripes, seams and prints as polygons with their own ink line. Projected, their outline comes back as a row of dashes.
- Project after the loops are final. A changed mesh has new UVs and needs the projection again.

## Set every part beside the sheet

![Every area beside the sheet](pictures/13-beside-the-sheet.jpg)

The sheet stands on the left, the model on the right, under one grid. The outline of this figure fits, and every pair still has a line to write. In A the side lock ends in a step and leaves a gap before the ear, where the sheet draws one slanted edge. In B the ribbon is whole, on the sheet it is split in two. In C the rings sit lower and the trim round the armhole is thicker than drawn.

```bash
on painted-12.blend part_check --study "$PWD/study" --out "$PWD/parts-01"
```

`part_check.py` photographs the finished figure in the frame of every close-up of the study, so each picture shows the sheet first and the same area of your model below or beside it, under one grid. `angles-1.png` does the same with the angled pictures you were given. A **pink frame** stands where color or outline differ by measurement, with a code of its own. The pictures that end in `-wire` show the mesh of the same area from two sides, bad quads red. In `items.md` the tool opens one heading `Look <picture>` per picture, with a line for each item listed in that close-up.

1. Open every picture and write its code. Go down its lines with the two halves before you:

| Line | Write |
| --- | --- |
| An item | `same`, that one word alone, or what differs and where: `- Back locks: straight spikes, the sheet has four wide locks that curl inward at z 1.40` |
| Each pink frame, by its code | What differs inside it: `- KJ7KF: skin color from the arm printed on the back of the dress`. `same` is refused, because the tool measured a difference |
| `stains, gaps and the rest` | What no other line names. The frames miss faint things: a stain a shade darker than the cloth, a dent, a hole, a strand that shows where it should not. Look for those yourself |
| `wireframe`, or the loops round eyes and mouth | `good: ` and what the loops do, as in `good: three closed rings round each eye, even quads on the cheek`, or what is wrong |

2. Change every number behind an open difference, build once, color it and run the tool again with a new `--out`. A picture that did not change keeps its code and its lines. The others ask for the new code. Lines of frames that were drawn anew are printed, so that you can write the ones that still hold behind the new codes.
3. Correct until only differences are left that may stay.

### What may stay

End such a line with `-> stays: ` and the reason. The user reads it at the handover, beside a picture of the place. It counts in three cases:

- **You corrected the place and it still differs.** The tool compares the place with your first look. A place that never changed since then has not been corrected.
- **Two views of the sheet contradict each other.** Name both, as in `-> stays: front draws the hem at 0.46, back at 0.49, the model follows front`.
- **The user said so**, as in `-> stays: user: ` and their words.

"Simplified", "minor" or "good enough" is refused in every case.

| Area | Seen too late in earlier runs |
| --- | --- |
| Hair from the back and the side | Thin spikes where the sheet has wide locks, a strand from the front that shows behind the ear |
| Prints, badges, patches | A print cut off by a sleeve or a seam, two patches of one color grown into one |
| Straps, belts, bags | An end that stops short of its ring, a dent in the cloth behind the bag |
| Hands and shoes | Fingers spread where they lie together, a missing heel panel, laces that float |
| Projected cloth | A dark stain where another part covered it on the sheet |

The tool also names every part that hangs free: nothing touches it and nothing close surrounds it, such as a clip that floats off the hair or a leg that ends in the air under a skirt. Seat it on the part that carries it, and carry a limb up into the body. `deliver.py` asks about the same parts again.

## When it looks wrong

| You see | Do this |
| --- | --- |
| Every part is off by the same amount in one direction | Correct the frame in `views.json`, not the parts |
| One curve leaves the model over a stretch | Move the two sections next to it by the gap |
| The outline waves between sections | Take a section out, or space them evenly |
| Fits in front and side, wrong at 45 degrees | A face: the [cheek table](#type-the-cheek). Another part: `power`, or the depth of the widest point |
| A cone or a star of edges at an end | Close it with `start` or `end`, or stop the shape one ring earlier |
| Skin shows through hair or cloth | Move the outer layer out, or lay the inner one behind it. Leave the skull alone |
| A flat part shows its back | `flip=True`, or give its points from the other side |
| `Two parts are named`, `does not reach the height` | The message names the part or the range of the curve |
| A function stops with a message about the shape, or the part comes out bent | Change the numbers once. If it stops again, build the part from `tube`, `cloth` or `raw` and note the fault for later |
