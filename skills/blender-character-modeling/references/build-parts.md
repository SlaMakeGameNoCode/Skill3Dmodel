# Build the parts against the outlines

Phase 3 of the [skill](../SKILL.md), once `trace_sheet.py` calls the [drawing](outline.md) complete. `build_parts.py` turns the traced curves into quad parts, lays each part back over the drawing, audits its mesh and stops at the first group that fails.

```bash
run build_parts --parts parts.json --out build-01.blend
run build_parts --parts parts.json --out final-01.blend --final
```

`run` is the shell function from [Study and outline a sheet](outline.md). Start from the parts file of the [doll](doll/parts.json). It uses every kind of part except `sheet`.

## Work group by group

The groups are built in the order **face, hair, body, clothes, accessories**. For each one:

1. Add the parts of this group to `parts.json` and build. Every open point names the part, the view and the place. Settle it in the drawing or in the part and build again.
2. Open each `<view>.png` in `build-01-check/`. It shows the sheet, the model from the same side, and the drawn curves over the model. Add `--close VIEW,A0,A1,Z0,Z1` for eyes, mouth, hands and ornaments. Shapes, layers and gaps should match, as well as the lines.
3. Open every `mesh-<group>-*.png`. Poor quads are red. Follow the edge loops with your eyes around each opening, joint, border and tip, and compare them with the [loop rules](sculpt-and-deformation.md#close-and-join-a-quad-cage).
4. Write what the loops follow into the parts file under the code the command printed. The next group is built only after that. A changed mesh gets a new code and has to be read again.
5. Show the user the two kinds of pictures.

```json
"loops": {"face": {"mesh": "1a2b3c4d", "follow": "4 rings round each eye, 5 round the lips, 28-point ring at the ear root, poles on temple and cheek"}}
```

**The skull comes first.** Build the face with only a guide for the hair volume, then look at the bald head from the front, side and three-quarter. The crown lies inside the hair with an even gap, the back of the skull reaches behind the ear and the neck enters under it. Compare the printed `breadth_to_height` and `length_to_height` with a human head, about 0.66 and 0.86. Correct the outlines or `human` before any hair is built on it.

The figure is finished when `--final` reports that every item is built, every outline is matched and the whole figure holds against every view. It then lists the differences you signed. Name each of them to the user.

Look at the finished figure from the front, back and both three-quarter sides as well. The sheet does not show those last two, so they show whether depth was guessed well.

## The parts file

```json
{
  "drawing": "drawing-01/curves.json",
  "materials": {"Skin": {"color": "#f6d7bd", "shade": "#dba98c"}, "Dress": {"color": "#b8374a"}},
  "outline": {"color": "#1c1a22", "width": 0.0012},
  "parts": [
    {"name": "Leg", "material": "Skin", "mirror": true, "path": "drawn",
     "front": ["front/Leg in", "front/Leg out"], "side": ["side/Leg front", "side/Leg back"], "extend": [0.03, 0.03]},
    {"name": "Dress", "material": "Dress", "front": ["-front/Dress", "front/Dress"],
     "side": ["side/Dress front", "side/Dress back"], "around": 32, "rings": 16, "thickness": 0.004,
     "follows": ["front/Hem", "side/Hem"]},
    {"name": "Belt", "material": "Belt", "like": "Dress", "span": [0.485, 0.512], "grow": 0.004, "rings": 3,
     "follows": ["front/Belt top", "front/Belt low"]}
  ]
}
```

A curve is named `<view>/<name>`. A minus sign in front takes its mirror image. Top-level keys are `drawing`, `parts`, `materials`, `outline` for the ink line, `subdivide` (1 by default), `limit_px`, `loops`, `low_loops` and `accept`.

These keys work on every part.

| Key | Meaning |
| --- | --- |
| `follows` | More drawn curves this part has to match, such as a hem or the same feature in another view |
| `mirror` | True for two sides on one UV layout, `"unique"` when each side needs its own. Draw the left side of the character, positive X |
| `like` | Take every key from another part and replace the ones given here |
| `grow` | Swell the surface, for a belt or lining built from the garment it lies on. A plate grows its outline instead |
| `guide` | True for a helper that carries other parts and is never shown |
| `assumed` | Why the drawing cannot show this shape. Needed when no curve is named |
| `item` | The inventory item it builds, when its curves do not tell |
| `material`, `outline`, `subdivide` | Surface name, false to leave the ink line off, own subdivision level |
| `low`, `high` | Keys that change in the light version, or false to leave the part out of one version |
| `accept` | Reasons for the faults you keep. See [Read the answer](#read-the-answer) |

### Choose the kind of part

The first key in the table decides the kind.

| Form | Kind | Shape |
| --- | --- | --- |
| Torso, sleeve, skirt, leg, neck, boot, hair mass | loft | `front` and `side` |
| Head with sockets, lips and ears | `head` | The [face lines](outline.md#draw-the-outlines), by name |
| Scalp under the hair | `scalp` | The name of the head |
| Hair lock, ribbon, tail of a scarf | `band` | One closed curve, two edges in one view, or two edges in both views |
| Piping, seam, lid fold, lip line, strap on a surface | `strip` | One open curve, or an edge of a sheet or of an open loft |
| Iris, brow, badge, pocket, buckle, flat ornament | `plate` | One closed curve, or `{"center", "radius"}` |
| Bead, button, toe cap | `ball` | Center, with `radius` |
| Lapel, cape, collar leaf, coat tail | `sheet` | Rows of XYZ control points |
| Hand, or a part made elsewhere | `mesh` | A .blend path, with `object` |

**loft.** `front` and `side` each take the two edges as curve names, or rows `[z, low, high]`.

- `power` is the roundness of the section. 2 is an ellipse, 3 to 4 a box with soft corners for a pelvis or a chest under a coat, 1.1 to 1.3 the pointed front of a fringe. Rows `[z, front half, back half]` change it with height.
- `path` bends the part. `"drawn"` finds the center line from two edges in both views. XYZ points set it by hand, and the rows then count along the path.
- `around` is a multiple of 4. `rings` counts the rows. `joints` lists `[[position, zone, rings]]` for elbows and knees. `at` gives exact row positions.
- `span` keeps the heights `[z0, z1]`. `extend` lengthens a drawn part `[start, end]` into what hides it. The start is the lower end of an upright part and the upper end of a drawn path.
- `start` and `end` are `open`, `cap` or `crown`. A crown closes a rounded top such as a hair mass. `round_start` and `round_end` add a dome of that height.
- `lower` and `upper` cut the tube along a drawn border such as a hairline, neckline or slanted hem. `opening` cuts a front or back opening along two edges, on `opening_side`.
- `thickness` gives a wall to a part with an open end. `twist` rows are `[position, degrees]`.

**head.** Keys of `head` are the names in the table of face lines. `under` names the hair guide, and the skull stays `gap` inside it. `human` overrides the proportions, `cells` and `rings` the mesh density, `lips`, `socket` and `bumps` the relief. The head builds the skin, the opening of each eye, the lips and the ears. White, iris, pupil, lash and brow need parts of their own. Give the brow curves to the head too, because they place the brow ridge.

**scalp.** Lies `gap` over the skull and closes the roots of the hair. `hairline` rows are `[y, z]`.

**band.** With one view it lies on the part named in `on`, or at `depth`. With both views it hangs free. `root` sinks its start into the hair, `layer` stacks locks that cross, `bulge` arches it outward, `sweep` moves it toward the viewer, `tilt` turns it and `extend` lengthens its root. These take a number or rows `[fraction of the run, value]`.

**strip** and **plate.** Lie on the part named in `on`, seen from the view of their curve. `offset` moves a plate along the line of sight, so iris, pupil and lash stack in front of the eye white without touching. `lift` and `sink` raise or bury a strip. An edge is written `{"edge": "bottom", "inset": 0.004}`.

**mesh.** Takes a finished object with quads and a UV layer. `seat` is `[root, tip]`, so a hand from the [parametric body](parametric-body.md) lands with its wrist on the root and its longest finger on the tip. `turn` rotates it round that axis.

**Materials** take `color`, or `gradient` rows `[z, color]`, and optionally `shade`, `shine`, `edge`, `halo` and `flat`. Read every color off the sheet with `measure_sheet.py`.

## Model each group

- **Face.** Give the iris and the lash their own plates, each in front of the last by about a millimeter on a person-sized figure. Let the eye white `grow` behind the lids, so no gap opens from below. The lower lid follows the round of the face when seen from the side.
- **Hair.** Build it in layers: volume guide, cap cut along the hairline, scalp, then the locks. The cap may repeat the guide with `like`. A lock seen from both sides needs both edges in both views, otherwise it covers the ear or hangs off the cheek in the other one. Sink every root in the mass with `root`, `extend` or `depth`. Tips end in a point that hangs with the lock.
- **Body.** Measure the limbs, then generate hands and feet from the parametric body or import a finished quad hand. Longest finger, knuckle arc and web between the fingers have to show in the outline. Hidden shoulders, hips and feet run on inside the clothes with `extend`.
- **Clothes.** Build what lies under before what lies over, one part per layer. Give an open garment `thickness`, trim it with strips on its own edges and derive belts, linings and cuffs from the garment with `like` and `grow`. Where two views disagree at one height, look for a second layer first.
- **Accessories.** Set them on the part that carries them. A one-sided piece stays unmirrored.

State the shapes that no view shows with `assumed`, and tell the user which ones they are.

## Read the answer

| Message | Do this |
| --- | --- |
| The part misses a curve by some pixels at a place | Move the control numbers there. When the curve itself is off the sheet, correct the drawing |
| Every curve of one view is off to one side | Correct the frame in `views.json` and study again |
| Skewed or stretched quads, high poles | Change `around`, `rings`, `spacing` or `segments` so that rows meet the bend. Split a shape that folds |
| Faces cut through each other in one part | Fewer rings in a tight bend, a thinner wall, or a wider gap to the neighbor curve |
| A flat part shows its other side, an inside-out shell | `flip`, or give the points from left to right as seen from outside |
| No part follows a curve | Build that item. Every outline belongs to a visible part |
| A part is covered where a view shows it | Another part lies in front of it. Move one of them in depth until the layers follow the picture |
| An area is missing or left over against the sheet | An item is absent, too small, or too deep in that view |
| The picture shows another color | Take the color from the sheet, away from shadow |

A build counts as matched when 90% of a curve lies within the limit it prints, which is 0.2% of the height of the figure and at least 1.5 pixels. Small closed shapes are held tighter. The checks stay as they are. When the drawing itself is inconsistent, or a pole is always covered, sign the exception with a reason.

```json
"accept": {"high_poles": "under the collar in every pose", "side/Bang": "the artist drew the fringe 3 px longer from the side"}
```

A part signs mesh faults by name, a curve by `<view>/<name>`, a hidden one by `"covered <view>/<name>"`, `"edges in <view>"` and `"color"`. The whole figure signs `"outline in <view>"` and `"areas in <view>"`. A signed curve still has to lie within three times the limit.

## Build the light version

After `--final` passes and the user asked for a light mesh, give the parts a `low` object with fewer `around`, `rings`, `segments` or a wider `spacing`, and set `"low": false` where a texture replaces the part. `--level both --final` builds and checks the two against the same outlines and shares one UV layout between them. The light version may leave a line by twice the limit. Its rows move by themselves to where the outline bends, so remove rows until a line is lost, then add one back. It is a new mesh and needs its own notes under `low_loops`. The light head of the doll has about 1,360 quads. Its `cells` and `rings` are close to the smallest that stay flat round the chin and the lids, so take a head below that from the finished one by hand. Then continue with [Low-poly optimization](low-poly-optimization.md).
