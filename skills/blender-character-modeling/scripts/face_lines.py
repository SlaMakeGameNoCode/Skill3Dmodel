import numpy as np

from section_loft import distance_along, flowing, monotone, spline, turn

LINES = {"profile", "throat", "nape", "jaw", "jawline", "neck", "eye", "eye_side", "brow", "brow_side", "mouth", "mouth_side", "ear", "ear_front"}
NEEDED = {"profile", "throat", "jaw", "jawline", "neck", "eye", "mouth", "ear"}
SOFT = 0.2
PRESSED = 0.06
APART = 0.03
BACK = (5, 15, 30, 50, 75)
ROWS = ("chin", "mouth", "nose", "eye", "brow")
FORWARD = 0.07
TEMPLE = ((0.4, 0.64), (1.0, 0.83), (1.46, 0.935), (2.0, 0.993), (3.0, 1.0))
HUMAN_CHEEK = {"chin": (33, 52, 73, 91, 96), "mouth": (23, 54, 79, 94, 100), "nose": (32, 68, 85, 94, 99), "eye": (57, 70, 81, 92, 98), "brow": (38, 59, 74, 89, 97)}
HUMAN = {"eyes": 0.45, "breadth": 0.66, "length": 0.86, "brow": 0.11, "neck": 1.06, "crown": 2.1, "base": 0.8, "nose": 1.0}


def even(line, count):
    s = distance_along(line)
    at = np.linspace(0, s[-1], count)
    return np.stack([np.interp(at, s, line[:, i]) for i in range(line.shape[1])], axis=1)


def oval(half, front, side, power, count=80, soft=0.0):
    share = np.sin(np.linspace(0, np.pi / 2, count))
    line = np.stack([half * share, front + (side - front) * turn(share, power, soft)], axis=1)
    return line


def rising(line):
    keep = np.concatenate([[True], line[1:, 1] > np.maximum.accumulate(line[:, 1])[:-1] + 1e-6])
    return line[keep]


def cheek_table(cheek):
    if not isinstance(cheek, dict) or set(cheek) != set(ROWS):
        human = ", ".join(f"{name} {list(row)}" for name, row in HUMAN_CHEEK.items())
        raise ValueError(
            f"Face needs cheek, the table of how full the face is. The sheet does not show it, so type it: the rows {', '.join(ROWS)}, each with how wide "
            f"the face is at that height, in percent of its half width there, {', '.join(map(str, BACK))} percent of the way back from its middle line to the ear. "
            f"A human head has {human}. A drawn face is rounder in front: see Bald head in build-parts.md"
        )
    table = np.array([cheek[name] for name in ROWS], float)
    if table.shape != (len(ROWS), len(BACK)) or (np.diff(table, axis=1, prepend=0, append=100) < 0).any():
        raise ValueError(f"Every cheek row holds {len(BACK)} rising percentages of the half width, such as 25, 49, 73, 90, 99")
    return table / 100


def mirrored_ends(knots, values):
    knots, values = np.asarray(knots, float), np.asarray(values, float)
    return (
        np.concatenate([[2 * knots[0] - knots[1]], knots, [2 * knots[-1] - knots[-2]]]),
        np.concatenate([values[1:2], values, values[-2:-1]]),
    )


def widths(row, angle):
    row = np.atleast_2d(row)
    at = np.arccos(1 - np.array(BACK) / 100)
    knots = np.concatenate([-at[::-1], [0], at, [np.pi / 2], np.pi - at[::-1], [np.pi]])
    one, none = np.ones((len(row), 1)), np.zeros((len(row), 1))
    values = np.hstack([-row[:, ::-1], none, row, one, row[:, ::-1], none])
    basis = spline(knots, np.eye(len(knots)), np.ravel(angle))
    return np.clip((basis * values).sum(axis=1), 0, 1)


