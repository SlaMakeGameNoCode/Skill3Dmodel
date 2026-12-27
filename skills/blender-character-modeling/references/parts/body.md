# Body, arms and legs

For HIGH keep complete editable quad surfaces and preserve the hidden base. Triangle examples describe LOW exceptions only. Document exact faces and check deformation. Reserve full triangulation for a separate GAME copy. Follow [mesh policy](../workflow.md#mesh-policy) and the user's construction requirements.

The form of a drawn body and the order it is built in, for step 9. How the rows run at each joint is in [The mesh of a game character](../game-mesh.md#joints), hands and feet have [their own page](hands-feet.md). `(16)` names the video a rule comes from, listed under [Sources](../pictures.md#sources). A letter and a number such as `C2` name a panel of the picture above it.

Take lengths and widths from the rows of the sheet. This page tells you what the outline does between two rows, and what cloth hides.

## The outline

![Outline of a body, front and side](../pictures/09-body-form.jpg)

A is the author's drawing over a game body. An arrowhead points to where the outline is pushed out or in. Green is the front, blue the side, purple the axis of the leg, orange the rows at the hip. B is a pair of legs from behind. C shows the side of a torso before and after: C1 straight as a board, C2 with its curves, C3 and C4 before and after the upper body is turned at the end.

**No limb is a straight tube.** The curves are slight, and a limb without them looks wrong at once. Keep a reference beside yours for the legs above all (16, 21, 54).

| Part | What the outline does |
| --- | --- |
| Outer side of the leg | One long wave. Widest at the top of the thigh, narrowest at the knee, out again at the calf, thin at the ankle (54) |
| Inner side | The thighs nearly touch. A slight dip right above the knee, the knee stands out a little and turns the line, then the calf curves softly into the ankle (54) |
| Leg from the side | The front of the thigh swells a little. The calf lies further back than the thigh, more so for a character in heels (16, 21) |
| Forearm | The flesh sits in its upper part. From there to the wrist it is a plain tube (16, 21) |
| Back | The lower back curves in, neck and shoulders sit back, the area of the collarbones as well (16) |
| Chest from the side | The upper line runs almost straight down from the collarbone and about half of the volume lies inside the rib cage. Otherwise it looks stuck on. The upper belly stands out very slightly (72) |
| Belly | Nearly flat. Muscles and navel are painted, but the middle column lies a little deeper so that it catches light when the body turns (64) |
| Shoulder | A round cap on top, the arm leaves below it at about 45 degrees (16) |
| Under a strap or the hem of a stocking | The skin swells a little beside it (36, 72, 74) |

**Proportion comes from the design.** Leg length differs a lot from one game figure to the next (59, 86), so none of them is a measure for yours. Read the heights of knee, hip, shoulder and chin off the rows of the sheet, draw them as lines across the model, and correct lengths before you look at details.

## Man and woman

![Man and woman](../pictures/09-man-woman.jpg)

| | Man | Woman |
| --- | --- | --- |
| Torso | The upper half is as wide as the lower or wider, a straight taper to the waist | An hourglass, the lower half usually wider |
| Neck | Clearly thick | Slender |
| Legs | Fit into a rectangle, straight, muscles show | A curved outer line |
| Chest | A square grid, dense only at the lower edge, on the middle line and at the collarbone | An outer ring with a grid inside |
| Fingers | Straight and thick to the tip, nails inside the tip | Tapered, nails longer than the tip |
| Feet | Bigger, flatter, short toes | Arched |

All from (22), the panels show it in the same order. On the neck of a man the rows gather at the Adam's apple (64).

## The order

![A body grown from one box](../pictures/09-body-order.jpg)

The videos start at the pelvis, because the legs and the waist both hang on it (16):

1. **Pelvis.** A box with a waist and two leg openings (A1). The rows between the legs bend like a rainbow (A2), the rows of the hip run diagonally into the crotch (A3). Pinch the waist, push the seat back (A4).
2. **Torso and neck.** Four rows up to the shoulder, then the ring closes to the neck.
3. **Shoulder.** Open the side (B1, B2). Close the upper half of the opening as a cap (B3), and let the arm start from the lower half at 45 degrees (B4). An arm stuck into a flat hole folds badly.
4. **Side view**, before anything small: back in, neck and shoulders back.
5. **Arms and legs last**, drawn out of their rings as straight tubes (C1). Add a ring only where the outline bends: three at the knee first (C2), then the calf, then the thigh (C3, C4). Look from above and from below too, or the inner side is forgotten.
6. **Stand-ins for hands, feet and head.** Only with them do you see that the shoulders are too wide or the arms too long (16). Correct the proportion now.
7. **Rings at knee, armpit and hip**, once the form holds.

With `loft(front, side)` you type all of this at once. Put the sections where the outline turns, not at even steps: top of the thigh, above the knee, the knee, below it, the widest calf, the ankle. Give the front and the side their own rows, because the calf moves back in one and out in the other.

**Lines that need an edge.** Collarbone, lower edge of the chest, border of the rib cage, navel, fold of the elbow, groin, middle of the back, edge of the shoulder blade, fold below the seat. Lay these edges first, then fill between them. A crease or a sharp fold later works only on an edge that runs along it (21).

## What cloth hides

- [`proportions.py`](../proportions.md#body) lays an average trunk and legs under the clothes of your sheet. Use it for hips and waist that no view shows, and pin what the sheet does show.
- Build shape and proportion of the body even when it is fully dressed. Leave out muscles and details (22).
- Only on a separate authorized LOW copy may you remove permanently hidden skin. Before you delete, look for gaps: a loose jacket, a skirt from below, a wide sleeve (65, 71). One studio keeps the elbow and makes it invisible, because the character also appears without the jacket (71).
- Under a glove, a boot or a tight suit nothing is left in the released model (58, 61, 71). Do this last, on the delivery copy. HIGH keeps its body.

## Look at these before you go on

| View | You should see | If not |
| --- | --- | --- |
| Front | The outer line of the leg waves once, the inner line dips above the knee | Move the two sections above and at the knee |
| Side | An S from neck to heel: back in, seat out, thigh forward, calf back | Shift the `side` rows. Leave the widths alone |
| Three quarters | Shoulder cap in front of the armpit, no flat board under the collarbone | The sections at the shoulder, `power` |
| Whole figure with head | Head, shoulders and hands in the proportion of the sheet | Correct lengths before any detail |
| Wireframe | Close rows at knee, elbow, armpit, seat, few between | [Joints](../game-mesh.md#joints) |
