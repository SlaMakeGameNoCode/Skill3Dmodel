# Hands and feet

For HIGH keep complete editable quad surfaces and preserve the hidden base. Triangle examples describe LOW exceptions only. Document exact faces and check deformation. Reserve full triangulation for a separate GAME copy. Follow [mesh policy](../workflow.md#mesh-policy) and the user's construction requirements.

For step 9, and for the loops of hands and feet in steps 15 and 16. Hands usually come from the [parametric body](../parametric-body.md). Use this page to judge and bend them, to build one by hand, and to lay a light mesh. `(18)` names the video a rule comes from, listed under [Sources](../pictures.md#sources). A letter and a number such as `B2` name a panel of the picture above it.

## The form of a hand

![The form of a hand](../pictures/09-hand-form.jpg)

A is the author's map over a game hand. Red: the arc of the knuckles and the arc of the fingertips. Blue: the three parts of the index finger, and how the finger thins toward its tip. Orange: both sides of a woman's finger draw together. Purple: the small patch that is lifted for a knuckle. Top right the hand from the fingertips.

- **The four fingers grow from an arc**, seen from above and from the front. From the tips they form a vault (B), and the thumb points far down from it, turned by almost 90 degrees (18).
- **Palm and the root of the thumb are thick.** Without these two masses the hand is a sheet of paper. From the side it is thick at the wrist and thins toward the fingers (18).
- **A woman's finger** is long, thin, straight and tapered, its nail longer than the tip. **A man's** is shorter, thick to the end, with bones and muscles showing (18, 22). C compares two women, one with longer and thinner fingers.
- **No finger is perfectly straight.** Turn one of them by about a degree, or bend the ring finger slightly (18, 65, 71).
- **At rest** the fingers curl a little and spread along the sides of the hand.
- **The back of the hand** rises in the middle and falls toward the little finger.

## The edges of a hand

![Edges of a hand](../pictures/09-hand-mesh.jpg)

| Place | Edges |
| --- | --- |
| Round a finger | 12. The opening in the hand has the same 12 (18) |
| Joint | Three rings that lie close on top and spread on the palm side (C). Straight rings pinch when the finger curls, B shows both. The middle ring may split into two on the palm side instead (65) |
| Between two joints | None on a woman (D3). Two on a man, for the bulge of the joint (D2) (64) |
| Behind the knuckles | Use a paired quad transition on HIGH. The triangle band in A is a LOW option away from bending creases. |
| Web between two fingers | A short curved strip of its own that can stretch when the fingers spread |
| Knuckle | Optional. A nearly square frame behind each finger, lifted very slightly (18) |
| Nail | A border with edges of its own, about 6 quads. The front edge is cut free, so that the nail stands out over the flesh (18, 52) |
| Wrist | 12 on the arm. Merge a few edges of the hand before it (16, 18) |

Folds of the joints and the shade beside a nail are mostly painted (54, 72, 75). A thin flat nail catches little light and gives no outline, so nails are raised (63).

## A hand built by hand

![A hand from two hexagons](../pictures/09-hand-order.jpg)

1. One hexagon is stretched and cut into a base with four openings, three walls between them (A1, A2). Draw it back to the knuckles and pinch the back edge of each wall to a point, which becomes the web (A3).
2. Draw out the palm, thicker toward the wrist. Open a hole at the side for the thumb. Subdivide once, round the back and the palm, then apply. Each opening now has 12 edges.
3. Build **one** model finger from the second hexagon, with nail and joints, until it is right (B). Correcting it after copying means correcting five.
4. Copy it, scale each copy, place all of them before their openings on the arc. The thumb keeps only its first joint, the little finger loses one ring.
5. Bridge finger and opening (C), take out the ring at the join and cut a new one. Relax the web until it is round (D).
6. Turn the thumb on its side, turn it outward, then down. Merge four edges at the corners of its opening and bridge it (E).
7. Join the wrist, then look again. Parts that were good alone look wrong together, so there is always one more round (18).

## A foot

![A foot, form and counts](../pictures/09-foot.jpg)

**LOW example.** A is a game foot with the author's counts: 12 or 13 round a toe, 22 round the middle, 18 above the ankle bone, 17 at the top. The red frame marks the band of triangles behind the toes.

- **The toes grow from an arc** from above and from the front (C). The big toe is longest, the others get shorter. The little toe is much the smallest and turned most (19, 87).
- **Gaps between toes are narrow.** The tips may touch (19, 24).
- **The height of the heel follows the shoe.** A foot in heels stands on toes and ball in one flat plane, with a strong arch. A bare foot lies nearly flat (19, 72, 75).
- **The heel is round.** Give it a few more rows across than the back of the foot. The ankle bone is a small square pulled out, higher on the inner side.
- **LOW only.** **Toes are dense, the back of the foot is sparse** right behind them (D). Each gap has its own small group of triangles. The sole is left coarse (19, 63, 72).
- **The bones on the back of the foot are painted**: a light stripe from every toe, soft shade between them (B). The mesh does not carry them (19, 75).

![A foot from two hexagons and an octagon](../pictures/09-foot-order.jpg)

The same way as the hand: a hexagon cut into five places for the toes, merged to three behind them (A1, A2), drawn back and arched (A3, A4). An octagon for the ankle is joined to it, a strip drawn down for the heel, the sides closed (B). Two more rows across the heel (C1), the ring of the shin and the ring of the foot kept apart at the front of the ankle (C2), the ankle bone pulled out (C4). Then one model toe, copied five times.

Closed shoes hide all of this. Then build the foot as a plain block that fills the shoe, or leave it out of the light mesh (58, 61, 71). An open shoe needs only the toes that show (58).

## Look at these before you go on

| View | You should see | If not |
| --- | --- | --- |
| From the fingertips | A vault of four, the thumb below and across | Turn the thumb, lift the middle fingers |
| From the side | Thick at the wrist, thin at the tips, a swelling at the root of the thumb | Thicken the palm, not the fingers |
| Back of the hand | Fingers side by side as drawn, tips on an arc | Spread and curl in the pose of the hand |
| One finger bent to 90 degrees | A clean fold, no skin pushed through | Spread the rings on the palm side |
| Foot from above | Toes on an arc, shrinking to the little one | Move the roots, then scale |
| Foot from the side | Heel round, arch lifted, toes and ball in one plane | The sections at heel and arch |
