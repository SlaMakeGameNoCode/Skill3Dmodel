# Estimate what hair and clothes hide

Hair covers the skull, the ear and the nape. Clothes cover the trunk. `proportions.py` lays an average drawn head and body over your sheet for those parts and writes them as numbers. A [bare figure and a bald head](outline.md#two-pictures-worth-asking-for) drawn from the sheet itself are closer to the character, so use this page when there are none. Run it while you [draw the curves of the face](outline.md#draw-the-curves-of-the-face). **What the sheet shows wins over every number here.**

![Where the parts of a drawn head lie, in shares of chin to crown](proportions/head.png)

```bash
run proportions --study "$PWD/study" --chin=-0.078,1.387 --eye 1.468 --forehead -0.085 --figure woman --out "$PWD/hidden-01"
```

Read the numbers off the close-ups: the tip of the chin as `Y,Z` in the side view, the height of the middle of the open eye, and the front of the forehead in the side view, or the bridge of the nose where the fringe covers it. A face wider than average also takes `--cheek X`, its half width at the height of the eyes, which widens the skull and moves the ears out.

| Output | Use |
| --- | --- |
| `head-front.png`, `head-<side>.png` | Skull, ear, jawline, throat, nape, hairline and neck over the sheet. Hold them against what shows between the locks: the tip of an ear, an earring, the temple |
| `hidden.json` | The same lines as curves. Copy the ones your picture hides into `face.json`, and trace the others |
| `body-front.png`, `body-<side>.png` | Trunk and legs under the clothes. Pin what the sheet shows with `--at waist=1.055`, also `shoulder`, `crotch` and `knee`, and run again |
| Printed rows | The trunk and the left leg as sections for [`tube`](build-parts.md#pick-the-function) |

## Head

Heights run from the chin (0) to the crown of the bald skull (1). Depths are in the same unit, back from the front of the forehead.

| | Drawn head | Human head |
| --- | --- | --- |
| Hairline at the forehead | 0.80 high | |
| Brow | 0.56 high | 0.64 |
| Eye, middle | 0.44 high, a man 0.47 | 0.53 |
| Ear | 0.25 to 0.50 high, 0.44 to 0.58 deep | 0.31 to 0.52 high, 0.43 to 0.56 deep |
| Nose tip | 0.30 high, 0.09 to 0.11 in front of the forehead | 0.35 high, 0.10 in front |
| Mouth | 0.17 high | 0.20 |
| Nape, where the skull meets the neck | 0.21 high, 0.67 deep | 0.20 high, 0.71 deep |
| Skull | 0.86 long, 0.70 wide above the ears | 0.87 long, 0.70 wide |
| Neck | 0.29 wide, 0.38 deep | 0.51 wide, 0.55 deep |

- **A drawn head has a human skull.** The two outlines lie within 1% of each other from the front and 5% from the side. The face is what differs: the eyes sit lower and the neck is thinner. A skull that looks wrong is moved towards the human one.
- **The crown** lies at chin + (eye - chin) / 0.44. A plain haircut stands 5 to 8% above it, big hair 20% and more. That height belongs to the hair. Below `eyes=0.40` the dome grows taller than any head.
- **The ear** starts at the middle of the skull's length, its top level with the upper lid and its bottom just under the tip of the nose.
- **The neck** leans forward by 20 to 25 degrees in a relaxed pose. In a T-pose it stands steeper, so follow the sheet.

## Body

![Drawn woman and man in head units](proportions/body.png)

Shares of the height from the ground to the crown of the skull, without the hair.

| | Woman | Man | Woman about 50 | Man about 50 | Human body |
| --- | --- | --- | --- | --- | --- |
| Heads | 6.6 | 6.7 | 6.3 | 6.4 | 7.6 |
| Shoulders, width | 0.19 | 0.22 | 0.24 | 0.28 | 0.27 |
| Waist, width | 0.12 | 0.13 | 0.18 | 0.19 | 0.17 |
| Hips, width | 0.19 | 0.17 | 0.25 | 0.22 | 0.23 |
| Waist, height | 0.63 | 0.64 | | | 0.65 |
| Wrist, arm hanging | 0.54 | 0.54 | | | 0.51 |
| Crotch, height | 0.47 | 0.50 | 0.43 | 0.44 | 0.45 |
| Knee, height | 0.26 | 0.27 | 0.22 | 0.24 | 0.27 |

- **Trunk before legs.** Under a skirt, a coat or wide trousers build the printed trunk with `tube(rows, around=32, along=10, start=True, end=True)` and run the legs up into it. Legs that end in the air under a skirt come back at the end as parts that hang free.
- **A whole body** at these proportions comes from the [parametric body](parametric-body.md) with `drawn-woman-6.6-heads.json` or `drawn-man-6.7-heads.json`.
- **A child of about ten** is 5.4 to 5.7 heads tall with shoulders one head wide and a straight trunk.
- **The ground lies under the heel.** A front view often points the toes down at the viewer. Put Z 0 at 0.07 of the height below the thinnest spot of the ankle, or the legs come out a tenth too long.

## The angle of a drawn face

An angle an artist names is a label. Two faces drawn as 45 and 70 degrees turned out to be turned by about 30 and 48. For `turn` in `views.json` divide the distance between the two irises by their distance in the front view: 0.94 is 20 degrees, 0.87 is 30, 0.77 is 40, 0.64 is 50.

The drawn numbers were measured on four pages of a figure drawing course in the Vietnamese edition by Limzimart, whose drawings are not included here, the human ones on the [GNM head and body](parametric-body.md). They are averages of one style. A chibi or a realistic design needs its own: read what the sheet shows and let `--eyes` and `--at` follow it.
