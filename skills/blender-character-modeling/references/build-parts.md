# Sculpt the parts

Phase 3 of the [skill](../SKILL.md), once the items are listed, the rows are read and the [lines](outline.md) of every item are found. You write one Python script for this character. It holds the numbers you read, builds every part in a few seconds and saves a .blend.

## The character script

```python
import sys
sys.path.insert(0, SKILL + "/scripts")
from shape_kit import Drawing, Figure, ball, band, cloth, host, loft, plate, strip, tube

d = Drawing("face-01/curves.json")
f = Figure({"Skin": {"color": "#f6d7bd"}, "Dress": {"color": "#b8374a"}, "Trim": {"color": "#e0b44c"}})

dress = f.add("Dress", tube([
    [0.28, 0.130, -0.110, 0.112], [0.40, 0.098, -0.082, 0.090], [0.50, 0.066, -0.050, 0.058], [0.63, 0.080, -0.048, 0.080],
], around=32, along=16, thickness=0.004), "Dress")
f.add("Badge", plate(host(dress), [[0.02, 0.56], [0.045, 0.575], [0.06, 0.55], [0.04, 0.53]], "front", thickness=0.003), "Trim")
f.save("build-01.blend")
```

```bash
run character -- build-01.blend
blender --background build-01.blend --python "$SKILL/scripts/overlay.py" -- \
  --study study --close front,-0.14,0.14,0.68,1.01 --close 45,-0.15,0.15,0.68,1.01 --out look-01
blender --background build-01.blend --python "$SKILL/scripts/blender_review.py" -- \
  --exclude-modifier '^(Outline|Subdivision)$' --edge-flow --soundness --clay --wire --size 1024 --out mesh-01
```

The [doll](doll/doll.py) is a complete script of this kind, about 70 lines for a whole figure. [cheongsam.py](cheongsam/cheongsam.py) is a dressed character of 98 meshes in about 220 lines, with plaits, ribbons, trousers cut along a line, bracelets and platform shoes. It stops at the whole figure, before closures, folds and painted colors. Take its way of writing, not its numbers. Put each group of parts in its own function, and number every build.

`overlay.py` writes one picture per view with three panels: the reference, the model, and the lines of the picture over the model. `turned.png` shows the four three-quarter sides. `--close VIEW,A0,A1,Z0,Z1` enlarges an area under a grid in Blender units, so the gap between a line and the model is read off as the number to change. VIEW is a view of the sheet or degrees round the model: 45 is its front left. `--curves face-01/curves.json` shows your own curves in place of the lines found in the picture.

## One part at a time

1. Type its numbers from the rows and the close-ups.
2. Build, then open the overlay in every view that shows the part and one turned close-up.
3. Where the line leaves the model, change that number by the gap you see. Do this once or twice.
4. Open its wireframe. Bad quads are red. Say in words what the loops follow at each opening, joint, border and tip, and compare with the [loop table](sculpt-and-deformation.md#close-and-join-a-quad-cage). Repair it once.
5. Write what is left on the leftover list with the part and the place, and start the next part.

Two or three builds per part, then go on. Group small parts and look at them together: all trim of a coat in one build, both shoes in one. Once the rows of every part are read, you can also type them all before the first build and take the leftover list from the first overlay. A run that worked this way had a dressed figure of 96 meshes six minutes after the curves of the face, and two rounds of corrections took seven more. Show the user the overlay and the wireframe after the bald head, after the hair and for the whole figure, and keep building while they look.

## The leftover list

Once the whole figure stands, settle the list in one pass over all parts: first what changes the silhouette, then the face, then gaps and layers that poke through, then red quads. Change every number you can see to be wrong, build once, look once. A second pass covers what the first one uncovered. The [final audit](tools.md#audit-edge-flow) then has to pass on the saved file.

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

```python
volume = host(loft(front, side, end="crown", rings=24, around=40))
face = fitted(Face({"profile": d.line("side", "Profile"), "jaw": d.line("front", "Jaw"), ...}, volume, gap=0.01))
f.add("Head", head(face), "Skin")
skin = host(dense_head(face))
```

- `Face` takes the curves by [role](outline.md#draw-the-curves-of-the-face) and the hair shell. The skull is human by default and stays `gap` inside the hair. Print `face.report()` and compare with 0.66 for breadth and 0.86 for length. A skull that bulges at the back or towers over the brow makes skin show through the hair later. Stylized eyes often sit lower than human ones, which leaves the skull too short and its breadth above 0.66. Pass `eyes=0.40` to `Face` to put the eye line at 40 percent of the way from chin to crown. The default is 0.45.
- `look at the eye` in the output means the two views draw it at different depths, which many sheets do. The head keeps the front view and comes as close to the side as it can. Check `axis_x` of both views once, then go on.
- Stylized eyes are pieces of their own behind the lid opening: white, iris, pupil, glint, each a plate 1 mm in front of the last on a person-sized figure. Let the white reach 4 mm behind the lids.
- The upper lid line is a solid with thickness, so it still shows from the side. The brow gets its own plate.
- Look at 45 degrees. The sheet does not show the cheek, and a flat one is seen here first.

## Hair

1. **Shell.** Sections of the whole hair mass, inside the drawn outline by the thickness of the locks. It carries every lock, so that a lock is placed by where it lies on the head and hugs it by itself.
2. **Cap and scalp.** The shell cut along the hairline, plus `scalp(face)` in hair color, so no skin shows between two locks.
3. **Locks, large to small.** Crown, back, sides, fringe, then flicks. Read the two edges of each lock off the close-up of the head and type four to eight points per edge. With both views use `band(two_views(front, side))`. With one view lay it on the shell, or give `depth` as rows `[fraction of the run, depth]`.
4. **Roots.** `extend=[x, y, z]` roots a lock at a point inside the mass, behind the end it grows from. Locks of one group share a whorl.
5. **Overlap.** `lift` or `layer` stacks locks, `tuck` widens one under its neighbor. Check 30 and 60 degrees on both sides for skin between locks, and the side view for a lock that covers the ear.

Tips stay narrow and follow the direction of the lock. Fine strands belong to the texture.

## Hands, arms and legs

- Take the hand from the [parametric body](parametric-body.md): cut it at the wrist, scale it to the drawn length, turn it until the longest finger and the thumb lie on the picture in both views, and bend the fingers by eye.
- Arms and legs: one section every few centimeters, and three to four rows close together at elbow and knee. Carry each limb a little into the sleeve, skirt or shoe that hides its end.

## Clothes and shoes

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
- Project after the loops are final. A changed mesh has new UVs and needs the projection again.

## When it looks wrong

| You see | Do this |
| --- | --- |
| Every part is off by the same amount in one direction | Correct the frame in `views.json`, not the parts |
| One curve leaves the model over a stretch | Move the two sections next to it by the gap |
| The outline waves between sections | Take a section out, or space them evenly |
| Fits in front and side, wrong at 45 degrees | Change `power`, or the depth of the widest point |
| A cone or a star of edges at an end | Close it with `start` or `end`, or stop the shape one ring earlier |
| Skin shows through hair or cloth | Move the outer layer out, or lay the inner one behind it. Leave the skull alone |
| A flat part shows its back | `flip=True`, or give its points from the other side |
| `Two parts are named`, `does not reach the height` | The message names the part or the range of the curve |
| A function stops with a message about the shape, or the part comes out bent | Change the numbers once. If it stops again, build the part from `tube`, `cloth` or `raw` and note the fault for later |
