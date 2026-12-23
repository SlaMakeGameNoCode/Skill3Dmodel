# Sculpt the parts

Phase 3 of the [skill](../SKILL.md), once the items are listed, the rows are read and the [outlines](outline.md) lie on the picture. You write one Python script for this character. It holds the numbers you read, builds every part in a few seconds and saves a .blend.

## The character script

```python
import sys
sys.path.insert(0, SKILL + "/scripts")
from shape_kit import Drawing, Figure, ball, band, cloth, host, plate, strip, tube

d = Drawing("drawing-01/curves.json")
f = Figure({"Skin": {"color": "#f6d7bd"}, "Dress": {"color": "#b8374a"}, "Trim": {"color": "#e0b44c"}})

dress = f.add("Dress", tube([
    [0.28, 0.130, -0.110, 0.112], [0.40, 0.098, -0.082, 0.090], [0.50, 0.066, -0.050, 0.058], [0.63, 0.080, -0.048, 0.080],
], around=32, along=16, thickness=0.004), "Dress")
f.add("Badge", plate(host(dress), d.line("front", "Badge"), "front", thickness=0.003), "Trim")
f.save("build-01.blend")
```

```bash
run character -- build-01.blend
blender --background build-01.blend --python "$SKILL/scripts/overlay.py" -- \
  --study study --curves drawing-01/curves.json --close front,-0.14,0.14,0.68,1.01 --close 45,-0.15,0.15,0.68,1.01 --out look-01
blender --background build-01.blend --python "$SKILL/scripts/blender_review.py" -- \
  --exclude-modifier '^(Outline|Subdivision)$' --edge-flow --soundness --clay --wire --size 1024 --out mesh-01
```

The [doll](doll/doll.py) is a complete script of this kind, about 90 lines for a whole figure. Put each group of parts in its own function, and number every build.

`overlay.py` writes one picture per view with three panels: the reference, the model, and your curves over the model. `turned.png` shows the four three-quarter sides. `--close VIEW,A0,A1,Z0,Z1` enlarges an area. VIEW is a view of the sheet or degrees round the model: 45 is its front left.

## One part at a time

1. Type its numbers from the rows and the curves.
2. Build, then open the overlay in every view that shows the part and one turned close-up.
3. Where the curve leaves the model, change that number by the gap you see. Do this once or twice. Put the rest on the leftover list.
4. Open its wireframe. Bad quads are red. Say in words what the loops follow at each opening, joint, border and tip, and compare with the [loop table](sculpt-and-deformation.md#close-and-join-a-quad-cage).
5. Start the next part.

A part is ready to leave when its curve and its edge run together at reading distance, the turned view shows no gap or bulge, and its wireframe has no red quad. Show the user the overlay and the wireframe after the bald head, after the hair and for the whole figure.

## Pick the function

| Form | Function | Numbers |
| --- | --- | --- |
| Torso, skirt, sleeve, trouser leg, boot, scabbard | `tube(rows)` | One section per row, from one end to the other |
| Limb with joints or rounded ends, hair shell, cap cut along a hairline | `loft(front, side)` | Rows `[z, low, high]` for each view, `path`, `joints`, `round_start`, `end="crown"`, `lower=(1, line)` |
| Coat panel, lapel, collar, cape, coat tail, ribbon | `cloth(points)` | Rows of XYZ points, 3 to 6 across |
| Hair lock, free ribbon | `band(edges, on, view)` | Its two drawn edges |
| Piping, seam, lid fold, lip line, strap | `strip(on, line)` | A line on the surface with `width` and `thickness` |
| Iris, brow, badge, pocket, buckle, flat ornament | `plate(on, outline, view)` | A closed curve with `thickness` and `offset` |
| Bead, button, toe cap | `ball(center, radius)` | |
| Hand or a part made elsewhere | `bring(path, object, seat)` | Wrist point and fingertip point |
| Anything else | `raw(points, faces)` | Your own quads |

- **A section** is `[z, half width, front y, back y]` for a part on the center line, `[z, x0, x1, y0, y1]` beside it, or four points `outer, front, inner, back` for a part that leans or lies flat. `Drawing.rows(heights, front=[...], side=[...])` reads such rows off your curves. `power` is the roundness: 2 an ellipse, 2.3 a soft box for cloth, 3 to 4 a boxy pelvis.
- **`host(part, ...)`** is what a plate, strip or lock lies on. `swollen(part, amount)` gives a belt, lining or cuff from the garment it hugs. `edge_of(part, "bottom", inset)` gives the line for a trim along an edge.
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

- `Face` takes the curves by [role](outline.md#draw-the-outlines) and the hair shell. The skull is human by default and stays `gap` inside the hair. Print `face.report()` and compare with 0.66 for breadth and 0.86 for length. A skull that bulges at the back or towers over the brow makes skin show through the hair later.
- Stylized eyes are pieces of their own behind the lid opening: white, iris, pupil, glint, each a plate 1 mm in front of the last on a person-sized figure. Let the white reach 4 mm behind the lids.
- The upper lid line is a solid with thickness, so it still shows from the side. The brow gets its own plate.
- Look at 45 degrees. The sheet does not show the cheek, and a flat one is seen here first.

## Hair

1. **Shell.** Sections of the whole hair mass, a little inside the drawn outline. It carries every lock, so that a lock is placed by where it lies on the head and hugs it by itself.
2. **Cap and scalp.** The shell cut along the hairline, plus `scalp(face)` in hair color, so no skin shows between two locks.
3. **Locks, large to small.** Crown, back, sides, fringe, then flicks. Give each lock its two edges. With both views use `band(two_views(front, side))`. With one view lay it on the shell, or give `depth` as rows `[fraction of the run, depth]`.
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
