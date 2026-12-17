# Character references

Use this directory to test the [Blender Character Modeling skill](../skills/blender-character-modeling/SKILL.md) against real source material. These files are separate from the [Jade Guardian low-poly example](../skills/blender-character-modeling/references/jade-guardian.md) bundled with the skill.

## Ren

![Ren turnaround with front, left-facing, right-facing and rear views](ren/turnaround.png)

**Open [ren-reference.blend](ren/ren-reference.blend) in Blender.** Keep the entire [ren](ren/) folder together. The scene links to the four white-background plates and a 4K base color map using relative paths. The mesh and UVs come from the supplied textured FBX. The guide scene was saved in Blender 5.3.0.

Scrub frames 1–4 in camera view to switch between [front](ren/views/front.png), [left-facing profile](ren/views/profile-left.png), [back](ren/views/back.png) and [right-facing profile](ren/views/profile-right.png). The profile names describe the on-screen direction of the nose. The timeline switches cameras while the mesh stays still. Select the active camera and adjust **Camera Data Properties → Background Images** to fade or hide the plate. The overlays appear in the viewport.

| Reference | How to use it |
| --- | --- |
| [Original concept](ren/concept.png) | Match the expression, pose, hair masses and costume design. The sword and arms have different poses in the turnaround. |
| [Turnaround sheet](ren/turnaround.png) and [separate views](ren/views/) | Compare the silhouette, garment width, hair volume and negative spaces. The separate views are derived from the sheet. |
| [Geometry-only FBX](ren/models/geometry-only.fbx) | Inspect the original mesh without UVs or an image texture. |
| [Textured FBX](ren/models/textured/2e048c93-da5c-40a1-bd05-8898cf67c732.fbx) and [4096 × 4096 base color](ren/models/textured/2e048c93-da5c-40a1-bd05-8898cf67c732.fbm/2e048c93-da5c-40a1-bd05-8898cf67c732_basecolor.png) | The two original files were extracted from the supplied ZIP. Preserve the sibling `.fbm` directory when moving the FBX. Use this version for UV inspection. |
| [Hand](ren/feedback/hand.png) and [profile eye](ren/feedback/eye-profile.png) | Reproduce the reported defects at the same viewing angles before revising the finger spacing or eyelid. These crops show issues to diagnose. |

Both FBX files import as one mesh with 5,477 vertices and 10,114 triangles in Blender 5.3.0. The original UV layout is useful for practicing overlap analysis. A pair of overlapping triangles can be intentional. Confirm the painting requirements before unstacking islands.

### Try a reference audit

Open a Codex session at the repository root and use this prompt.

```text
$blender-character-modeling Review ref/ren/ren-reference.blend against ref/ren/views/.
Compare the hair envelope and outer coat width at the same normalized heights.
Inspect the eye and hand using ref/ren/feedback/. Audit the original UVs,
distinguish intentional stacks from suspected defects, and preserve the source.
```

For a blockout exercise, create a separate scene with only the front and profile plates and landmark guides. Run from the repository root and choose a fresh output path.

```bash
SKILL="$PWD/skills/blender-character-modeling"
VIEWS="$PWD/ref/ren/views"
blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
  --python "$SKILL/scripts/reference_stage.py" -- \
  --front "$VIEWS/front.json" --front-image "$VIEWS/front.png" \
  --profile "$VIEWS/profile-left.json" --profile-image "$VIEWS/profile-left.png" \
  --profile-facing left --out "$PWD/output/ren-guides.blend"
```

The [front](ren/views/front.json) and [profile](ren/views/profile-left.json) landmarks are manual pixel estimates. Only the eye line and chin share names across these two projections. Hair extrema vary with the viewing angle. Measure the shoulder joints separately from the outer coat span.

## Koharu

The four [source stills](koharu/views/) come from the [original workflow study](notes/koharu-workflow.html). Each preserves the separate full-body and portrait panels. Use them to inspect camera framing, bangs and occlusion. The complete 12-second turntable is outside this set.

The [jaw contour CSV](koharu/jaw-holdout.csv) contains the original per-frame sample counts and mean absolute errors for the baseline and the trial fitted with two angular ranges withheld. The frame numbers are one-based. The following commands reproduce the scoring step using the recorded values.

```bash
CHECK="$PWD/skills/blender-character-modeling/scripts/view_checks.py"
mkdir -p output
python3 "$CHECK" split --frames 360 --holdout 76:106 --holdout 236:266 \
  --guard 6 --loop --output output/koharu-plan.json
python3 "$CHECK" score ref/koharu/jaw-holdout.csv \
  --plan output/koharu-plan.json --output output/koharu-score.json
```

Expect 274 fitting frames, 24 buffer frames and 62 held-out frames. The point-weighted vertical error across 2,373 samples is 4.49 px for the baseline and 0.59 px for the trial. These figures describe a 2D contour check. The final production revision used all frames and is excluded from this comparison.

## Modeling video and study notes

The supplied [character modeling video](video/character-modeling.mp4) is a separate four-minute walkthrough covering facial planes, eyes, hair, clothing and expression. Use it for modeling technique and visual style. The Koharu frame numbers refer to a different recording.

The following project notes retain their original Vietnamese text.

- [Ren · Modeling from an illustration](notes/ren-from-an-illustration.pdf)
- [Koharu · Modeling from video](notes/koharu-from-video.pdf) and the [interactive study](notes/koharu-workflow.html) to download and open offline
- [Ren and Koharu · Comparison and validation](notes/ren-and-koharu.pdf)

To check the downloaded assets, run `(cd ref && sha256sum -c SHA256SUMS)` from the repository root.
