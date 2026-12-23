# Character sculpt and deformation

## Establish the masses

Keep a low-resolution, editable blockout while camera and proportion judgments are still changing. Work symmetrically in local space where the design allows. Layer pose and expression asymmetry afterward. Compare a flat silhouette at thumbnail size and a clay turn in front, profile, three-quarter and rear views.

- **Head and shoulders.** Separate cranial vault, jaw, hair shell, neck, trapezius, clavicles, deltoid caps and costume padding. If the head appears small, compare chin-to-crown height, hair width, neck width and the acromion span. Hide shoulder armor and bangs in turn. A broad epaulet and narrow hair envelope can compound without an undersized skull.
- **Torso and pelvis.** Block the rib cage and pelvic basin with independent axes. Check the sternum, waist compression, shoulder girdle, iliac crests and gluteal volume in profile. Use a proxy under clothing where its volume affects drape or motion. A fully detailed hidden body is optional.
- **Arms and legs.** Locate joint centers first. Trace humerus, elbow hinge, forearm rotation, wrist and palm. Check femur length against tibia, patella direction, ankle tilt, arch and heel contact. Compare negative space between the arm and flank, and between the legs. Separate garment hems, waistbands and boot shafts from anatomical landmarks.
- **Stylization.** Preserve the design's head units, limb taper, feature spacing and line rhythm. Anatomy guides volume, attachment and articulation. Avoid enforcing one real-world head count, shoulder ratio, or hand-to-face ratio across designs.

## Move from blockout to a sculpt in Blender

1. Place the symmetry plane through the neutral character. Establish local axes and verify object scale on new proxy meshes. Use a Mirror modifier with clipping and a small merge distance when bilateral symmetry helps. Preserve a separate pose-matched version for an asymmetric illustration.
2. Start with a low-density cage or simple volumes. Use Grab and Elastic Deform for the silhouette, Clay Strips for volume and Scrape or Flatten to clarify planes. Check a rotating clay view at the actual display size. Resolve the join between forms before adding eyelid creases or surface detail.
3. For a new sculpt, voxel remesh only masses that should fuse. Size the voxels against the narrowest gap to preserve. Keep hair locks, eyelids, fingers and cloth layers separate when their gaps or independent motion matter. Save a copy before changing connectivity. Do not remesh a bound or morph-bearing source mesh in place.
4. On a suitable quad cage, use Multiresolution to separate broad edits from finer forms. For a dense reconstruction, retopologize over the preserved sculpt with face snapping or Shrinkwrap. Limit projection to the intended target, especially between fingers, lips and stacked clothing. Verify the cage with subdivision both enabled and disabled.

## Face and hair

