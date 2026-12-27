# Hair

For HIGH keep complete editable quad surfaces and preserve the hidden base. Triangle examples describe LOW exceptions only. Document exact faces and check deformation. Reserve full triangulation for a separate GAME copy. Follow [mesh policy](../workflow.md#mesh-policy) and the user's construction requirements.

For step 8, and for the hair of a light mesh in steps 15 and 16. The functions are in [Hair](../build-parts.md#hair). `(11)` names the video a rule comes from, listed under [Sources](../pictures.md#sources). A letter and a number such as `B2` name a panel of the picture above it.

## Masses first

![Masses and layers of hair](../pictures/08-hair-masses.jpg)

- **Any hair is two forms**: a cap over the skull, and long blocks that grow from its rim (A left). Find both on the picture before you count locks (11).
- **Big, then medium, then small.** Big locks may be the same on both sides. Medium and small ones break the symmetry: another size, another height, one that crosses the middle of the back (A right) (11, 41).
- **Long hair stands away from the body**, seen from behind and from the side (A middle). It leaves room for neck, shoulders and back. A ponytail is pushed away from the back too (11, 64).
- **Read the tiers.** A short tier over a long one is two trapezoids (B) (67). Straight hair cut at one length gets a second, shorter layer of ends above the first (65).
- **The crown has volume.** Drawn hair stands high over the skull. Under a hat the hair is made smaller, not the hat bigger (84).
- **Every group ends at one spot.** Either all roots meet in a whorl on the crown, which looks round from above (D), or they sink into the head along the parting, which leaves a groove (13, 61, 63). The locks of a fringe meet at the parting (C).

## One lock

![One lock: form, tip, side lock](../pictures/08-hair-lock.jpg)

A lock starts as a strip two quads wide (A1), its border sharp (A2), thinned toward the tip (A3). The root bends back into the head and gets thin (A4). **The middle column is pushed forward (A5), or the lock is flat when the head turns.** A6 is the result (14).

- **Section.** A flat bean, hollow on the side of the head (13).
- **Width along the run.** Thin at the root, widest in the upper half, narrow at the tip. Swell it in the front view and in the side view (11, 13).
- **Tips differ.** A point, a straight cut, a curved blade. Two neighbors with the same tip look like a comb. Split a wide lock near its end into two points of different length (C) (11, 14).
- **A twist turns round the axis of the lock**, starting at its root. A curl needs many more rows where it turns than where it runs straight (11).
- **Two or three small locks** that grow out of a big one finish a hairstyle (B) (14).
- **Some locks bend against the general flow**, and one grows from a higher spot than its row (11).

With `band`, type the two edges so that they cross neither the root nor each other. Then give the depth of the middle, because that is what stands out at three quarters.

## Around the head

![Hair from above and from inside](../pictures/08-hair-around.jpg)

- **From above the outline is a circle.** A lock that sticks out (A2) is pulled in or turned until the ring is even (A3). All roots point to the whorl or the parting (13).
- **Work from the front to the sides, then to the back.** One single lock closes the back where both sides meet (13).
- **Layers take turns**: one lock on top, the next below it. Do not let many locks cut through each other at the same spot and height. A little overlap is fine (13).
- **Locks inside.** Add a few on the inner side of the back hair and one beside each cheek, so that no scalp shows from below (C) (11).
- **The forehead counts even under a full fringe**, because it sets the outline of the head (76).
- **At three quarters** the fringe is often too flat and the back too big. Push the middle of the front locks out and make the back smaller (14).

## Hair as one closed mesh

Most hair in current games is one closed mesh, which is easier to rig, to unwrap and to export (11, 41). In HIGH keep the locks separate. They are easier to move, and a joined lock is hard to correct (11). Build the closed mesh for LOW, or when the user asks for it.

![Hair as one closed mesh](../pictures/08-hair-order.jpg)

1. **Cap.** A cube subdivided three times and cut in half gives a cap without a pole (A1). Draw its rim down, split it along columns into locks, give them thickness inward (A2, A3). One ring marks where the cap ends and the locks begin (A4).
2. **Lock.** Four pieces first, the bottom merged to a tip, the middle swelled. Then 10 to 20 rows per piece, more at the tip. Twist, then bend by hand (B1).
3. **Join.** Open the face where the lock will sit, bridge ring to ring, take the ring of the join out and cut a new one (B2, B3). The columns of the cap now run on into the lock.
4. **Fringe.** A block two quads wide that follows the forehead (C1, C2), its lower part split into two tips (C3, C4).
5. **Side lock.** Remove one face of the parent, build a small mouth there, grow the new lock out of it (D). A copy of the faces along the parent's edge makes a branch that already follows its curve.
6. **Where to cut the cap** (E): one line divides front and back, one divides fringe and sides.
7. Keep front half and back half apart until the end, so that one can be hidden while you check the other from inside.

## Edges of finished hair

![Edges of finished hair](../pictures/15-hair-mesh.jpg)

| Place | Edges |
| --- | --- |
| Cap | Even quads. Only the lower half splits into locks (A, B) (53, 67, 82) |
| Between two locks | The gap closes in a point on the cap (A right) (11) |
| Lock | Columns run from root to tip. 2 to 4 wide in front (13, 54). Straight parts have few rows, twists many (79) |
| Border between two locks on the cap | A sharp edge along it (B) (82) |
| Parting | An edge on the drawn line of the parting, also when it is a zigzag (54) |
| Tie of a ponytail | Rows of the cap run into the point of the tie. The tail is a piece of its own that plugs in there, because the two never move apart (C) (54) |
| Fringe | Flat locks cannot carry an outline shell. Paint their outline (54) |
| Skull under the hair | Keep the whole quad skull for HIGH. Remove hidden skin only on an authorized LOW copy after testing every angle and motion. |
| Clusters of beads or ends | Separate closed pieces pushed into each other. They move as one (76) |

Seen on finished hair: 10,119 vertices for a long style (11), 12,595 for fringe and side locks, 1,015 for a cap and 11,052 for a ponytail of one heavy model (64), 45 for one lock of a fringe (82).

## Braids

![Braids, from cheap to closed](../pictures/08-braid.jpg)

| Kind | How | Use |
| --- | --- | --- |
| Tube | One prism whose edges are narrowed by turns (A) | A thin braid that is never close (82) |
| Lumps | Every lump a smooth swelling, strands and ribbons in the texture or as separate bands (B) | The usual braid (84) |
| Closed links | One link built from a seven-sided cylinder, mirrored, turned over and repeated with merged ends (C). Two strands meet in one shared line of edges and do not cut through each other (D) | A close-up braid (12) |

A braid ends in a ring, a bow or a bead, then a tuft like a brush. Its root opens to an oval and joins the cap with the same number of edges on both sides, 24 in the example (12).

## Look at these before you go on

| View | You should see | If not |
| --- | --- | --- |
| Above | A round outline, roots to one spot or one line | Turn or pull in the lock that sticks out |
| 30 and 60 degrees, both sides | No skin between two locks, a fringe with volume | `tuck` for the lock below, more `depth` in the middle |
| Behind | Wide locks of different size, tips that curl as drawn, no row of equal spikes | Type fewer, wider locks with their own tips |
| Side | Hair clear of the shoulder, the ear as free as on the sheet | Move the lower half of the lock out |
| Below | No scalp, no open back sides | Locks inside |
