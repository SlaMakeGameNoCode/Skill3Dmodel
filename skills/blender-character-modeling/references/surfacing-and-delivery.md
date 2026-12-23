# Surfacing, optimization and delivery

## Localize the fault

Keep camera, pose, resolution and color management fixed while changing one variable at a time.

| Symptom | Isolate first | Likely next action |
| --- | --- | --- |
| Multiple features drift together | Camera center, aspect, lens, pose and object transforms | Recalibrate the projection before sculpting. |
| Wrong profile in clay | Skull, cheek, garment or hair volume | Edit the local volume, protect unaffected landmarks and check the opposite side. |
| Correct outside contour, wrong expression | Lid contact, iris exposure, eyebrow angle and hair occlusion | Inspect internal boundaries at the source angle and through a small yaw sweep. |
| Dark streak visible only in color | Unlit albedo, projected shadow, normals, UV seam and shader | Correct the responsible layer and retest as the head turns. |
| Defect visible only with outlines | Inverted hull, thickness weights, normal direction, duplicated surfaces | Adjust ink locally. Separate exterior contours from lashes and painted accents. |
| Detail disappears after export | Applied modifiers, triangulation, morph targets, materials or tangents | Inspect the reimported mesh and the target viewer before editing the sculpt. |

## UV layout and texture transfer

For a requested bake from an existing HIGH to its LOW, use the [high-to-low workflow](low-poly-optimization.md) to settle the surface, normals and export diagonals before a tangent bake. For an existing paint or UV repair, keep the topology and preserved layers requested by the user.

1. Inventory material slots, images, UV layers, render UV selection, texture resolution and color spaces. Preserve the source UV map and textures for a repair. Inspect each actual texture set or UDIM tile independently. Two materials may sample the same image.
2. Plan seams at low-visibility transitions. [Where to cut](game-surface.md#where-to-cut) has a table and pictures for a drawn character, part by part. Keep a stable facial island when practical. Hide cuts behind ears, under hair, inside sleeves and on less visible hand edges. Give finger webs, the thumb, lining, cuff thickness and bevel strips explicit consideration. Separate inner and outer layers if they need distinct paint.
3. Unwrap, inspect with a checker and compare distortion in both principal directions. Check seams around eyelids, lips, nails, knuckles and trim. Allocate texel density to projected screen size and detail frequency. Recheck the smallest LOD and mip chain.
4. Distinguish deliberate mirrored or stacked UVs from accidental overlap. Test positive-area intersections within each paint domain, excluding shared boundaries. Check collapsed triangles, orientation, intended tile bounds, island fragmentation, padding in pixels and dilation. A negative signed area alone does not prove an error. Log unchecked conditions explicitly.
5. For a re-layout on identical topology, transfer source UVs by verified polygon corners or bake from the preserved layer to the destination. Prevent bake feedback by writing into a different image. With changed topology, use a projection cage, isolate neighboring parts and inspect ray misses. Compare the original and transfer at matching surface points before repainting.
6. For video projection, choose views with high visibility, good surface incidence and enough pixel coverage. Reject occluders and background spill. Blend seams, remove doubled lighting when relighting is required and mark hand-painted or inferred areas. Increasing texture resolution cannot recover hidden details.

### Transfer a painted atlas in Blender

For a same-mesh base color transfer, select the old layer explicitly with a UV Map node feeding the source Image Texture. Set the destination UV as the render layer. Route the source color through Emission in a temporary material and select a separate target Image Texture node in every participating material. Bake Emit in Cycles, save the result to a new path, then reconnect and inspect the destination UVs. Check alpha separately. Re-bake tangent-space normals for the new UV basis when needed. Use the intended color space for color data and Non-Color for data maps. Keep an untouched copy of the original material graph.

## Stylized rendering

- Decide which features need parallax, silhouette change, independent motion or contact. Give those features geometry or a suitable deformation mechanism. Paint flat ornamentation where acceptable.
- Cel-shaded art draws cloth folds, blush and hair shine as flat color. Let geometry carry the outline and large forms. [Project the reference colors](tools.md#project-the-reference-colors) onto the UVs with `project_colors.py`, which weights each view by how squarely it faces the surface and marks the areas that no view shows.
- Check diffuse color, normal orientation, hard edges, tangent basis, toon ramps, hair highlights and specular masks independently. Check the face shadow during a head turn. Explicitly describe baked-in lighting or unlit emission when used.
- Inspect outline width at full body and close range. Fade internal ink near the eye socket, sharp creases and tight overlaps as needed. After changing the frame, check whether a driver has restored a hidden outline modifier. Verify backface culling and transparent hair cards in the target renderer. A Blender outline shader may require a separate runtime implementation.

## Delivery checks

Match the requested target. For a game asset, budget evaluated triangles, materials, texture memory, bones, influences and blend shapes per LOD. Preserve silhouette-critical edges, eyelids, finger webs, UV seams, custom normals, skin weights and supported morphs when reducing geometry. Reproject or rebuild affected attributes and verify the simplified mesh. A dense sculpt is a useful authoring source.

- Open the saved Blender file in a clean process. Verify scale, axes, visible collections, intended camera, packed or relative texture links, missing images and control defaults.
- If exporting, test the actual GLB, glTF or FBX in a fresh scene or target runtime. Recheck bounds, root/pivot, material assignment, alpha, normal maps, pose sampling, bone hierarchy, morph names and slider extremes. Keep the source scene intact. Test each requested LOD. With default settings Blender's FBX exporter applies modifiers and its glTF exporter does not, so one file can ship at two triangle counts. Choose the setting on purpose and count triangles after reimport.
- For an isolated correction, show the same source view before and after. A small review set can include front, side, three-quarter and the failing pose. Respect requests for white backgrounds, separate files or no labels.
- State the deliverable's purpose, edited regions, preserved regions, remaining inferred surfaces and any untested behavior. A grouped finger morph does not imply a full-body armature. Distinguish the number of base polygons from evaluated or exported triangles.
