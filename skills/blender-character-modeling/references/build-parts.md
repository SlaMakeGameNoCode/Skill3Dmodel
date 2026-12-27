# Sculpt the parts

Use [workflow](workflow.md) for the rough figure in phase 5 and the separate HIGH cycles in phase 6. The accepted paths, measurements and active unit govern construction. Read [mesh policy](workflow.md#mesh-policy) before adapting any LOW example.

## The character script

```python
import sys
sys.path.insert(0, SKILL + "/scripts")
from shape_kit import Drawing, Figure, ball, band, cloth, host, loft, plate, strip, tube

d = Drawing("trace-01/curves.json")
f = Figure({"Skin": {"color": "#f6d7bd"}, "Dress": {"color": "#b8374a"}, "Trim": {"color": "#e0b44c"}}, d, stage="dress", bindings="dress-01.json")
f.borrow("previous.blend")  # Include only previously checked geometry.

dress = f.add("Dress", tube([
    [0.28, 0.130, -0.110, 0.112], [0.40, 0.098, -0.082, 0.090], [0.50, 0.066, -0.050, 0.058], [0.63, 0.080, -0.048, 0.080],
], around=32, along=16, thickness=0.004), "Dress")
# Add a separate badge in its own later accessory cycle.
f.save("build-01.blend")
```

```bash
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python "$PWD/character.py" -- "$PWD/build-01.blend"
on() { blender --background --disable-autoexec "$PWD/$1" --python-exit-code 1 --python "$SKILL/scripts/$2.py" -- "${@:3}"; }
on build-01.blend stage_check --study "$PWD/study" --stage dress --bindings "$PWD/dress-01.json" --out "$PWD/dress-fit-01"
on build-01.blend blender_review --exclude-modifier '^(Outline|Subdivision)$' --edge-flow --soundness --clay --wire --size 1024 --out "$PWD/mesh-01"
```

Start the active unit with `steps.py STUDY --begin dress` after the blockout and all its prerequisites pass. Supply all earlier mesh selectors plus the current unit in the bindings. Save a new revision for each attempt.

[cheongsam.py](cheongsam/cheongsam.py) demonstrates construction techniques on a fixed 98-mesh teaching model. It and [doll.py](doll/doll.py) take one fresh output .blend path and grant no workflow credit. Use the validated Figure interface above for character work.

`overlay.py` writes one picture per view with three panels: the reference, the model, and the lines of the picture over the model. `turned.png` shows the four three-quarter sides. `--close VIEW,A0,A1,Z0,Z1` enlarges an area under a grid in Blender units, so the gap between a line and the model is read off as the number to change. VIEW is a view of the sheet or degrees round the model: 45 is its front left. `--curves face-01/curves.json` shows your own curves in place of the lines found in the picture.

Use `overlay.py` for additional diagnostics. Only the current `stage_check.py` receipt, with every required picture and review, can close a part.

## One part at a time

1. Open the original, its [teaching pictures](pictures.md), accepted paths and measurements. Start the unit.
2. Build only that region. Render it in every reference view and inspect the rotations.
3. Compare both edges and the size of each region. Correct the cause, then repeat the affected checks on the new revision.
4. Inspect every opening, joint, border and tip against the [loop table](sculpt-and-deformation.md#close-and-join-a-quad-cage). Keep small loop refinements for the final HIGH check only when they do not invalidate the current fit.
5. Attach actual carrier names to every item in `items.md`. Mark paint and user-authorized omissions explicitly.
6. Close the unit only when its critical checks pass. Keep small items of the same kind and layer together. Check hair mass, fringe, rear and locks separately. Three stalled measured attempts call for a diagnosis of source, camera and construction.

## Measure the whole figure

Check the rough figure first at 7.0. After detail, perform the complete layer review, then step 11 on the dressed figure.

```bash
on build-05.blend outline_check --study "$PWD/study" --out "$PWD/outline-01"
```

Open `lines.png`, sheet in red and model in blue. Under `Outline` in `items.md` write the code that stands in it, for every view where the lines part and which numbers you changed for it, and behind `user:` what the user said to the picture. `outline.md` has the edges at every height in the units you type, and how far the model stands out on each side.

| You see | Change |
| --- | --- |
| The centers of trunk and legs shift together | Check that view's `axis_x` and repeat its affected projections |
| Trunk and legs are off in opposite directions | Nothing on the model. [The sheet has two axes](outline.md#when-two-views-disagree) |
| `Out` is positive or negative over a run of heights | The rows of that part there. Subtract what lies on top first: a strap, a zipper, the ink line |
| Blue on one side and red on the other, such as a bag | The views contradict each other. Follow the front and tell the user |
| The red line runs through the figure or bridges a gap | The mask is wrong, not the model: `solid` or `gaps` in `views.json` |

Correct the affected unit and directly dependent fits. Recheck the whole silhouette after assembly. Keep both absolute placement and size errors in view.

## The leftover list

![Sheet, model, lines over the model, turned sides](pictures/11-whole-figure.jpg)

A shows the sheet, the model and the lines of the sheet over the model, B the four turned sides that no sheet shows, C the head at 45 degrees. Write down what you see in all three.

Resolve every proportion, omission, visibility and penetration fault before advancing. Label a deferred cosmetic issue `cosmetic` and give its part and location. Close it with the observed change before delivery. Never substitute a deadline or iteration count for the final checks.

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

Save the complete head unit to a new file. Run `head_check.py` on it, then check the active head with `stage_check.py` against the original. The rough whole figure remains in a separate file.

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

Changing the checked head invalidates its structure and likeness checks. Report its measured departures from the drawing. A stylization explanation for anatomy cannot waive a measured identity error.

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
| An item | For identity use `checked faceBase.eye_opening` with the matching measured key and visible result. For other unchanged items outside a frame, `same` is allowed. Describe every discrepancy. |
| Each pink frame, by its code | What differs inside it: `- KJ7KF: skin color from the arm printed on the back of the dress`. `same` is refused, because the tool measured a difference |
| `stains, gaps and the rest` | Inspect the area at full size and on turns, including light stains, dents, holes, stray strands and seams. Give `clear` followed by a unique observation of at least four words, or describe the remaining difference. A bare `same` leaves this line open. |
| `wireframe`, or the loops round eyes and mouth | `good: ` and what the loops do, as in `good: three closed rings round each eye, even quads on the cheek`, or what is wrong |

2. Trace open differences back to the responsible unit. Correct that region, rerun its affected checks and compare the new colored version.
3. Correct until only differences are left that may stay.

### What may stay

Fix every pink frame touching the head or face unless the user explicitly accepts the specific frame. For other differences, describe the observation first. The only permitted exceptions are a measured source conflict or explicit acceptance. Every retained difference goes to the handover.

- **Measured improvement.** Keep the before and after evidence. Continue correcting the residual. A smaller error and a written explanation alone cannot close a frame.
- **Conflicting views.** Use `-> stays: conflict KEY_A KEY_B` followed by the specific reason for choosing one shape. Supply two direct board keys for the same item and quantity in comparable calibrated views. The tool reads the values, scales and limits itself and checks the location. Typed pixel claims cannot settle a frame. A pair needs independent evidence on both sides. Never transfer an exception from one side to the other.
- **Explicit user decision.** Follow [decisions](workflow.md#decisions). Copy the verified reply after `-> stays: user: `. Never reuse the brief, another frame's approval or silence.

Generic acceptance, repeated excuses or a claim that something is easier do not qualify. See [comparison rules](workflow.md) for item measurements.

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
