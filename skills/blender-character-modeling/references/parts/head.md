# Head and face

What a drawn head has to look like, and how its edges run. Read it at step 7 before you type the bald head, and again at steps 15 and 16 for its light mesh. The functions are in [Bald head](../build-parts.md#bald-head). Eyes, mouth and ears have [their own page](eyes-mouth-ears.md).

`(07)` names the video a rule comes from, listed under [Sources](../pictures.md#sources). A letter and a number such as `B2` name a panel of the picture above it.

## The far cheek

![Far cheek at three quarters](../pictures/07-cheek.jpg)

Turn the head until the far eye touches the outline, then follow that outline from the top down. It is the first place where a head goes wrong, and no front or side view shows it. On nearly every game head in the videos it runs the same way (01, 07, 52, 54, 70, 79, 85):

1. The forehead stands out furthest.
2. The outline dips in at the eye. The rim of the socket stays behind the line from forehead to cheek.
3. From under the eye down to the tip of the nose it runs almost upright, or swells a little.
4. About halfway between nose and mouth it turns once, then runs straight or slightly convex into the chin.

There is no hollow under the cheekbone and no ridge on it. How full the cheek is belongs to the style: round on some heads (55, 57, 59), nearly straight on others (30, 52, 60). One head of all those shown breaks the rule on purpose, with a dent beside the mouth that its drawing has too (71).

| Panel | Shows |
| --- | --- |
| A | Two ways to test it. Draw over forehead, far cheek, jaw, neck and back of the head. Or box the face: widest at the eye, the far side upright from the eye to the nose tip, one straight piece for each side of the jaw (51) |
| B1 to B4 | The correction in order. The socket stands out past the forehead, it is pushed in, the cheek below the eye is pushed out, the forehead comes forward until it leads |
| C1 | The fault to look for: the socket sticks out and the outline falls in under the eye |
| C3, C4 | The last push on the cheek. You hardly see it, so the fullness has to be in the first numbers |

**Judge it on the pictures of your character.** `head_check.py` lays the outline of your head over every angled picture you were given, in red. Follow the four points above along both lines and correct the row where they part. The heads on this page show the order of the four points. How far each one stands out is different on every face and in every camera, so take no size from them.

Look at it three times: when the cheek is typed, when the skull is round, when the neck is on (07). Correct it before the last subdivision, because every later row has to be moved again. In `cheek`, points 2 to 4 are the columns 15 and 30 of the rows `eye`, `nose` and `mouth`.

## Bare heads to compare with

![Bare heads that read well from every side](../pictures/07-bare-heads.jpg)

A and B are two finished heads before eyes and hair, C is a cheek with one full surface from the lower lid to the jaw, D marks forehead out, cheek out, corner of the mouth in. A head that looks right in this gray state looks right later. The author judges it here, before lashes and hair hide it (07).

Compare the order of the forms, not their size. Every picture here has another camera and every face its own form. Widths and depths come from [the rows of your own sheet](../outline.md#read-the-rows-as-text).

- **From the front** the head is widest at the forehead. The sides run down to the chin without a corner, slowly to the mouth and faster below it.
- **From the side** the nose tip stands furthest out, then the forehead. The upper lip lies just behind the forehead, the lower lip and the chin further back.
- **The eye** lies behind the bridge of the nose, its outer corner clearly further back than the inner one.
- **Between two bare sockets** leave more room than the finished eyes on the sheet show, because lashes and brow take some of it. The author leaves one and a quarter eyes. With exactly one the face looked too big for the head (07).
- **From above, each socket turns outward.** The author sets 21 to 23 degrees on his own heads and finds more ugly at three quarters and from the side (07). In Blender he reads about 16 on most game heads and 8 on a very flat one (79). No sheet shows it from above, so start in this range and choose by the angled picture. Iris, lashes and brow take the same angle. After turning the eye looks narrower from the front, so widen it.
- **The middle of the mouth leads.** From below, the lips are a bow: the center in front, the corners back along the jaw (02).

## Profile

![Profile of nose, lips and chin](../pictures/07-profile.jpg)

- **The nose bridge is deepest level with the pupil**, then curves out to a small tip that turns up a little (63, 69).
- **Four curves from the nose tip to the chin** (06): the base of the nose curves in, the upper lip comes out, the lower lip has a body of its own, below it lies a dent and then the chin with a slight swell at its lowest point. Where one of the four is missing the face looks flat, as on the left of A.
- **Both lips stay behind the line from nose tip to chin** (C1). The upper lip stands in front of the lower one, the chin behind both.
- **Pull the skin around a lip along with it.** A lip that is moved alone becomes a knob (06).
- **The eye lies far behind the bridge**, and the upper lid stands out over it like an eave (12).

| Panel | Shows |
| --- | --- |
| A | Before, after, and the game face beside it |
| B1 to B4 | Base of the nose curved in, upper lip out, chin out, the finished line |
| C | The line from nose tip to chin with both lips behind it |
| D | A man: straight pieces that break at the root of the nose and below the ear. D4, a woman: three curves |

**Man or woman.** A man has a straight bridge, a brow ridge, an upright upper lip and chin, a clear corner of the jaw, and a mouth wider than the inner corners of his eyes. A woman's mouth fits between them (64, 79).

**What tells two styles apart** is little: how far nose tip and upper lip stand out (61), how flat the front is, how round the eye is. Flat cheeks and a flat profile look cute (53, 86). A face that wraps round the head looks grown up. A front folded like a card, with its sides only 8 degrees back, looks best from the front and at small angles (79).

## Skull, underside of the chin, neck

![Skull, underside of the chin, neck](../pictures/07-skull-neck.jpg)

| Place | Rule | Panel |
| --- | --- | --- |
| Forehead | Hair hides the crown on the sheet, so [lay a skull over it](../proportions.md#head). The author's own first guess is chin to brow and brow to crown as 50 to 50 up to 60 to 40, here 55 to 45, and no hard rule. On young faces and faces with narrow eyes the upper edge of the brow lies on the middle or just below it (03, 76) | A left |
| Skull from above | The sides run almost parallel, forehead and back are round. Flat sides are right (03) | A right |
| Skull from the side | A ball behind the face, moved back and stretched down until its lower edge meets the corner of the jaw. Round it at three quarters, after front and side fit (03) | C |
| Underside of the chin | Rises toward the neck, about 20 degrees in the author's build. It is a little longer than the way from the chin to the lower lip (03) | B |
| Neck | Its width comes from the sheet. Where hair covers it, take it from the [same tool](../proportions.md#head). A man's is wider. Its front starts just behind that underside. It always leans back (03, 07) | D1 |
| Neck meets head | Rows run from the nape and from the chin down into the neck. A plain bridge between the two rings breaks there (03) | D4 |
| Socket from above | Outer corner back, inner corner forward | E |

**The patch under the jaw.** A flat triangle lies between the jawbone and the neck, from the ear lobe to just behind the tip of the chin. Give it a face group and a darker color of its own. It draws the jaw in every light, and without it the jaw sinks into the neck from the side (01, 03, 10, 63).

## How a modeler grows a face by hand

![A face grown from one plane](../pictures/07-face-order.jpg)

`head(face)` builds the cage for you. This order helps when you build a head from `raw` quads, change the cage or judge a mesh made elsewhere.

1. Half a plane, bent in an arc seen from above, the middle in front (A1). Two rows in the upper half, three in the lower (A2).
2. Cut off the lower outer corner and close it with one triangle and one quad, so that the edges turn into the chin (A3, A4). The corner of the mouth will sit in that triangle.
3. Pull one point out for the nose, the one above it in for the bridge (B). Push the forehead out, the sockets in, the cheeks out.
4. Subdivide once and apply. Open the mouth from the corner to the middle, then split it (C). Add rings around it for the lips.
5. Open the socket, turn it, give it a ring outside that carries the brow ridge. Run one unbroken column outside the eye from forehead to cheek (D).
6. Correct the far cheek. Subdivide a second and last time, then take out rows on the side of the head, between the eyes and on the forehead.
7. Close the skull, the underside and the neck. Look again from three quarters.

The older way in E lays the outline first and fills from under the eye and from the jaw. It shows how full the cheek patch is while it is still open.

Shape and mesh have separate turns. Settle the rows first, then push the form with a soft brush or a falloff, then slide points along their edges where the rows bunched up (02, 06). After removing rows the form sags, so push forehead and cheek back out at once (02).

## Edges of the face

![Edges of the face](../pictures/15-face-loops.jpg)

| Place | How the edges run | Seen on |
| --- | --- | --- |
| Cheek | Big, even, nearly square quads. Rows go from the side of the nose across the cheek to the ear, columns from the lower lid straight down to the jaw. No column stops in the middle of the cheek, or the surface ripples (01) | 36, 63, 68, 69, 75, 81 |
| Eye | Rings hug the socket, follow the brow ridge and turn down the side of the nose. Below the lower lid 3 or 4 rows run along the lid, wider apart with distance, before the cheek begins | 02, 63, 68 |
| Lower lid on a light mesh | Two rows of triangles double the edges next to the lid. Without them a closed lid breaks into straight pieces (panel C) | 02, 81 |
| Nose | Very few edges. Two run from the forehead down the bridge, one ring goes round the tip. The tip itself is a small fan of triangles, about 7. A tip without it is a spike | 01, 02, 52, 87 |
| Mouth | Closed rings round the lips inside one diamond. A tight diamond lets the rows from cheek to chin pass outside it, so the face holds its form when it turns. A wide one gives more room for expressions (panel B) | 02, 43, 57 |
| Jaw | 3 to 5 rows close together along the edge, from the chin to below the ear. The jaw turns sharply and still looks round | 69, 73, 79, 81, 87 |
| Border of the face | 3 to 5 straight, clean rows from temple to chin. They carry the outline when the head turns | 02, 79 |
| Middle line | One straight, clean column | 08 |

## Where the count changes

![Where the edge count changes on a head](../pictures/15-head-loops.jpg)

The face is dense, the rest of the head is not. Change the count with one row of triangles, in places that hair covers or that never bend: across the forehead, in front of the ear, above it, behind it, along the nape, under the jaw (A). Collect them there, so that rows can still be cut everywhere else (03). In D1 and D2 every second column ends at the hairline, in D3 two rows on the side of the head become one. B is a jaw with its close rows. C is the patch under the jaw as a cut of its own. [How to change a count](../game-mesh.md#change-the-count) has the patterns.

| Part | Count seen |
| --- | --- |
| Socket ring | 10 edges in the first cage, 14 to 24 at the end (01, 04) |
| Ring of the neck | 12 (03) or 20 (07, 08) |
| Rim of the ear | 14: 4 on top, 3 behind, 4 below, 3 in front. It joins the head at a hole of three quads (03) |
| Front of a face | Lynae 897 vertices and 1,550 triangles (02) |
| Face with lashes, brows and ears | 1,623 vertices and 2,946 triangles (01), 2,412 and 4,548 (80) |
| The same on a newer PC game, with eyes | 5,674 vertices and 7,709 triangles (64) |

## Look at these before you go on

| View | You should see | If not |
| --- | --- | --- |
| Three quarters | Forehead, dip, upright cheek, one turn, chin | The [cheek table](../build-parts.md#type-the-cheek) |
| Side | Four curves below the nose, lips behind the line from nose to chin, a dark strip under the jaw | Move the points of `profile`, one curve at a time |
| Front | Widest at the forehead, two smooth sides into the chin, a woman's mouth inside the lines that drop from the inner corners of her eyes (02) | `jaw`, `mouth` |
| From above | Forehead round, sides nearly parallel, sockets turned out | `brow` row of the cheek table, the depth of the eye corners |
| From below | The lips bow, the underside is a clean triangle, the chin is one round tip | `mouth_side`, `throat` |
| Nearly side | The far socket lies deep behind the forehead (04) | Push the socket back, `eye_side` |