1. Block the cranium, orbital rims, zygomatic planes, maxilla, mandible and chin. Trace the profile through brow, nasal bridge, nose tip, lips and chin. Turn the head 20, 40 and 60 degrees [beside a human one](build-parts.md#set-it-beside-a-human-head): the outline dips at the eye socket, swells at the cheekbone and narrows below the mouth. Review the mandibular angle against the ear base and neck insertion.
2. Rough in the hair envelope early so facial proportions can be judged in context. Check the bare skull independently before locking the fringe. Break hair into primary masses, secondary locks, then accent strands. Control root direction, cross-section, taper, overlaps, nape thickness and sideburn clearance.
3. For an oblique eye defect, compare the same side with hair hidden, lashes hidden and ink disabled. Identify whether the problem follows a lock, lid margin, eye surface, UV projection or outline shell. Compare eye corners, brow angle, exposed iris and upper-lid overlap under the bangs. Test the far eye at three-quarter yaw.
4. If blinking is required, build a curved eyeball or stylized eye patch and conform both lid margins to it. In a fixed-gaze blink the lids move over the iris. Keep the iris shape stable. Bind lashes to the lid margin. Check open, half-closed, near-closed, fully closed and a wink in profile and from below. Add in-betweens or corrective shapes when linear interpolation cuts through the eye. Test gaze extremes if supported.
5. For static painted eyes, verify the projected result at the intended views. A flat color pass can preserve graphic eye details that vanish in clay. Check the underlying volume in clay and the drawn identity in color.

## Hands and cuffs

- Build the palm as a shallow arch with a thenar eminence, hypothenar volume and a distinct thumb saddle. Check the first web space and the thumb's opposition plane from dorsal, palmar and edge views.
- Place the metacarpophalangeal joints on an arc. Offset the webbing relative to the knuckles. Define the proximal and distal interphalangeal creases, fingertip pads, curved nail beds and individual finger axes. The thumb has two phalanges. Compare the fingertip cascade in the reference pose, allowing for foreshortening.
- Stagger resting flexion. Test relaxed, splayed, flexed and task-specific poses. Scrub combinations such as partial curl plus spread. Look for collapsed webs, pinched knuckles, flat finger pads, nail penetration, thumb collision and an abrupt wrist-to-cuff transition.
- Grouped Curl and Spread shape keys can demonstrate limited motion. For independent phalanx control, place joint pivots, orient flexion axes, skin the fingers and verify weights. A closed fist or object grip needs its own contact test.

## Close and join a quad cage

The two layouts that most often look right in a count and wrong in a picture are a **fan that closes an end on one point** and a **latitude-longitude sphere**. The layouts below replace both, keep poles few and put them on calm surfaces. The functions of `shape_kit.py` build this way. Read every wireframe against this table. The pictures of [Edges of the face](parts/head.md#edges-of-the-face), [hair](parts/hair.md#edges-of-finished-hair) and [hands and feet](parts/hands-feet.md) show the same places on finished game models.

| Place | Loops | Poles |
| --- | --- | --- |
| Eye | At least 4 closed rings along the lid line, about 28 points, 14 on each lid | Push them out to temple, cheek and the side of the nose |
| Mouth | A real slit with a pocket behind it, 5 closed rings, round corners | Beside the nostril and on the chin |
| Jaw | One row along the jawline from the chin to the ear | None on the edge itself |
| Ear | One shell with the head. A root ring of about 28 points, 2 rings between it and the cheek, a grid inside the shell | In front of and behind the ear |
| Crown, sole, bun end | One padding ring, then a square grid with its corners where the rim bends most | Four 3-edge poles |
| Finger, thumb | Rings round each digit, at least one row in the web, a common ring at the wrist | In the palm and between the knuckles |
| Shoulder, armhole, hole in a shell | 2 or more rings around the opening | On the corners of the surrounding block |
| Elbow, knee | 4 evenly spaced rows centered on the joint, square to the limb | None within the bend |
| Hem, neckline, cuff, border of a cap | One row lies on the border itself, with even steps along it | None on the border |
| Lock of hair, ribbon end | Long edges from root to tip. Narrow the strip to a few quads, then cap it | One 3-edge pole near a pointed tip |
| Bead, button, bun | A cube projected onto the round form | Eight 3-edge poles |

- **Light mesh.** Keep at least 3 closed rings round each eye, 3 round the mouth and 2 at the ear root.
- **Growing one form from another.** Remove a patch bounded by existing loops. Give both rings the same vertex count, match vertices by direction from the shared center, then bridge with at least one ring between them.
- **Slit such as a closed eye.** End it with a short blunt edge instead of a single point, and keep two parallel loops outside it.
- **Subdivided cage.** Subdivision pulls curved forms inward. Compare the evaluated surface with the reference and push cage vertices out along their normals by the measured gap.

The figure is ready to deliver when all of this holds for every part. [`deliver.py`](tools.md#hand-over-the-model) checks points 1 and 3, the others need your eye. While parts are still missing, repair each part once and put the rest on the leftover list.

1. Every face has four sides, no corner is under 20 or over 160 degrees and no quad is longer than 12:1, apart from thin strips you named. The [edge flow audit](tools.md#audit-edge-flow) measures this.
2. Poles inside the surface have 3 or 5 edges and stay clear of lid lines, lips and folds.
3. No face cuts through another one of the same shell and no shell is inside out.
4. You opened the wireframe from at least three sides and can say in words what the loops follow at each eye, mouth, ear, joint and border.
5. A cage rebuilt under a matched shape still covers the old outline, with 99% of it within 1.5 pixels.

Check on the saved file. If the character will blink, speak or bend, close the lids, open the mouth and flex each joint once before UVs and color.

## Retopology and pose testing

Choose topology for the actual deformation and runtime budget. Keep a high-resolution sculpt as the bake source when remeshing. Preserve the original vertex count and order for existing morph targets unless explicitly rebuilding them. For a modifier-based mesh, inspect both the base cage and evaluated result. [Joints](game-mesh.md#joints) has pictures and counts.

| Region | Edge flow and check |
| --- | --- |
| Orbit and mouth | Follow lid and lip contours with continuous loops. Route poles away from folding margins. Check blink, smile or lip seal only where required. |
| Shoulder and hip | Carry loops around the deltoid and inguinal fold. Test arm elevation, cross-body reach, hip flexion and twisting for collapse and clothing penetration. |
| Elbow and knee | Place support loops around the hinge. Allow compression on the inside and retain volume on the outside. Scrub intermediate flexion. |
| Hand | Route loops around the base of each digit with enough web depth for spreading. Test knuckle compression, thumb opposition and finger-to-finger contact. |

Prototype a difficult eye or hand before scaling the approach to both sides. For a deformable asset, validate a coarse bind or shape-key set before final UV layout. Check neutral pose, extremes, intermediate poses and required combinations. Inspect mesh self-intersection separately from collisions between distinct shells. Recheck after subdivision, corrective shapes, solidification and LOD generation.
