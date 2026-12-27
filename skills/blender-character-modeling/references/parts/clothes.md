# Clothes, shoes and accessories

For HIGH keep complete editable quad surfaces and preserve the hidden base. Triangle examples describe LOW exceptions only. Document exact faces and check deformation. Reserve full triangulation for a separate GAME copy. Follow [mesh policy](../workflow.md#mesh-policy) and the user's construction requirements.

For step 10, for the folds of step 12, and for these parts on a light mesh in steps 15 and 16. The functions are in [Clothes and shoes](../build-parts.md#clothes-and-shoes). `(28)` names the video a rule comes from, listed under [Sources](../pictures.md#sources). A letter and a number such as `B2` name a panel of the picture above it.

## Layers

![Layers of an outfit](../pictures/10-layers.jpg)

- **An outfit has four layers**: the base that covers the body, one or two more pieces of cloth over it, painted shade and folds, accessories (C). With the base alone a lead character looks like an extra (28).
- **Start with the biggest piece.** Look at the whole figure in three or four plain colors before any detail (B). Is the outline in one flow, and where is it empty? Accessories go into the empty places, with room between them (28).
- **Every piece of a finished design is two layers or more**, then belts, buckles and pockets on top (A) (57).
- **Small and flat is painted, big or thick is built** (D). The little flower button stays flat when the figure turns, the round ones show their edge (28).
- **A small difference between left and right is enough** (61, 65).
- **Gather the detail in a few clusters** and leave calm areas between them (65, 76).

## Paint it or build it

| Build it | Paint it |
| --- | --- |
| What changes the outline: the edge of a frill, a cuff, a buckle, a bow, studs, the teeth at the rim of a sole (59, 61, 84) | Seams, stitching, the teeth of a zip, eyelets, prints, scratches (57, 59, 84) |
| A fold that breaks the outline or has to catch a rim light (27, 65) | Shallow folds, small creases, the pleats of a flat skirt (26, 65, 73) |
| Thickness at an open hem, collar, sleeve | The weave of the cloth, quilting, knitted ribs from afar |
| Whatever moves apart from its ground | Jewelry that lies flat on skin (41, 75) |

## Tight clothes

![Tight clothes on the mesh of the body](../pictures/10-tight-cloth.jpg)

- **Tight cloth is the body, moved outward.** Copy the faces of the body, push them out along their normals and close them, or on a light mesh draw the garment straight on the body and lift only its edges (A) (28, 29, 35). With the bundled functions that is `swollen(part, amount)`.
- **Both edges of a strap lie on edges of the mesh** (A1, A2), and the rim of a glove is drawn out for thickness (35).
- **An opening or a flap** is a strip pushed out on one side only. **Cloth that bulges over a belt** is one ring made larger (B2) (29).
- **Where a band presses in** (C): close rows along both of its edges, the ring under it smaller, one more ring above and below that swells out. Flesh and soft cloth both do this (36, 75).
- **A sleeve of one layer needs a plug.** The back of a face is invisible in a game, so you look through the coat. A small dark fan inside closes it (D) (35).
- **Collar, cuffs and hem** keep their form under a subdivision only with a crease or a close second row (27).

## Folds

![Folds](../pictures/10-folds.jpg)

**Few folds, where the cloth collects**: above a cuff, at the elbow, at the waist under a belt, in the armpit, behind the knee. A real one needs three things (A): the outline breaks, a few thin lines, and a tapered shade beside each line (27).

- **A ring fold** where heavy cloth sags on a cuff (B): move one ring up, add a ring below it and widen it, shrink the ring above and pull it down along gravity (27).
- **A short fold**: cut one wavy line across the quads from vertex to vertex, pull it out, push the vertices above it in (27).
- **The rows follow the fold.** On the sleeve in C the quads run along bulge and crease, so light and shade run there too. The flat front has a wide even grid (65).
- **Hanging cloth** (D): narrow folds at the top that open toward the hem, and a hem that waves with them. A few big folds, not many small ones (60).
- **Left and right folds differ** (26, 73).
- Pleats of a skirt are cut into the mesh only when the hem shows them. Otherwise an even grid carries painted, staggered pleats (65).

In HIGH, type a fold as an extra section pair in `tube`, or as a row of points in `cloth`. What stays shallower than a few millimeters comes with the projected colors.

## Frills

![Frills](../pictures/10-frills.jpg)

1. Draw the fold from above as a line that doubles back on itself like an S, two or three times (C1, C2).
2. Raise it to a sheet (D1). For a skirt start from a circle and fold one half, mirror it.
3. Make the upper edge narrower, at a waist a plain circle. The folds stay at the hem.
4. Curve the hem, add level rows above it (B1 to B3).
5. Give it a thin edge (B4). The hem shows as an S with thickness (D2) (76).

A frill that shows its other side (A) has its rows close together along the rolled edge and wide between two folds. Change size and number of the frills from layer to layer, or they look copied (57, 61).

## Lace, veil, torn edges

![Lace, veil, torn edges](../pictures/10-lace.jpg)

- **Build only the sheet, draw the threads.** A veil is a coarse grid with a texture that is clear between the threads (A). Building every thread costs days and cannot be rigged (83).
- **The mesh reaches a little past the drawn edge** (C). Slits, notches and frayed ends lie in the texture, each strip is about two quads wide. A frayed stripe can be a strip of its own on top (82).
- **Lace.** Keep the visible border and skin separately inspectable on HIGH. Match every corner and test the moving arm. On LOW a shared surface may work if the brief allows it and the outline stays sharp (83).
- **A piece of lace on the body** gets its own sheet cut close round the pattern, with its rows in line with the rows under it, so that both bend alike (55).
- In HIGH, veils and lace are a `cloth` or `plate` with its outline, the pattern goes to the texture.

## Shoes

![Shoes](../pictures/10-shoes.jpg)

1. **Sole first**, as a grid seen from above, a little wider than the foot all round (A1). Bend it along the arch (A2).
2. Draw it down for thickness, the heel out of its rear part (A3).
3. Raise the side walls, then toe cap, straps, tongue (A4) (49).
4. Panels, laces, buckles, bows as parts on top. On the boot in B the laces, hooks and the bow are real, the violet patches, the stitches and the dark leather are painted (59).

- **The sole bends in one direction**, so it needs few edges across (64). Its upper edge has few vertices, its lower edge many for the teeth, fans join the two (C). The teeth sit only at the rim, the middle is flat (59).
- **The upper part of a boot is sparse**, dense only at the toe and at the laces (59).
- **The mouth of a boot** gets extra vertices from two fans, so that its edge stays round (D) (76).
- **A heel leaves a gap under the arch.** Mark the points that touch the ground before you shape the rest (75).
- **An open shoe has to hold.** With one strap at the toes it needs another round the ankle that joins the heel (69).
- The foot inside is left out or cut short when no gap shows it (58, 61, 71). See [Hands and feet](hands-feet.md#a-foot).

## Armor, metal, fur

![Armor, zips, studs, fur](../pictures/10-hard-and-fur.jpg)

- **Armor**: the edges follow the rim of each plate, the main form is built, the small grooves are painted (A) (61). Overlapping plates grow out of one tube: widen a ring, add one right above it and pull it down over the first (28). A machine part that never bends needs no rings at its joint (79, 85).
- **Belts**: studs, buckles, skulls are closed solids. Eyelets and the teeth of the zip are in the texture (B) (84).
- **A zip** is one smooth strip (C) (57, 59).
- **Chain**: one link from a ring of 6 by 3 segments, a second turned by 90 degrees, the pair repeated along a line (28).
- **Ornaments made of many pieces** are closed solids pushed into each other. Joining them costs work and gains nothing, because they move as one (76).
- **Fur**: a plain base form, and on it many small cards of two triangles, laid along its edges like shingles, with a clear texture (D). Tail and ear tufts use longer cards (70, 75).
- **Two layers of clear cloth** such as a glass sleeve over an arm cost extra care later, because neither may cut through the other (86). Give both the same rows.

## Look at these before you go on

| View | You should see | If not |
| --- | --- | --- |
| Whole figure in plain colors | One flowing outline, calm areas between clusters | Move or remove an accessory |
| Three quarters | Coat, collar and belt stand off the layer below, straps press in | `swollen`, one more ring at the edge |
| Into every sleeve, collar and hem | Lining or a dark plug, no view through the figure | A lining, `thickness`, a plug |
| Behind every bag and belt | Cloth without dents that the sheet does not have | Lay the bag outside, leave the cloth |
| Hem from below | The hem waves with the folds | Points of the last row |
| Shoes from the side | The sole touches the ground at toe and heel, a gap under the arch | Heights of the sole |
