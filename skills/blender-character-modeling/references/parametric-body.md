# Parametric body

`scripts/parametric_body.py` turns measured lengths into a clean quad adult body with 64 joint centers, using Google's GNM Body 4.0. Use the whole body as a blockout or as a proxy under clothing, or keep single parts such as hands and feet. Its face is a realistic adult, so model a stylized head, the hair and the costume on their own. Its head stays in use as a ruler: `human-head.npz` holds it, and [`head_check.py`](tools.md#set-the-bald-head-beside-a-human-one) sets every bald head beside it. The skin has 31,430 quads, which suits HIGH. Retopologize it for LOW.

## Generate

Set `SKILL` as in the [tool guide](tools.md). Download the weights once (75 MiB). The script stops when the checksum differs.

```bash
curl -L -o gnm_body.npz https://huggingface.co/google/gnm-v4/resolve/8d61589a34a9d2edbaf29a36bf280421f3aab632/v4_0/gnm_body.npz
blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
  --python "$SKILL/scripts/parametric_body.py" -- \
  --weights gnm_body.npz \
  --spec "$SKILL/references/parametric-body/stylized-6.5-heads.json" \
  --drop head --rig --out body-v01.blend
```

The spec shown gives a 1.6 m body at 6.5 heads. `drawn-woman-6.6-heads.json` and `drawn-man-6.7-heads.json` in the same folder hold the [average drawn proportions](proportions.md#body), slimmer and with narrower shoulders. Start from the one closest to your sheet and fit its lengths. Without `--spec` the body is neutral, 1.708 m and 7.59 heads tall in an A pose. It faces negative Y with its left side at positive X. The printed JSON reports height, head count, quads per object and `joints_m`, the joint centers in world coordinates. The same data stays in the file as the text `Parametric body.json`. Append the `Parametric body` collection to the character file.

## Fit lengths

Generate the neutral body, then compare its `joints_m` distances with the joint-to-joint lengths on the reference at the same overall height. For each segment set `skel.<key> = wanted length / current length - 1`. A key without `left_` or `right_` drives both sides.

Keys name the joint at the **far end** of the bone, so `elbow` is the upper arm.

| Segment | `skel` key | Shortens cleanly to |
| --- | --- | --- |
| Hips to upper chest | `spine_1`, `spine_2`, `spine_3` | -0.7 |
| Upper chest to neck base | `neck` and `shoulder`, always the same value | -0.6 |
| Neck | `head` | -0.5 |
| Shoulder width | `arm` | -0.2 |
| Upper arm | `elbow` | -0.2 |
| Forearm | `hand` | -0.7 |
| Pelvis width | `leg` | -0.4 |
| Thigh, shin, foot | `knee`, `foot`, `toe_base` | -0.7 |

Each limit applies to that row alone. Shortening the spine, neck, shoulder and head keys together holds to -0.5. Lengthening holds to 0.6.

`joint_scale` enlarges a joint with everything attached to it, so `{"head": 1.28}` lowers the head count without touching the limbs. `height` sets the standing height in meters after all other fields.

## Fit girth

Bones change length only, so a shortened torso looks stocky until its girth follows. Components of `body` are in standard deviations. Stay within ±2 for a believable adult. Values are circumference changes in centimeters at +2 and reverse at -2.

| `body` key | Chest | Waist | Hips | Thighs | Effect at +2 |
| --- | --- | --- | --- | --- | --- |
| `000` | +19 | +27 | +9 | +9 | Fuller everywhere, including upper arms and neck |
| `001` | +7 | +3 | +6 | +5 | Fuller chest and hips |
| `004` | about 0 | -4 | +5 | +4 | Narrower waist |

## Pose

`"pose": "T"` levels the arms with palms down. An object poses joints in degrees on top of a preset, for example `{"preset": "T", "elbow": [0, 35, 0]}`. The same numbers on both sides give a mirrored pose.

| Joint | +X | +Y | +Z |
| --- | --- | --- | --- |
| `spine_*`, `neck`, `head` | Lean to the character's right | Bow forward | Turn to the character's left |
| `shoulder` | Drop | Move forward | Twist |
| `arm` | Lower | Move forward | Twist |
| `elbow`, `knee` | Leave at 0 | Bend | Twist |
| `hand` | Bend toward the palm | Tilt toward the thumb | Twist the forearm |
| Fingers | Spread toward the little finger | Curl | Twist |
| `leg` | Move outward | Move back | Twist |
| `foot` | Toes outward | Point the toes | Roll |

Bones written by `--rig` use another axis. Elbows, knees and fingers bend on **local +X** on both sides. The rig has no twist bones, so a wrist turned 80 degrees in Blender moves the forearm skin up to 28 mm away from the same pose in the spec. Set forearm twist in the spec for a still, or add twist bones for animation.

## Join parts to your own mesh

`--drop head` removes a part and `--keep hand foot` writes only those parts, one object per side. Cuts run along closed edge loops at mid-neck, just below the shoulder and hip, 5 cm above the wrist and 8 cm above the ankle. Each loop is saved as a vertex group such as `Cut Head` or `Cut Hand.L`. The neck loop has 110 vertices and the others have 36. Build the adjoining ring with the same count, join the objects and run Bridge Edge Loops on the two rings.

## Finish

The body is ready when `flipped_quads` is 0 for every object and the joints, landmark heights and widths match the reference in the matched camera. State in the handoff which lengths were measured and which came from the model.

The weights and code are Apache 2.0. The bundled human head comes from the same model, and a head measured against it contains nothing of it. A delivered asset that still contains this mesh carries the `notice` line from `Parametric body.json` and the [license text](parametric-body/GNM-LICENSE.txt).