class Face:
    def __init__(self, lines, hair=None, gap=0.01, cheek=None, **human):
        missing = NEEDED - set(lines)
        if missing or set(lines) - LINES:
            raise ValueError(f"head lines: missing {sorted(missing)}, unknown {sorted(set(lines) - LINES)}")
        if set(human) - set(HUMAN):
            raise ValueError(f"head: unknown keys {sorted(set(human) - set(HUMAN))}. Allowed: {sorted(HUMAN)}")
        self.human = HUMAN | human
        self.hair, self.gap = hair, gap
        self.cheek = cheek_table(cheek)
        profile, throat = np.asarray(lines["profile"], float), np.asarray(lines["throat"], float)
        profile = profile if profile[0, 1] < profile[-1, 1] else profile[::-1]
        near = np.linalg.norm(throat[[0, -1]] - profile[0], axis=1)
        throat = throat if near[0] < near[1] else throat[::-1]
        jaw, jawline, neck = (np.asarray(lines[k], float).copy() for k in ("jaw", "jawline", "neck"))
        for line in (jaw, neck):
            line[:, 0] = np.abs(line[:, 0])
        jaw = jaw if jaw[0, 1] < jaw[-1, 1] else jaw[::-1]
        jawline = jawline if jawline[0, 0] < jawline[-1, 0] else jawline[::-1]
        self.ear, self.ear_front = np.asarray(lines["ear"], float), lines.get("ear_front")
        jawline = self.before_ear(jawline)
        self.chin = profile[0]
        self.eye = np.asarray(lines["eye"], float).copy()
        self.eye[:, 0] = np.abs(self.eye[:, 0])
        self.eye_level = float((self.eye[:, 1].min() + self.eye[:, 1].max()) / 2)
        tall = self.eye_level - self.chin[1]
        if abs(jaw[0, 1] - self.chin[1]) > 0.06 * tall:
            raise ValueError(
                f"The chin sits at {jaw[0, 1]:.4f} in the front view and {self.chin[1]:.4f} in the side view. Correct top_y and ground_y of one view first"
            )
        mouth = np.asarray(lines["mouth"], float)
        self.mouth_half = float(np.abs(mouth[:, 0]).max())
        self.mouth_level = float(np.interp(0.0, *mouth[np.argsort(mouth[:, 0])].T)) if mouth[:, 0].min() < 0 < mouth[:, 0].max() else float(mouth[np.argmin(np.abs(mouth[:, 0])), 1])
        self.mouth_corner = float(mouth[np.argmax(np.abs(mouth[:, 0])), 1])
        self.nape = np.asarray(lines["nape"], float) if "nape" in lines else None
        if self.nape is not None:
            self.nape = rising(self.nape[np.argsort(self.nape[:, 1])])
        self.build_middle(profile, throat)
        self.drawn = jaw, jawline, neck, lines
        self.miss = 0.0
        self.aim()

    def before_ear(self, jawline):
        low, high = self.ear[:, 0].min(), self.ear[:, 0].max()
        end = low + 0.25 * (high - low)
        past = np.flatnonzero(jawline[:, 0] >= end)
        if not len(past):
            return jawline
        if past[0] < 3:
            raise ValueError("The jawline has to run from under the chin to the front of the ear lobe")
        a, b = jawline[past[0] - 1 : past[0] + 1]
        return np.vstack([jawline[: past[0]], a + (b - a) * (end - a[0]) / (b[0] - a[0])])

    def aim(self):
        self.build_skull(*self.drawn)
        self.build_rows(self.throat)

    def corners(self, name):
        lines = self.drawn[-1]
        if f"{name}_side" not in lines or name not in lines:
            return None, None
        own, seen = np.asarray(lines[name], float) * [1, 1], np.asarray(lines[f"{name}_side"], float)[:, 0]
        own[:, 0] = np.abs(own[:, 0])
        if name == "eye":
            return own, np.array([seen.min(), seen.max()])
        return own[[np.argmax(own[:, 0])]], np.array([seen.max()])

    def off(self, surface):
        found = {}
        for name in ("eye", "brow", "mouth"):
            own, wanted = self.corners(name)
            if own is not None:
                depth = surface(own)[:, 1]
                found[name] = np.array([depth.min(), depth.max()] if name == "eye" else [depth.max()]) - wanted
        return found

    def correct(self, off):
        self.miss += float(off["eye"].mean()) if "eye" in off else 0.0
        self.aim()

    def settle(self, off, miss):
        self.miss = miss
        self.aim()
        self.gaps = {name: round(float(np.abs(gap).max()), 4) for name, gap in off.items()}
        for name, gap in self.gaps.items():
            if gap > APART * self.tall:
                print(
                    f"look at the {name}: the head and the side view put it {gap} apart in depth. Artists draw it off in one of the two views. "
                    f"The cheek decides: change the {name} row only when the head looks wrong from 40 degrees"
                )
        deep, spot = max(self.pressed)
        if deep > PRESSED * self.tall:
            print(
                f"look at the hair volume: it cuts {deep:.4f} into the head at {np.round(spot, 3).tolist()}, and the skull gave way. "
                "Raise, widen or deepen the volume there, or lower gap"
            )

    def build_middle(self, profile, throat):
        self.throat = throat
        chord = throat[-1] - throat[0]
        self.bend = int(np.argmax(np.abs((throat[:, 0] - throat[0, 0]) * chord[1] - (throat[:, 1] - throat[0, 1]) * chord[0])))
        up = rising(profile)
        tip = int(np.argmin(up[:, 0]))
        level = up[:, 1]
        under = np.flatnonzero((level > self.mouth_level) & (np.arange(len(up)) < tip))
        above = np.flatnonzero((np.arange(len(up)) > tip) & (level < self.eye_level))
        if not len(under) or not len(above):
            raise ValueError("The profile has to run from the chin over the mouth and the nose to the bridge")
        self.nose_low = up[under[np.argmax(up[under, 0])]]
        self.nose_high = up[above[np.argmax(up[above, 0])]]
        self.nose_tip = up[tip]
        self.profile = up

    def build_skull(self, jaw, jawline, neck, lines):
        free = self.chin[1] + (self.eye_level - self.chin[1]) / self.human["eyes"]
        self.top = free if self.hair is None else min(free, float(self.hair.points[:, 2].max()) - self.gap)
        self.tall = self.top - self.chin[1]
        self.brow = self.eye_level + self.human["brow"] * self.tall
        ear_low, ear_high = self.ear.min(axis=0), self.ear.max(axis=0)
        self.ear_axis = float(ear_low[0] + 0.25 * (ear_high[0] - ear_low[0]) + 0.02 * self.tall)
        self.pressed = [(free - self.top, (0.0, self.ear_axis, self.top))]
        self.lobe = jawline[-1]
        outline = rising(jaw)
        level = np.interp(outline[-1, 1], [self.chin[1], self.mouth_level, self.eye_level, self.brow], [0, 1, 2, 3])
        half = max(self.human["breadth"] / 2 * self.tall, float(outline[-1, 0] / np.interp(level, *np.array(TEMPLE).T)))
        self.wide = float(self.brow + 0.05 * self.tall)
        if self.hair is not None:
            levels = np.linspace(self.brow, self.wide + 0.1 * self.tall, 5)
            room = min(self.reach([0, self.ear_axis, z], [1, 0, 0]) for z in levels) - self.gap
            self.pressed.append((half - room, (half, self.ear_axis, self.wide)))
            half = min(half, room)
        half = max(half, 1.02 * outline[:, 0].max())
        self.half = half
        keep = outline[:, 1] < self.wide - 0.12 * self.tall
        knots = np.vstack([even(outline[keep], 24), [[half, self.wide]]])
        knots = knots[np.argsort(knots[:, 1])]
        levels = np.linspace(knots[0, 1], self.wide, 300)
        start = int(np.searchsorted(levels, self.mouth_level))
        self.outline = np.column_stack([monotone(knots[:, 1], knots[:, 0], levels), levels])
        self.outline[start:, 0] = flowing(self.outline[start:, 0], 3e4, held=(0, 299 - start))
        below = self.throat[1 : self.bend + 1]
        below = below[(below[:, 0] < jawline[0, 0]) & (below[:, 1] < jawline[0, 1])]
        self.jawline = rising(np.vstack([self.throat[:1], below, jawline]))
        low = neck[np.argsort(neck[:, 1])]
        self.neck = lambda z: np.interp(z, low[:, 1], low[:, 0])
        self.neck_half = float(np.median(low[:, 0]))
        self.lobe = [float(self.across(self.lobe[1])), *self.lobe]
        nose_bridge = float(self.nose_high[0])
        self.front_eye = nose_bridge + 0.02 * self.tall
        own, seen = self.corners("eye")
        if own is not None:
            half, side = self.rim_at(self.eye_level)
            inner, outer = own[:, 0].min(), own[:, 0].max()
            angle = np.linspace(0, np.pi / 2, 400)
            back = np.interp(np.array([inner + 0.2 * (outer - inner), outer]) / half, widths(self.cheek[ROWS.index("eye")], angle), 1 - np.cos(angle))
            front = float(((seen - self.miss - side * back) / (1 - back)).mean())
            self.front_eye = float(np.clip(front, nose_bridge, nose_bridge + 0.06 * self.tall))
        self.front_brow = self.front_eye - 0.022 * self.tall
        if self.profile[-1, 1] > (self.eye_level + self.brow) / 2:
            self.front_brow = float(np.interp(self.brow, self.profile[:, 1], self.profile[:, 0]))
        self.build_base()
        back = self.front_brow + self.human["length"] * self.tall
        if self.hair is not None:
            room = self.reach([0, self.ear_axis, self.brow], [0, 1, 0]) + self.ear_axis - self.gap
            self.pressed.append((back - room, (0.0, back, self.brow)))
            back = min(back, room)
        self.back = back

    def rim_at(self, z):
        share = min(1.0, (z - self.chin[1]) / (self.brow - self.chin[1]))
        up = self.lobe[2] + (self.brow - self.lobe[2]) * share
        return float(self.across(max(up, z))), self.lobe[1] + (self.ear_axis - self.lobe[1]) * share

    def reach(self, start, way):
        hit = self.hair.tree.ray_cast([float(v) for v in start], way)[0]
        if hit is None:
            raise ValueError(f"The hair volume leaves the head open around {np.round(start, 3).tolist()}. Close it above the brow")
        return float((np.array(hit) - start) @ np.array(way, float))

    def across(self, z):
        return np.interp(z, self.outline[:, 1], self.outline[:, 0])

    def bare(self, z):
        return np.interp(z, *self.base)

    def build_base(self):
        p, chin, mouth, eye = self.profile, self.chin, self.mouth_level, self.eye_level
        tall = eye - chin[1]
        at = lambda z: float(np.interp(z, p[:, 1], p[:, 0]))
        pad = chin[1] + 0.35 * (mouth - chin[1])
        share = (mouth - pad) / (eye - pad)
        lips = max(at(mouth), at(pad) + (self.front_eye - at(pad)) * share - FORWARD * tall)
        s = np.linspace(0, 1, 40)
        drawn = np.array([at(z) for z in chin[1] + (mouth - chin[1]) * s])
        curves = [chin[0] + (lips - chin[0]) * (1 - (1 - s) ** power) for power in np.linspace(1.2, 8, 69)]
        below = min(curves, key=lambda y: ((y - drawn) ** 2).sum())
        levels = np.linspace(chin[1], self.brow, 300)
        depth = np.where(levels < mouth, np.interp(levels, chin[1] + (mouth - chin[1]) * s, below), 0.0)
        upper = np.clip((levels - mouth) / (eye - mouth), 0, 1)
        depth = np.where(levels >= mouth, lips + (self.front_eye - lips) * upper - 0.05 * tall * upper * (1 - upper), depth)
        depth = np.where(levels > eye, self.front_eye + (self.front_brow - self.front_eye) * (levels - eye) / (self.brow - eye), depth)
        self.base = levels, flowing(depth, 2e4, held=(0, 1, 2, 3, 299))

    def fullness(self, z):
        chin, mouth = self.chin[1], self.mouth_level
        levels, table = mirrored_ends([chin + 0.4 * (mouth - chin), mouth, self.nose_tip[1], self.eye_level, self.brow], self.cheek)
        return spline(levels, table, np.clip(z, levels[1], levels[-2]))

    def edge(self, z, jaw):
        run = np.interp(z, jaw[:, 2], jaw[:, 1])
        slope = (jaw[-1, 1] - jaw[-20, 1]) / (jaw[-1, 2] - jaw[-20, 2])
        run = run + np.maximum(z - jaw[-1, 2], 0) * slope
        ear = self.lobe[1] + (self.ear_axis - self.lobe[1]) * np.clip((z - self.lobe[2]) / (self.brow - self.lobe[2]), 0, 1)
        soft = 0.03 * self.tall
        low = np.minimum(run, ear)
        return low - soft * np.log1p(np.exp(-np.abs(run - ear) / soft))

    def arc(self, half, front, side, row, count):
        angle = np.linspace(0, np.pi / 2, 400)
        return even(np.stack([half * widths(row, angle), front + (side - front) * (1 - np.cos(angle))], axis=1), count)

    def jaw_row(self, count=80):
        low, high = self.outline[0, 1], self.lobe[2]
        rim = self.outline[(self.outline[:, 1] < high) & (self.outline[:, 0] > 0.02 * self.tall)]
        rim = np.vstack([[0.0, low], rim, [float(self.across(high)), high]])
        climb = (rim[:, 1] - low) / (high - low)
        rim[:, 1] += (self.chin[1] - low) * (1 - climb) ** 2
        rim = even(rim[np.concatenate([[True], np.diff(rim[:, 1]) > 0])], count)
        y = np.interp(rim[:, 1], self.jawline[:, 1], self.jawline[:, 0])
        for _ in range(6):
            y[1:-1] = (y[:-2] + 2 * y[1:-1] + y[2:]) / 4
        blunt = 0.03 * self.tall * (1 - np.linspace(0, 1, count)) ** 2
        y = y[0] + np.sqrt((y - y[0]) ** 2 + blunt**2) - blunt
        return np.column_stack([rim[:, 0], np.maximum.accumulate(y) + np.arange(count) * 1e-9, rim[:, 1]])

    def build_rows(self, throat):
        jaw = self.jaw_row()
        count = len(jaw)
        lobe = jaw[-1]
        run = distance_along(throat)
        bend = self.bend
        corner, collar = throat[bend], throat[-1]
        way = (collar - corner) / max(np.linalg.norm(collar - corner), 1e-9)
        bottom = collar + way * 0.1 * self.tall
        deep = self.human["neck"] * 2 * self.neck_half
        nape_level = float(lobe[2] - 0.01 * self.tall)
        nape = min(corner[0] + deep, self.back - 0.02 * self.tall)
        behind = lambda level, plain: plain
        if self.nape is not None:
            line, base = self.nape, self.front_brow + self.human["base"] * (self.back - self.front_brow)
            if line[-1, 1] < nape_level and line[-1, 0] < base:
                line = np.vstack([line, [base, nape_level]])
            behind = lambda level, plain: float(np.interp(level, line[:, 1], line[:, 0]))
            nape = min(behind(nape_level, nape), self.back - 0.01 * self.tall)
        rows = []

        def ring(front, side, back, front_power, back_power, soft=0.0):
            a = oval(side[0], front[0], side[1], front_power, count, soft)
            b = oval(side[0], back[0], side[1], back_power, count)[::-1][1:]
            y = np.concatenate([a[:, 1], b[:, 1]])
            z = monotone([front[0], side[1], back[0]], [front[1], side[2], back[1]], y)
            return np.column_stack([np.concatenate([a[:, 0], b[:, 0]]), y, z])

        down = np.vstack([throat[bend:], bottom])
        drop = distance_along(down)
        for t, lift, power in ((0.0, 0.0, 2.1), (0.25, 0.21, 2.0), (0.5, 0.42, 1.8), (0.75, 0.62, 1.55), (1.0, 0.8, 1.25)):
            front = np.array([np.interp((1 - t) * drop[-1], drop, down[:, i]) for i in range(2)])
            plain = bottom[0] + (corner[0] - bottom[0]) * t
            level = bottom[1] + (lobe[2] - bottom[1]) * lift
            low = bottom[1] + (nape_level - bottom[1]) * lift
            back = [behind(low, plain + deep + (nape - corner[0] - deep) * t), low]
            side = [float(self.neck(level)), plain + 0.48 * (back[0] - plain), level]
            rows.append(ring(front, side, back, power, 2.1, SOFT))
        neck_top = rows[-1]
        rim_back = oval(lobe[0], nape, lobe[1], 2.0, count)[::-1][1:]
        rim_z = monotone([lobe[1], nape], [lobe[2], nape_level], rim_back[:, 1])
        rim = np.vstack([jaw, np.column_stack([rim_back, rim_z])])
        middle = np.array([even(neck_top[:count], count), even(neck_top[count - 1 :], count)])
        inner = np.vstack([middle[0], middle[1][1:]])
        fade = np.clip(1 - (np.linspace(0, 1, count) / 0.6) ** 2, 0, 1)[:, None] ** 2
        for t in (0.35, 0.7):
            soft = inner + (rim - inner) * t
            under = np.array([np.interp((1 - t) * run[bend], run, throat[:, i]) for i in range(2)])
            soft[:count, 1:] += fade * (under - soft[0, 1:])
            rows.append(soft)
        self.chin_row = len(rows)
        rows.append(rim)
        chin, mouth = self.chin[1], self.mouth_level
        levels = [*(chin + (mouth - chin) * np.array([0.12, 0.3, 0.52, 0.76, 1.0])), *(mouth + (self.eye_level - mouth) * np.array([0.25, 0.5, 0.75, 1.0])), self.brow]
        shares = np.array([(z - chin) / (self.brow - chin) for z in levels])
        way = 1 - np.cos(np.linspace(0, np.pi / 2, 400))
        for z, share in zip(levels, shares):
            up = lobe[2] + (self.brow - lobe[2]) * share
            side = [float(self.across(up)), lobe[1] + (self.ear_axis - lobe[1]) * share, up]
            front = float(self.bare(z))
            deep, high = front + (side[1] - front) * way, z + (up - z) * way
            middle = self.bare(high)
            back = np.clip((deep - middle) / np.maximum(self.edge(high, jaw) - middle, 1e-6), 0, 1)
            wide = self.across(high) * widths(self.fullness(high), np.arccos(1 - back))
            row = even(np.column_stack([wide, deep, high]), count)
            rise = np.sin(share * np.pi / 2) ** 1.25
            back = [nape + (self.back - nape) * rise, nape_level + (self.brow - nape_level) * share]
            rear = oval(side[0], back[0], side[1], 2.0 + 0.2 * share, count)[::-1][1:]
            level = monotone([side[1], back[0]], [up, back[1]], rear[:, 1])
            rows.append(np.vstack([row, np.column_stack([rear, level])]))
        middle = (self.front_brow + self.back) / 2
        curve = self.human["crown"]
        shrink = lambda z: (1 - np.clip((z - self.brow) / (self.top - self.brow), 0, 1) ** curve) ** (1 / curve)
        plain = lambda z: middle + (self.front_brow - middle) * shrink(z)
        last = self.profile[-1]
        for t in (0.24, 0.45, 0.63, 0.78, 0.9, 0.97):
            z = self.brow + (self.top - self.brow) * t
            wide = max(0.0, (z - self.wide) / (self.top - self.wide))
            half = float(self.across(z)) if z < self.wide else self.half * (1 - wide**curve) ** (1 / curve)
            front, back = float(plain(z)), middle + (self.back - middle) * float(shrink(z))
            if last[1] > self.brow:
                seen = min(z, last[1])
                over = np.clip((z - last[1]) / (self.top - last[1]), 0, 1)
                front += float(np.interp(seen, self.profile[:, 1], self.profile[:, 0]) - plain(seen)) * (1 - over * over * (3 - 2 * over))
            side = self.ear_axis + (middle - self.ear_axis) * 0.5
            oval_row = 1 - (1 - np.array(BACK) / 100) ** 2.1
            soft = self.cheek[-1] + (oval_row ** (1 / 2.1) - self.cheek[-1]) * min(1.0, 1.6 * t)
            a, b = self.arc(half, front, side, soft, count), oval(half, back, side, 2.2, count)[::-1][1:]
            rows.append(np.column_stack([np.vstack([a, b]), np.full(2 * count - 1, z)]))
        self.rows = rows[: self.chin_row + 1] + self.clear(np.array(rows[self.chin_row + 1 :]))

    def clear(self, rows):
        if self.hair is None:
            return list(rows)
        push, way = np.zeros(rows.shape[:2]), np.zeros(rows.shape)
        for i, row in enumerate(rows):
            for k, p in enumerate(row):
                hit, _, tri, _ = self.hair.tree.find_nearest(p.tolist())
                way[i, k] = self.hair.smooth_normal(tri, np.array(hit))
                if p[2] < self.brow and p[1] < self.ear_axis:
                    continue
                room = self.gap * float(np.interp(p[1], [self.front_brow, self.ear_axis], [0.25, 1.0]))
                push[i, k] = max(0.0, room - (np.array(hit) - p) @ way[i, k])
        if not push.any():
            return list(rows)
        spot = np.unravel_index(np.argmax(push), push.shape)
        self.pressed.append((float(push[spot]), tuple(rows[spot])))
        wide = np.concatenate([push[:, 12:0:-1], push, push[:, -2:-14:-1]], axis=1)
        wide = np.max([np.roll(wide, k, axis=1) for k in range(-6, 7)], axis=0)
        for _ in range(60):
            wide[:, 1:-1] = (wide[:, :-2] + 2 * wide[:, 1:-1] + wide[:, 2:]) / 4
        for _ in range(2):
            wide[1:-1] = np.maximum(wide[1:-1], (wide[:-2] + 2 * wide[1:-1] + wide[2:]) / 4)
        push = wide[:, 12:-12] * np.where((rows[..., 2] < self.brow) & (rows[..., 1] < self.ear_axis), 0, 1)
        flat = np.where(rows[..., :1] == 0, 0, 1) * [1, 0, 0] + np.array([0, 1, 1])
        return list(rows - way * push[..., None] * flat)

    def ridge(self, levels, depths):
        up, tall = self.profile, self.tall
        low, high = float(self.chin[1]), float(up[-1, 1])
        z = np.linspace(low, high, 96)
        rise = np.interp(z, np.maximum.accumulate(levels), depths) - np.interp(z, up[:, 1], up[:, 0])
        rise[0] = 0
        if high > self.eye_level:
            late = np.clip((z - self.eye_level) / (high - self.eye_level), 0, 1)
            rise *= 1 - late * late * (3 - 2 * late)
        end = max(self.eye_level, high) + 0.02 * tall
        soft = (self.eye_level + self.brow) / 2
        knots = [
            (low, 0.10), (self.mouth_level, max(0.6 * self.mouth_half / tall, 0.04)), (self.nose_low[1], 0.034 * self.human["nose"]), (self.nose_tip[1], 0.030 * self.human["nose"]),
            (self.nose_high[1], 0.021 * self.human["nose"]), (max(soft, self.nose_high[1] + 0.01 * tall), 0.026), (self.brow + 0.01 * tall, 0.10), (self.top, 0.24),
        ]
        z, rise = np.append(z, end), np.append(rise, 0.0)
        return z, rise, tall * monotone(*np.array(knots).T, z)

    def marks(self):
        levels = {"chin": self.chin[1], "mouth": self.mouth_level, "nose": self.nose_tip[1], "eye": self.eye_level, "brow": self.brow}
        return {
            "levels": {name: round(float(z), 5) for name, z in levels.items()},
            "jaw": even(rising(self.drawn[0]), 40).round(5).tolist(),
            "profile": even(self.profile, 60).round(5).tolist(),
            "ear_front": round(float(self.ear[:, 0].min()), 5),
        }

    def report(self):
        return {
            "chin_to_crown": round(float(self.tall), 4),
            "breadth": round(float(2 * self.half), 4),
            "length": round(float(self.back - self.front_brow), 4),
            "breadth_to_height": round(float(2 * self.half / self.tall), 3),
            "length_to_height": round(float((self.back - self.front_brow) / self.tall), 3),
            "side_view_off": self.gaps,
        }
