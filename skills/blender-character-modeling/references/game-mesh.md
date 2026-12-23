# The mesh of a game character

How studios spend their edges, measured on released game models. Read it at step 14, before you plan LOW, and keep it open through steps 15 to 17. It also carries a second way to work: build the light mesh directly, from counts. The conversion from HIGH is in [Low-poly optimization](low-poly-optimization.md).

`(41)` names the video a rule comes from, listed under [Sources](pictures.md#sources). A letter and a number such as `B2` name a panel of the picture above it. The counts were read on one modeler's screen or counted on the picture. Take them as a starting point and count again on the reference mesh when you have one.

## Where the edges go

![Dense and sparse areas](pictures/14-density.jpg)

1. **Dense in the face and wherever something bends, sparse everywhere else.** Forearm, thigh, shin and the bone between two knuckles are nearly empty. Face, chest, buttocks and joints are not (16, 17, 41).
2. **The face gets more than its share**, because cameras come close to it. Doubling the edges at lids, nose and lips costs under 100 points. Without them a closed lid and the line from forehead to nose break into straight pieces (81).
3. **Hard things take any mesh.** Armor, soles, buckles and wings that never bend may have long thin faces and loose shells pushed through each other. They move as one block (75, 79, 87).
4. **Soft things that hang or stretch** have even quads along their length, denser at the bend.
5. **An edge lies on every sharp color border**: lips, the stroke of the nose, straps, the hem of a stocking, lace on skin. The border stays sharp in a close-up, and the drawing does not smear when the part moves (29, 35, 36, 74, 83).
6. **Straight, clean rows on every outline.** On a light mesh they decide whether the silhouette is smooth when it turns (79).
7. **Style does not come from the mesh.** Proportion and form do. A clean mesh can still carry an ugly face (43, 47).

| Panel | Shows |
| --- | --- |
| A | A whole body. Rings gather at the knee and the toes, thigh and shin are almost empty |
| B | Two ways to leave a dense patch. B1 carries the dense rows on over the hip. B2 closes them beside the buttocks, with triangles that run along a strap |
| C | The author's circles round the dense areas, face and chest, and the wide grid of the belly |
| D | The line of the mouth is a strip of faces whose edges lie where the ink ends. It stays sharp open (D2) and pulled into a grin (D3) |

## Change the count

![Patterns that change the count](pictures/15-patterns.jpg)

A dense face on a sparse body needs places where rows end. These patterns do it:

| Pattern | Use it for | Panel |
| --- | --- | --- |
| **One edge to two.** A point in the middle of one side of a quad, joined to the two corners across. A new column runs on from it | Round the socket, jaw to cheek, the kneecap, any single extra column (03, 54) | A, G |
| **Halve a whole border.** The same in every quad of a row, a zigzag | Forehead to skull, face to the side of the head, hand to forearm, toes to foot (03, 18, 19) | B |
| **Turn a band**, quads only | Round the shoulder blade, from the brow ridge into the nose (02, 54) | C, F |
| **Row and column end in one point**, quads only | The corner of a denser patch, such as chest or buttocks (54) | D |
| **Fan** | A soft nose tip, the ear, the corner of a boot, a jag in lace, the skull under the hair (01, 63, 76, 83, 87) | E |

- **Place them where nothing bends or nothing shows**: beside the hip, right under the chest, on the middle line, under hair, inside a pattern of the cloth (16, 17).
- **Collect them** in one narrow band. Triangles spread over a surface block every later loop cut (03).
- **Bring them in last**, after the final subdivision and after every ring is cut. A triangle that goes through a subdivision turns into three quads and bends the rows around it (17).
- **To double:** split the edge first, then cut from the corners. **To halve:** cut the triangles first, then dissolve what is left over. No vertex moves, so the form stays (03, 54).
- **Triangles are allowed.** On cheek, mouth and lids they deform well in released games (17, 79, 81). Quads matter while you still cut rings. **Faces with five or more corners are not allowed.** A cut that starts and ends on an existing vertex never makes one (03).
- **A denser patch**, such as a chest: select it, hide the rest, cut rings, even them out along and across, show the rest again, then clean the border, where every new ring has left a face with five corners (17).

## Counts to start from

| Ring | Edges on the finished mesh | Source |
| --- | --- | --- |
| Finger, toe | 12. The first cage has 6. A big toe 15 | 18, 19, 63 |
| Wrist | 12 | 16, 23 |
| Upper arm | 12 | 16 |
| Middle of the foot, above the ankle, top of the ankle | 22, 18, 17 | 19 |
| Leg | 14 to 16 | 16, 19 |
| Waist | 24. The first cage has 12 | 16 |
| Neck | 12 on one head, 16 on another body, 20 on older ones | 03, 07, 16 |
| Eye socket | 14 to 24. The first cage has 8 to 10 | 01, 04, 41 |
| Iris | 16 to 32, 24 is usual | 01, 04, 09 |
| Rim of the ear | 14 | 03 |
| Fingernail | About 6 quads | 52 |

| Whole character with hair and clothes | Vertices | Triangles | Source |
| --- | --- | --- | --- |
| Light: Genshin Impact, Zenless Zone Zero, Duet Night Abyss | 23,000 to 40,000 | 38,000 to 52,000 | 17, 41, 80 |
| Heavy: Wuthering Waves, Endfield | 66,000 to 78,000 | 85,000 to 101,000 | 19, 41, 57, 64, 86 |
| Very heavy: Silver Palace | 250,268 | 366,346 | 61 |

| Part | Vertices | Triangles | Source |
| --- | --- | --- | --- |
| Front of a face | 897 | 1,550 | 02 |
| Face with lashes, brows, ears | 1,623 to 2,412 | 2,946 to 4,548 | 01, 80 |
| Body with hands and feet, no head | 5,212 | 10,386 | 16 |
| One hand | 1,218 | 2,418 | 18 |
| One foot | 1,019 | 2,022 | 19 |

Two parts that are joined need the same number of vertices in both rings. Decide the counts of neck, wrist and ankle first, then build both sides to them. Merge a few points on the denser side when they differ (16, 18, 19, 20).

## Joints

![Rows at the joints](pictures/17-joints.jpg)

A joint folds on one side and stretches on the other. The rows follow that: **close together on the side that stretches, spread on the side that folds.** Two ways are in use, and both work (41):

- **More rings** (A, heavy models): rings are added at armpit, shoulder and knee.
- **Shaped quads** (B, light models): few rings, but the quads follow the bones, such as a pointed patch of 12 faces at the elbow (B2) and edges round the kneecap (B3). The author guesses that the rig helps here.

**Which to start with.** `loft` builds four even rows across the zone in which the weights blend, and [a test on one character](low-poly-optimization.md#bend-before-you-bake) held elbow and knee with them. Begin there. When the joint pinches, gather the rows on the stretching side and spread them on the folding side by hand. [bend_check](tools.md#compare-both-versions-in-motion) shows which of the two holds better on your limb.

C is a knee from the side, its front to the right: the rows meet in front and spread behind. D is the diagonal band of the hip.

![Shoulder, armpit, back, buttocks](pictures/17-shoulder-back.jpg)

A1 shows the rings that open from the armpit to the shoulder. The arm goes up and the armpit does not break (A2, A3). A4 is one more ring round the shoulder of the author's own body. B left is the row from under the chest into the armpit. C is the fold below the buttocks, and the back, where columns end in triangles and the mesh gets sparse.

| Joint | Rows |
| --- | --- |
| Finger | Three rings that meet closely on top and spread on the palm side. No ring between two joints. Three straight rings pinch and cut into each other when the finger curls (18, 54, 65). A man's finger takes two more rings between the joints (64) |
| Knee | Dense in front, merged behind, where only a few rings are left (16, 41). The kneecap may get a small patch of its own that ends in triangles (54) |
| Elbow | As the knee, or one pointed patch (41) |
| Hip | One diagonal band from the side of the hip down to the crotch, on both sides of the fold. Below it the rows of the thigh are level again. Slanted rows on the front of the thigh fold badly (16, 17, 21) |
| Belly | Rows sag in a U and run into the diagonal of the hip (17) |
| Buttocks | One column along the cleft, which also holds the form when the legs part, two close rows in the fold below (16) |
| Shoulder and armpit | One closed ring round shoulder and armpit, one to three more at the armpit. One row runs without a break from under the chest into the armpit. The arm leaves the body through a cap at about 45 degrees, not from a flat hole (16, 36, 71) |
| Shoulder blade | A band crosses the back and turns up along the edge of the blade, all in quads (54) |
| Chest | An outer ring that follows the form, a square grid inside it (16, 21, 54). Rings that all meet in one point waste edges and leave a bad center (21). A flat chest takes the grid alone (22, 79) |
| A strap or stocking that presses in | The hem follows the drawn line of the stocking, not a level ring, with a few close rows, so the flesh can swell above it (74) |

**Rest pose.** An A pose lies in the middle of what an arm does, so the shoulder is stretched least. Bend the elbow slightly, let the hand hang loose, lift the heel a little for a heeled shoe (21, 22). When the user or the reference asks for a T pose, keep it and add the rings at the armpit.

## Build light from the start

![From a coarse cage to the finished mesh](pictures/15-coarse-to-final.jpg)

The videos leave out sculpting. The modeler builds a very coarse cage, subdivides once and repairs by hand, and finds it as good for a drawn body as sculpting and retopology, with less work (16, 17, 41). Both ways reach the same quality, and studios mostly sculpt first (45). Use this way when the user wants a light mesh without HIGH, or when a part of LOW has to be made anew.

A is a face: the coarse cage under a subdivision, the same applied, then rings taken out of the cheek and one added round the lips. B is a body: coarse, applied, one ring added at the armpit without touching anything else. C goes the other way and takes a studio's hip back to its cage.

**Begin from a finished body or head of your own** when you have one of the same build. The author's latest character reuses both (45).

1. **Count on a reference mesh.** Take a released model of the same kind. Read the edges of a ring round a finger, the wrist, the neck, the socket. Read how many lie between eye and nose and between nose and lip (41).
2. **Halve every number** and build the part with that few edges. Only what the form cannot do without: elbow, knee, buttocks, lips, nose, sockets. Keep the quads square and even. With so few points every proportion is still one move away, so settle height, waist and limbs now (16, 41).
3. **Crease what has to stay sharp**, such as the slit of the lips, the open rims and the edge of a brow. Then subdivide once and apply (01, 41).
4. **Take out what is too much.** Dissolve a ring on the forearm, thigh, cheek or forehead and slide its neighbors until they are even. Check for faces with more than four corners after each one (10, 41).
5. **Add what is missing**: rings at the joints, kneecap, navel, collarbone, shoulder blade, the second row of the lips. They come after the subdivision, because the coarse cage gets tangled by them (41).
6. **Triangles last.** Then the patterns above.
7. **Put every part together early**, with stand-ins for hands and head. Wrong proportions show only then (16).

To learn how a downloaded mesh was made, undo it the same way: select every second ring in both directions, dissolve them, merge what is left over. A hip came back to 33 faces with one triangle, and that cage could be rebuilt from a single vertex (17).

**Reading a downloaded mesh.** It has been cut into triangles for the engine, and joining them back into quads goes wrong in places (16, 52, 79). Do not take the result for the studio's quads. A studio also cuts some quads itself to choose the diagonal (79). One linked UV island shows where the studio put its seams (41). Such a model is for measuring. Build your own mesh, and do not copy theirs into the user's asset.

## Compare with a reference mesh

- Set the reference **beside** yours, at the same size and angle, not over it. Overlay it only to find the difference, then move it away and correct (43).
- Read four things off it, one after the other: where the edges run, how dense they are, the form, the proportion (51).
- Name one difference at a time: too dense here, this row turns down there. Correct it, look again (02, 43).
- When the front fits, the side can still have five places that do not (02).
- Give every area a plain color of its own from the beginning. A gray block hides mistakes (04).
- Try a change of form as a shape key with a slider, so that you can stop at the right amount and mix several (43).

## Checks on the light mesh

- [ ] The rings at finger, wrist, neck and ankle match on both sides of each join.
- [ ] No face has more than four corners. Every triangle belongs to a pattern above and lies in a calm or hidden place.
- [ ] No row stops in the middle of the cheek, thigh or back.
- [ ] An edge lies on every sharp color border.
- [ ] Each joint is close on the stretching side and open on the folding side.
- [ ] Bent to its limit, no joint collapses and no skin cuts into itself. [bend_check](tools.md#compare-both-versions-in-motion) compares it with HIGH.
- [ ] Merge by distance, outward normals, no open edges apart from planned ones (11).
- [ ] Before export: modifiers applied on a copy, hidden parts removed, the number of materials settled (51).
