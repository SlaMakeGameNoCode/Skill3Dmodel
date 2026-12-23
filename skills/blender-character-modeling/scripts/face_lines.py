import numpy as np

from section_loft import distance_along, monotone, turn

LINES = {"profile", "throat", "nape", "jaw", "jawline", "neck", "eye", "eye_side", "brow", "brow_side", "mouth", "mouth_side", "ear", "ear_front"}
NEEDED = {"profile", "throat", "jaw", "jawline", "neck", "eye", "mouth", "ear"}
SOFT = 0.2
CHEEK = 1.45
PRESSED = 0.06
HUMAN = {"eyes": 0.45, "breadth": 0.66, "length": 0.86, "brow": 0.11, "neck": 1.06, "crown": 2.1}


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


def wedge(near, half, side, front=None):
    powers = np.linspace(1.05, 2.8, 351)
    shares = np.array([[turn(np.array(x / half), p, SOFT) for p in powers] for x, _ in near])
    fronts = np.array([(y - side * share) / (1 - share) for (_, y), share in zip(near, shares)])
    gap = np.abs(fronts[0] - (fronts[1] if front is None else front))
    best = int(np.argmin(gap))
    return float(powers[best]), float(fronts[:, best].mean() if front is None else front)


class Face:
    def __init__(self, lines, hair=None, gap=0.01, **human):
        missing = NEEDED - set(lines)
        if missing or set(lines) - LINES:
            raise ValueError(f"head lines: missing {sorted(missing)}, unknown {sorted(set(lines) - LINES)}")
        if set(human) - set(HUMAN):
            raise ValueError(f"head: unknown keys {sorted(set(human) - set(HUMAN))}. Allowed: {sorted(HUMAN)}")
        self.human = HUMAN | human
        self.hair, self.gap = hair, gap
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
        self.miss = {"eye": np.zeros(2), "brow": np.zeros(1), "mouth": np.zeros(1)}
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
        for name in self.miss:
            own, wanted = self.corners(name)
            if own is not None:
                depth = surface(own)[:, 1]
                found[name] = np.array([depth.min(), depth.max()] if name == "eye" else [depth.max()]) - wanted
        return found

    def correct(self, surface):
        for name, gap in self.off(surface).items():
            self.miss[name] += gap
        self.aim()

    def settled(self, surface):
        deep, spot = max(self.pressed)
        if deep > PRESSED * self.tall:
            raise ValueError(
                f"The hair volume cuts {deep:.4f} into the head at {np.round(spot, 3).tolist()}. Hair lies outside the skull: "
                "raise, widen or deepen the volume there, give its section a higher power, or lower gap. A design with a smaller skull takes its proportions in human"
            )
        self.gaps = {name: round(float(np.abs(gap).max()), 4) for name, gap in self.off(surface).items()}
        far = [f"the {name} by {gap}" for name, gap in self.gaps.items() if gap > 0.03 * self.tall]
        if far:
            raise ValueError(
                f"No face carries both views: the side view misses the front view at {', '.join(far)}. Check those outlines and axis_x of both views. "
                "When hair covers one end of such a line in one of the views, leave its _side curve out of the head"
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
        half = self.human["breadth"] / 2 * self.tall
        outline = rising(jaw)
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
        self.outline = knots[np.argsort(knots[:, 1])]
        below = self.throat[: self.bend + 1]
        self.jawline = rising(np.vstack([below, jawline[jawline[:, 1] > below[:, 1].max() + 0.004 * self.tall]]))
        low = neck[np.argsort(neck[:, 1])]
        self.neck = lambda z: np.interp(z, low[:, 1], low[:, 0])
        self.neck_half = float(np.median(low[:, 0]))
        self.lobe = [float(self.across(self.lobe[1])), *self.lobe]
        nose_bridge = float(self.nose_high[0])
        self.front_eye, self.eye_power = nose_bridge + 0.02 * self.tall, 1.7
        own, seen = self.corners("eye")
        if own is not None:
            first, last = seen - self.miss["eye"]
            inner, outer = own[:, 0].min(), own[:, 0].max()
            self.eye_power, self.front_eye = wedge([(inner + 0.2 * (outer - inner), first), (outer, last)], *self.rim_at(self.eye_level))
        lips = float(np.interp(self.mouth_level, self.profile[:, 1], self.profile[:, 0]))
        self.mouth_power = CHEEK
        own, seen = self.corners("mouth")
        if own is not None:
            self.mouth_power, _ = wedge([(self.mouth_half, float((seen - self.miss["mouth"])[0]))], *self.rim_at(self.mouth_level), lips)
        self.front_brow = self.front_eye - 0.022 * self.tall
        if self.profile[-1, 1] > (self.eye_level + self.brow) / 2:
            self.front_brow = float(np.interp(self.brow, self.profile[:, 1], self.profile[:, 0]))
        self.brow_power = self.eye_power + 0.12
        own, seen = self.corners("brow")
        if own is not None:
            self.brow_power, _ = wedge([(own[0, 0], float((seen - self.miss["brow"])[0]))], *self.rim_at(own[0, 1]), self.front_brow)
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
        return monotone(self.outline[:, 1], self.outline[:, 0], np.clip(z, self.outline[0, 1], self.wide))

    def bare(self, z):
        p = self.profile
        low = p[p[:, 1] <= self.nose_low[1] + 1e-9]
        knots = np.vstack([even(low, 12)[:, ::-1], [[self.eye_level, self.front_eye], [self.brow, self.front_brow]]])
        knots = knots[np.argsort(knots[:, 0])]
        return monotone(knots[:, 0], knots[:, 1], z)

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
            behind = lambda level, plain: float(np.interp(level, self.nape[:, 1], self.nape[:, 0]))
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
        fade = np.clip(1 - np.linspace(0, 1, count) / 0.6, 0, 1)[:, None] ** 2
        for t in (0.35, 0.7):
            soft = inner + (rim - inner) * t
            under = np.array([np.interp((1 - t) * run[bend], run, throat[:, i]) for i in range(2)])
            soft[:count, 1:] += fade * (under - soft[0, 1:])
            rows.append(soft)
        self.chin_row = len(rows)
        rows.append(rim)
        size = [lobe[0], lobe[1] - jaw[0, 1], lobe[2] - jaw[0, 2]]
        shape = (jaw - jaw[0]) / size
        part = distance_along(jaw) / distance_along(jaw)[-1]
        chin, mouth = self.chin[1], self.mouth_level
        levels = [*(chin + (mouth - chin) * np.array([0.12, 0.3, 0.52, 0.76, 1.0])), *(mouth + (self.eye_level - mouth) * np.array([0.25, 0.5, 0.75, 1.0])), self.brow]
        shares = np.array([(z - chin) / (self.brow - chin) for z in levels])
        for z, share in zip(levels, shares):
            up = lobe[2] + (self.brow - lobe[2]) * share
            side = [float(self.across(up)), lobe[1] + (self.ear_axis - lobe[1]) * share, up]
            front = float(self.bare(z))
            arc = self.section(side, front, z, count)
            plain = np.column_stack([arc[:, 0] / side[0], (arc[:, 1] - front) / (side[1] - front)])
            plain = np.column_stack([plain, plain[:, 1]])
            mix = np.clip(share / 0.24, 0, 1)
            mix = mix * mix * (3 - 2 * mix)
            own = np.column_stack([np.interp(np.linspace(0, 1, count), part, shape[:, i]) for i in range(3)])
            q = own * (1 - mix) + plain * mix
            row = np.column_stack([q[:, 0] * side[0], front + q[:, 1] * (side[1] - front), z + q[:, 2] * (up - z)])
            limit = np.where(row[:, 2] < lobe[2], self.across(row[:, 2]), np.inf)
            row[:, 0] = np.minimum(row[:, 0], limit)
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
                front += float(np.interp(seen, self.profile[:, 1], self.profile[:, 0]) - plain(seen)) * (1 - over) ** 2
            side = self.ear_axis + (middle - self.ear_axis) * 0.5
            power = self.brow_power + (2.1 - self.brow_power) * min(1.0, 1.6 * t)
            rows.append(ring([front, z], [half, side, z], [back, z], power, 2.2, SOFT * (1 - t)))
        self.rows = [self.clear(row) if k > self.chin_row else row for k, row in enumerate(rows)]

    def clear(self, row):
        if self.hair is None:
            return row
        out = row.copy()
        for k, p in enumerate(row):
            if p[2] < self.brow and p[1] < self.ear_axis:
                continue
            hit, _, tri, _ = self.hair.tree.find_nearest(p.tolist())
            normal = self.hair.smooth_normal(tri, np.array(hit))
            deep = (np.array(hit) - p) @ normal
            room = self.gap * float(np.interp(p[1], [self.front_brow, self.ear_axis], [0.25, 1.0]))
            if deep < room:
                self.pressed.append((room - deep, tuple(p)))
                out[k] = p - normal * (room - deep) * [0 if p[0] == 0 else 1, 1, 1]
        return out

    def section(self, side, front, z, count):
        lines = {p: oval(side[0], front, side[1], p, 400, SOFT) for p in {self.mouth_power, max(self.mouth_power, CHEEK), self.eye_power, self.brow_power}}
        lips, cheek = lines[self.mouth_power], lines[max(self.mouth_power, CHEEK)]
        away = np.clip((lips[:, 0] / self.mouth_half - 1) / 1.6, 0, 1)
        lips = lips + (cheek - lips) * (away * away * (3 - 2 * away))[:, None]
        knots = [(self.mouth_level, lips), (self.eye_level, lines[self.eye_power]), (self.brow, lines[self.brow_power])]
        (low, first), (high, second) = knots[:2] if z <= self.eye_level else knots[1:]
        t = np.clip((z - low) / (high - low), 0, 1)
        return even(first, count) * (1 - t) + even(second, count) * t

    def ridge(self, levels, depths):
        up, tall = self.profile, self.tall
        low, high = float(self.chin[1]), float(up[-1, 1])
        z = np.linspace(low, high, 96)
        rise = np.interp(z, np.maximum.accumulate(levels), depths) - np.interp(z, up[:, 1], up[:, 0])
        rise[0] = 0
        end = max(self.eye_level, high) + 0.02 * tall
        soft = (self.eye_level + self.brow) / 2
        knots = [
            (low, 0.10), (self.mouth_level, max(1.2 * self.mouth_half / tall, 0.05)), (self.nose_low[1], 0.034), (self.nose_tip[1], 0.030),
            (self.nose_high[1], 0.021), (max(soft, self.nose_high[1] + 0.01 * tall), 0.026), (self.brow + 0.01 * tall, 0.10), (self.top, 0.24),
        ]
        z, rise = np.append(z, end), np.append(rise, 0.0)
        return z, rise, tall * monotone(*np.array(knots).T, z)

    def report(self):
        return {
            "chin_to_crown": round(self.tall, 4),
            "breadth": round(2 * self.half, 4),
            "length": round(self.back - self.front_brow, 4),
            "breadth_to_height": round(2 * self.half / self.tall, 3),
            "length_to_height": round((self.back - self.front_brow) / self.tall, 3),
            "eye_power": round(self.eye_power, 2),
            "mouth_power": round(self.mouth_power, 2),
            "brow_power": round(self.brow_power, 2),
            "side_view_off": self.gaps,
        }
