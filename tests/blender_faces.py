import sys
from pathlib import Path

import numpy as np

drawing, doll, scripts = sys.argv[sys.argv.index("--") + 1 :][:3]
sys.path.insert(0, scripts)
from edge_flow import CORNER_LIMITS, corner_angles
from head_cage import crossed
from shape_kit import Drawing, Face, fitted, head, host, loft

sys.path.insert(0,str(Path(doll).parent.parent))
from lesson import DollLines
d = DollLines()
F, S = "front", "side"
source = Path(doll).read_text(encoding="utf-8")
typed = {"host": host, "loft": loft}
exec(source[source.index("MASS = [") : source.index("face = fitted(")], typed)


def built(smile, wide):
    eye, mouth = d.line(F, "Eye"), np.array([[0, 0.742], [0.0125, 0.742 + 0.25 * smile], [0.0225, 0.742 + smile]])
    inner, outer = eye[:, 0].min(), eye[:, 0].max()
    eye = np.column_stack([inner + (eye[:, 0] - inner) * (wide - inner) / (outer - inner), eye[:, 1]]) if wide else eye
    return fitted(Face({
        "profile": d.line(S, "Profile"), "throat": d.line(S, "Throat"), "nape": d.line(S, "Nape"), "jawline": d.line(S, "Jawline"),
        "jaw": d.line(F, "Jaw"), "neck": d.line(F, "Neck"), "eye": eye, "eye_side": d.line(S, "Eye"), "mouth": mouth, "mouth_side": d.line(S, "Mouth"), "ear": d.line(S, "Ear"),
    }, typed["volume"], gap=0.01, cheek=typed["CHEEK"]))


found = {}
for name, smile, wide in (("grin", 0.0110, None), ("sad", -0.0055, None), ("wide eye", 0.0, 0.082), ("grin under wide eyes", 0.0110, 0.082)):
    cage = head(built(smile, wide))
    corners = np.array(cage.faces)
    angles = corner_angles(cage.points[corners])[0]
    found[name] = int(((angles < CORNER_LIMITS[0]) | (angles > CORNER_LIMITS[1])).any(axis=1).sum()), len(crossed(cage.points, corners))
print("Skewed and crossing quads:", found, flush=True)
assert not any(sum(counts) for counts in found.values()), found
