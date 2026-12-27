# Jade Guardian · Mèo múa lân

This static Blender 5.3 example documents [Phases 4–6](low-poly-optimization.md) after the detailed cat had been built and checked. For a new character from an image, start with [the study and the outlines](../SKILL.md). Use the user's image as the design. The fish-hood character and the separate hand illustrate topology only. The numbers below apply only to this cat.

## Design and source references

![Original four-view design of the cat wearing a lion-dance hood and holding a staff](jade-guardian/design.png)

| Artist reference, front | Artist reference, back | Hand construction |
| --- | --- | --- |
| ![Triangulated front view showing continuous rows](jade-guardian/artist-front.png) | ![Back grid and transverse limb loops](jade-guardian/artist-back.png) | ![Quad strips branching from palm to fingers](jade-guardian/hand-guide.png) |

Inspect the [closer artist view](jade-guardian/artist-detail.png) and [marked circular features](jade-guardian/artist-rings.png). Follow the rows underneath the diagonals. The [earlier cat mesh](jade-guardian/review-isotropic.png) shows why equal-size triangles alone missed the intended construction. Keep the cat's costume, grip and proportions.

## Geometry decisions

| Earlier feedback | Revised quad cage | Final shading |
| --- | --- | --- |
| ![Arrows point to unwanted centerline dips](jade-guardian/review-face.png) | ![Straight rows on the face under the muzzle](jade-guardian/quads-face.jpg) | ![Thin eyes and nose with painted smile and catchlights](jade-guardian/low-face.jpg) |
| ![Relaxed fingers need webbing](jade-guardian/review-relaxed.png) | ![Connected fingers on relaxed paw](jade-guardian/quads-relaxed.jpg) | ![Textured relaxed paw](jade-guardian/low-relaxed.jpg) |
| ![Grip needs continuous knuckles](jade-guardian/review-grip.png) | ![Eight-edge loops around curled digits](jade-guardian/quads-grip.jpg) | ![Textured grip with staff](jade-guardian/low-grip.jpg) |

- **Face.** The [marked glints and smile](jade-guardian/review-paint.png) became texture details. A continuous front island carries the markings and mouth. Each eye uses 32 tris and the nose uses 24. The shallow closed pieces follow the face.
- **Hands.** Each digit uses eight edges around its section and a four-quad tip. The relaxed paw has three rings per digit and costs 238 tris. The gripping paw has four and costs 302. Each palm and its fingers form one connected mesh. At sampled points the grip overlaps the staff by up to 0.40 mm.
- **Accessories.** The staff orb has 12 segments and six pole-to-pole bands for 120 tris. The bell uses 80 and each small antenna bead uses 64. Curved tufts, the brim and the ears retain distinct outlines.

## Editable and delivery meshes

| Matched HIGH | LOW quad master | LOW with Fixed splits | LOW with textures |
| --- | --- | --- | --- |
| ![Detailed cat source](jade-guardian/high-front.jpg) | ![Front quad wireframe](jade-guardian/quads-front.jpg) | ![Front triangle wireframe](jade-guardian/tris-front.jpg) | ![Front render](jade-guardian/low-front.jpg) |

| LOW side | Back quad master | Back with Fixed splits | Back with textures |
| --- | --- | --- | --- |
| ![Side silhouette and grip](jade-guardian/low-side.jpg) | ![Rear quad wireframe](jade-guardian/quads-back.jpg) | ![Rear triangle wireframe](jade-guardian/tris-back.jpg) | ![Back render](jade-guardian/low-back.jpg) |

The source had 169 meshes. The LOW set contains 120 separate meshes across 13 groups. Some source pieces bake onto other receivers and the two pant legs share one source. See the [per-part CSV](jade-guardian/parts.csv) for the individual part IDs, Vietnamese names, counts and UV islands.

| Group | Meshes | Quads | Tris | Islands |
| --- | ---: | ---: | ---: | ---: |
| Hood, horn and ornaments | 20 | 444 | 888 | 23 |
| Lion eyes, ears and crest | 24 | 380 | 760 | 24 |
| Brim, cheeks and nape | 24 | 430 | 860 | 24 |
| Cat head and face | 4 | 110 | 220 | 9 |
| Collar and torso | 3 | 106 | 212 | 4 |
| Sleeves and cuffs | 6 | 160 | 320 | 6 |
| Belt, skirt and bow | 5 | 236 | 472 | 5 |
| Bell and hook | 2 | 52 | 104 | 3 |
| Legs and boots | 8 | 224 | 448 | 8 |
| Tail | 9 | 94 | 188 | 9 |
| Hands | 2 | 270 | 540 | 4 |
| Staff and orb | 7 | 152 | 304 | 8 |
| Cloud ornament | 6 | 92 | 184 | 7 |
| **Total** | **120** | **2,750** | **5,500** | **134** |

## Atlas and bake evidence

| Shared UV layout | Base color | Tangent normals |
| --- | --- | --- |
| ![Island groups with IDs](jade-guardian/atlas.jpg) | ![Color preview with a contiguous face and hand islands](jade-guardian/base-color-preview.jpg) | ![Tangent-space normal preview](jade-guardian/normal-preview.jpg) |

These JPEGs are inspection previews. The two production maps were 2,048 × 2,048 PNGs. Six materials shared a single atlas with 48.39% UV area, a 12.5 px minimum island gap, 6 px dilation and zero positive-area overlaps. The island count is only 14 above one per mesh.

1. An almost empty bake traced back to matrices read from a hidden source collection. Evaluating HIGH in the original scene before detaching temporary donors restored alignment. Check the transforms before increasing cage distance.
2. The corrected first pass hit 2,015,358 of 2,029,681 expected texel centers. Most of the 14,323 misses came from the hood lining and the inside of the split legs. Targeted rays to matching HIGH surfaces filled the misses. The [mask check](tools.md#check-projection-coverage) reproduced both counts before padding.
3. Orthographic silhouette IoU at 2,400 × 2,400 was 98.16% front and back and 97.61% in profile. That historical comparison excluded hair curves. It cannot establish a complete match. Current checks require including the visible hair as evaluated mesh geometry in a separate audit copy. Separate geometric checks found no self-intersections within individual meshes. The closed meshes had no non-manifold edges. The saved LOW and reimported FBX both had 2,966 vertices and 5,500 triangles with matching UVs and packed texture data. The orb and fingertips retain visible facets at close range. No rig or moving grip was tested.
