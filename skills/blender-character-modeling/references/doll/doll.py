import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(os.environ.get("SKILL", HERE.parents[1])) / "scripts"))
sys.path.insert(0,str(HERE.parent))
from lesson import DollLines, Lesson
from shape_kit import (
    Drawing, Face, ball, band, bring, dense_head, disc, expanded, fitted, head, host, loft, plate, scalp, spots_of, strip, swollen, tube, two_views,
)

out, = map(Path, sys.argv[sys.argv.index("--") + 1 :])
d = DollLines()
F, S = "front", "side"
f = Lesson({
    "Skin": {"color": "#f6d7bd"}, "White": {"color": "#f4f4f6"}, "Iris": {"color": "#3b7fb0"}, "Pupil": {"color": "#152433"},
    "Lash": {"color": "#26202a"}, "Brow": {"color": "#5a3a2c"}, "Lips": {"color": "#a4504a"}, "Hair": {"color": "#7a4a32"},
    "Dress": {"color": "#b8374a"}, "Belt": {"color": "#e0b44c"}, "Button": {"color": "#f0e6c8"}, "Shoe": {"color": "#35363f"}, "Earring": {"color": "#4fb3a4"},
}, d)

MASS = [
    [0.740, 0.070, -0.060, 0.100], [0.800, 0.096, -0.100, 0.130], [0.860, 0.110, -0.122, 0.150], [0.920, 0.108, -0.122, 0.145],
    [0.960, 0.088, -0.100, 0.118], [0.985, 0.054, -0.058, 0.076], [0.997, 0.024, -0.016, 0.038], [1.000, 0.004, 0.006, 0.014],
]
CHEEK = {"chin": [28, 48, 66, 83, 94], "mouth": [27, 53, 74, 89, 98], "nose": [33, 61, 82, 95, 99], "eye": [32, 56, 78, 92, 99], "brow": [29, 53, 74, 91, 98]}
wide, deep = [[z, -x, x] for z, x, _, _ in MASS], [[z, a, b] for z, _, a, b in MASS]
volume = host(loft(wide, deep, end="crown", rings=24, around=40))

face = fitted(Face({
    "profile": d.line(S, "Profile"), "throat": d.line(S, "Throat"), "nape": d.line(S, "Nape"), "jawline": d.line(S, "Jawline"),
    "jaw": d.line(F, "Jaw"), "neck": d.line(F, "Neck"), "eye": d.line(F, "Eye"), "eye_side": d.line(S, "Eye"),
    "brow": d.line(F, "Brow"), "brow_side": d.line(S, "Brow"), "mouth": d.line(F, "Mouth"), "mouth_side": d.line(S, "Mouth"),
    "ear": d.line(S, "Ear"), "ear_front": d.line(F, "Ear"),
}, volume, gap=0.01, cheek=CHEEK))
print(face.report())
f.add("Head", head(face), "Skin")
skin = host(dense_head(face))

thin = {"thickness": 0.0008, "sink": 0.0002, "crown": 0.2}
flat = {"mirror": True, "outline": False}
f.add("Eye white", plate(skin, expanded(d.line(F, "Eye"), 0.004), F, offset=-0.004, **thin), "White", **flat)
f.add("Iris", plate(skin, d.line(F, "Iris"), F, offset=-0.003, **thin), "Iris", **flat)
f.add("Pupil", plate(skin, d.line(F, "Pupil"), F, offset=-0.002, **thin), "Pupil", **flat)
f.add("Lash", plate(skin, d.line(F, "Lash"), F, offset=0.0006, spacing=0.005, **thin), "Lash", **flat)
f.add("Brow", plate(skin, d.line(F, "Brow"), F, offset=0.0006, spacing=0.006, **thin), "Brow", **flat)
f.add("Lip line", strip(skin, spots_of(d.line(F, "Mouth"), F, skin), width=0.002, thickness=0.0006), "Lips", outline=False)

f.add("Hair cap", loft(wide, deep, end="crown", rings=14, around=48, thickness=0.004, lower=(1, d.line(S, "Hair border"))), "Hair")
f.add("Hair roots", scalp(face), "Hair", outline=False)
f.add("Bang", band([d.line(F, "Bang a"), d.line(F, "Bang b")], volume, F, thickness=0.006, root=0.004), "Hair")
lock = two_views([d.line(F, "Side lock a"), d.line(F, "Side lock b")], [d.line(S, "Side lock a"), d.line(S, "Side lock b")])
f.add("Side lock", band(lock, thickness=0.006), "Hair", mirror=True)

arm = [[0.0, -0.022, 0.022], [0.2448, -0.016, 0.016]]
f.add("Arm", loft(arm, arm, path=[[0.0589, 0.0341, 0.6466], [0.182, -0.012, 0.44]], around=16, rings=9, round_start=0.022, joints=[[0.1102, 0.03, 4]]), "Skin", mirror=True)
f.add("Hand", bring(HERE / "hand.blend", "Mitten", [[0.182, -0.012, 0.44], [0.2167, -0.0171, 0.377]]), "Skin", mirror=True)
leg = d.rows([0.27, 0.21, 0.15, 0.09, 0.062], [(F, "Leg in"), (F, "Leg out")], [(S, "Leg front"), (S, "Leg back")])
f.add("Leg", tube([[0.32, *leg[0][1:]], *leg, [0.02, *leg[-1][1:]]], around=16, along=10), "Skin", mirror=True)

DRESS = [
    [0.280, 0.130, -0.110, 0.112], [0.400, 0.098, -0.082, 0.090], [0.500, 0.066, -0.050, 0.058],
    [0.580, 0.076, -0.062, 0.066], [0.630, 0.080, -0.048, 0.080], [0.655, 0.056, -0.030, 0.078],
]
dress = f.add("Dress", tube(DRESS, around=32, along=16, thickness=0.004), "Dress")
waist = d.rows([0.485, 0.4985, 0.512], [(F, "Dress"), (F, "Dress mirrored")], [(S, "Dress front"), (S, "Dress back")])
f.add("Belt", swollen(tube(waist, around=32, along=3), 0.004), "Belt")
f.add("Shoe", ball([0.05, -0.014, 0.026], [0.028, 0.05, 0.026]), "Shoe", mirror=True)

f.add("Button", plate(host(dress), disc([0.0, 0.575], 0.013, 48), F, thickness=0.003, corners=None), "Button")
f.add("Earring", ball([0.103, 0.036, 0.776], 0.009, 4), "Earring", mirror=True)
f.add("Earring hook", ball([0.0986, 0.0334, 0.7868], 0.004, 4), "Earring", mirror=True)
f.save(out)
