# Normals, seams, triangles and paint of a game character

For steps 18 to 21 on a drawn character. [Surfacing and delivery](surfacing-and-delivery.md) has the general workflow for texture sets, transfer and checks, this page has where to cut and what to look for. `(25)` names the video a rule comes from, listed under [Sources](pictures.md#sources). A letter and a number such as `B2` name a panel of the picture above it.

## Normals

![Normals decide where the shadow falls](pictures/18-normals.jpg)

A cel shader turns the smallest change of direction into a hard edge of shadow. A drawn face has few shadows, so its directions have to be few and calm too (39).

| Part | What the videos do | Panel |
| --- | --- | --- |
| Face | All points of the front look straight ahead. The border of the face looks sideways, so the shadow side is one clean strip. Only the side of the nose, a small patch on the lid and one on the cheek get a slanted direction of their own | A, left before, right after |
| How | Four small planes in the mesh of the face: front, side, side turned a little forward, front turned a little inward. Copy the vector of one of their points, paste it on the chosen points, delete the planes at the end | C1 from above, C2 (39) |
| Middle line | Apply the mirror first, then paste the front direction down the middle, or a broken streak runs through the face | (08, 39) |
| Hair | Either its own normals, one stripe of shadow per lock, or the normals of a smooth ball laid round the whole hair, one shadow for the whole head | B (13) |

- The mesh has to offer the shape of a shadow. A ring round the nose and a small patch on the lid and on the cheek carry the edges of light. The outer ring of each pair is the visible edge, the inner ring holds the changed normal (08, 39).
- **Moving points in edit mode turns their normals.** Paste them again after every change of form and after a shape key of the mouth. Keep the left and the right half of the face as vertex groups for that (08).
- Correct the form first. Clean normals hide a bad cheek from the front and show it at three quarters.

## Where to cut

**A seam divides what is seen from what is not**: front from back, top from sole, face from skull. Mark it while the part is being built, before mirrored or repeated copies are made, because a copy carries its seams along (11, 24).

![Seams on body, arm, leg, hand, foot](pictures/19-seams-body.jpg)

| Part | Seam | Panel |
| --- | --- | --- |
| Head | The ring that parts the face from the rest of the head. One around each ear, one at the foot of the neck | (03, 08, 10, 42) |
| Torso | Rings at the armhole, under and around the chest, the waist and the top of the thigh. A flat or male chest needs no ring | A (25) |
| Arm | Ring at the wrist. One line along the inner side | B left (25) |
| Leg | Straight rings at thigh and ankle. One line along the inner side | B right (25) |
| Hand | One line along the side of every finger, through the webs and around the thumb. It parts the back from the palm. A ring around every nail, and one below a long nail | C (18, 25) |
| Foot | One closed line that parts the sole from the top, so the ball of the foot is not cut across. A ring around every nail | D (19, 24, 25, 41) |
| Shirt, dress, coat | One line down each side from the armpit to the hem, a short one at the back of the collar | (26) |
| Iris | Its outer ring | (09, 53) |
| Upper lash | The edge between its lower and its upper half, so that each gets its own color | (53) |
| Braid | The open ends and two lines that join them | (12) |

![Seams on hair, the face laid flat](pictures/19-seams-hair-face.jpg)

- **Every lock gets a ring at the root and one line down each edge**, closed at the tip (A1). The front and the back become two strips. The back lies in shadow and is painted darker, or all backs share one dark patch (11, 42).
- **A branch** gets a ring where it leaves the parent lock (A4). On a lock one quad wide choose the edges, not the points, or every cross edge becomes a seam too: A2 is right, A3 is wrong.
- **Read the result.** All seams there: two strips per lock. A seam missing: a round lump and a thread (B).
- **Face.** One island without a cut, eye holes open, upright and in the middle of the picture (C, D middle). Turned or off center is no use for a shadow texture that is mirrored with the light (D left). With the mirror not applied only half a face is there (D right) (37). The UV map for the paint may be another one than the map for the shadow.

## Layout

![Layout of body and hair, two faults](pictures/19-uv-layout.jpg)

- **Apply scale and rotation before unwrapping** (25).
- **Straighten what is long.** Hair locks stand upright with the tips down, so a strand is one vertical line in the paint (B) (13, 57). Striped cloth gets both side edges straight, so the stripes meet at the seam (26). Straightening has a price in stretch, so other parts keep their own shape (A).
- **Mirror hands, arms and legs, not the torso.** Two mirrored halves share one area. Belly, back and cloth folds look better with light on one side only, so unwrap the torso whole when they will be painted (25, 60, 72, 73). A face with a shadow texture is never mirrored either (37).
- **Stack locks of the same size** on one strip. Turn a lock that runs the other way first (13).
- **Size follows attention.** Iris very large, face large, soles and hidden faces tiny. Hands, feet and nails share one scale (25, 65, 72).
- **Leave room between islands** for the bake margin.

| You see | It means | Do |
| --- | --- | --- |
| Two islands on top of each other (C left) | A seam does not close its ring | Find the gap and close it |
| An island that shrinks into one point (C right) | A seam is missing altogether | Add the ring or the line along the part |
| Many points crowded in one corner | The part was cut in the wrong place | Move the seam so that the quads spread evenly |

## Triangles

![What triangulation keeps and loses](pictures/20-triangles.jpg)

- **The quad cage is the master.** Once everything is triangles, no command brings the old edges back: A1 is the mesh, A2 is triangulated, A3 is joined again by Blender. The zigzag on the cheek has lost edges and some quads are bent (79).
- **Choose the diagonal where it shows.** Split a quad by hand along the form at the jaw, the cheek and beside the mouth (A4). The engine picks any diagonal for the others (79).
- **Cleaning a mesh that came as triangles.** Join them, then look along jaw, lids and lips. Where an edge stands across the flow, cut the right one and dissolve the wrong one (B1 to B3) (64).

## Paint

![Skin, knee, iris, lips in layers](pictures/21-paint.jpg)

The shader makes the hard shadows. The texture stays soft and quiet (25).

| Part | Order | Panel |
| --- | --- | --- |
| Skin | Occlusion baked, tinted from red to skin color, multiplied with a soft gradient from top to bottom, then a little skin color over it | A (25) |
| Knee, elbow, collar bone, back | Soft shadow, erase its border, two short strokes, a touch of blush, one point of light | B (25) |
| Iris | Dark border and dividing arc, dark upper half and light lower half, slanted stripes, light patches | C (53) |
| Lips | Pink in the middle, a dark dot in each corner drawn inward, joined and erased thin in the middle, one point of light on the lower lip | D (06) |

A line that no outline shell can draw has to be painted: tip of the nose, slit of the mouth, border of the brow, flat locks of a fringe. Make it as thick as the outline beside it (06, 52, 54).

Letters and logos on a mirrored part read backwards on one side. Look at both sides before the export (78).

## Look at these before you go on

| View | You should see | If not |
| --- | --- | --- |
| Checker on the model | Squares of the same size on arms and legs, larger ones only where you chose it | Scale the island |
| Layout | Upright locks, an upright face in the middle, nothing on top of anything by accident | The table under [Layout](#layout) |
| Light moved around the head | One clean border of shadow on the face, a small triangle at the nose | Paste the normals again, middle line last |
| Triangulated copy beside the quads | The same outline, lids and jaw without a kink | Cut that quad by hand |
