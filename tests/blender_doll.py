import json
import sys
from pathlib import Path

import bpy
import numpy as np

UNIT = 1 / 560
SIZE = 420, 620
AXIS, GROUND = 210, 590
FINE = 3
INK = "#1c1a22"
LOOKS = {
    "Skin": "#f6d7bd", "White": "#f4f4f6", "Iris": "#3b7fb0", "Pupil": "#152433", "Lash": "#26202a", "Brow": "#5a3a2c",
    "Lips": "#a4504a", "Hair": "#7a4a32", "Dress": "#b8374a", "Belt": "#e0b44c", "Button": "#f0e6c8", "Shoe": "#35363f", "Earring": "#4fb3a4",
    "Stripe": "#f1c8b0",
}


def smooth(points, count=40):
    p = np.array(points, float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    way = np.gradient(p, s, axis=0)
    at = np.linspace(0, s[-1], count)
    k = np.clip(np.searchsorted(s, at, side="right") - 1, 0, len(s) - 2)
    h = (s[k + 1] - s[k])[:, None]
    t = ((at - s[k])[:, None]) / h
    return (2 * t**3 - 3 * t**2 + 1) * p[k] + (t**3 - 2 * t**2 + t) * h * way[k] + (3 * t**2 - 2 * t**3) * p[k + 1] + (t**3 - t**2) * h * way[k + 1]


def oval(across, up, wide, tall, lean=0.0, count=40):
    a = np.linspace(0, 2 * np.pi, count, endpoint=False)
    x, z = wide * np.cos(a), tall * np.sin(a)
    return np.stack([across + x + lean * z, up + z], axis=1)


def rails(start, end, first, last):
    a, b = np.array(start, float), np.array(end, float)
    way = (b - a) / np.linalg.norm(b - a)
    side = np.array([-way[1], way[0]])
    return np.array([a + side * first, b + side * last]), np.array([a - side * first, b - side * last])


def tube(start, end, first, last, round_start=False, round_end=False):
    left, right = rails(start, end, first, last)
    turn = np.linspace(0, np.pi, 14)[1:-1, None]

    def cap(p, q):
        middle, half = (p + q) / 2, (p - q) / 2
        return middle + half * np.cos(turn) + np.array([half[1], -half[0]]) * np.sin(turn)

    tip = cap(left[1], right[1]) if round_end else np.zeros((0, 2))
    root = cap(right[0], left[0]) if round_start else np.zeros((0, 2))
    return np.concatenate([left, tip, right[::-1], root])


MASS = smooth([[0.74, 0.070, -0.060, 0.100], [0.80, 0.096, -0.100, 0.130], [0.86, 0.110, -0.122, 0.150], [0.92, 0.108, -0.122, 0.145], [0.96, 0.088, -0.100, 0.118], [0.985, 0.054, -0.058, 0.076], [0.997, 0.024, -0.016, 0.038], [1.0, 0.004, 0.006, 0.014]], 80)
DRESS = smooth([[0.28, 0.130, -0.110, 0.112], [0.40, 0.098, -0.082, 0.090], [0.50, 0.066, -0.050, 0.058], [0.58, 0.076, -0.062, 0.066], [0.63, 0.080, -0.048, 0.080], [0.655, 0.056, -0.030, 0.078]])
PROFILE = smooth([[-0.088, 0.700], [-0.097, 0.706], [-0.100, 0.718], [-0.099, 0.730], [-0.105, 0.739], [-0.104, 0.744], [-0.109, 0.752], [-0.110, 0.763], [-0.127, 0.776], [-0.116, 0.795], [-0.107, 0.826], [-0.110, 0.850], [-0.1125, 0.868], [-0.1125, 0.886], [-0.1095, 0.903]], 64)
THROAT = smooth([[-0.088, 0.700], [-0.066, 0.703], [-0.045, 0.709], [-0.033, 0.702], [-0.027, 0.685], [-0.019, 0.640]], 30)
JAWLINE = smooth([[-0.045, 0.711], [-0.020, 0.724], [0.000, 0.741], [0.010, 0.762], [0.018, 0.783]], 20)
JAW = smooth([[0.0, 0.700], [0.018, 0.706], [0.044, 0.728], [0.066, 0.757], [0.080, 0.785], [0.086, 0.806]], 30)
NECK = np.array([[0.038, 0.760], [0.037, 0.640]])
EYE = np.concatenate([smooth([[0.022, 0.824], [0.034, 0.837], [0.048, 0.840], [0.062, 0.836], [0.070, 0.828]], 14), smooth([[0.070, 0.828], [0.062, 0.816], [0.046, 0.810], [0.032, 0.814], [0.022, 0.824]], 14)[1:-1]])
EYE_SIDE = np.concatenate([smooth([[-0.096, 0.824], [-0.0945, 0.833], [-0.089, 0.8395], [-0.076, 0.838], [-0.060, 0.829]], 14), smooth([[-0.060, 0.829], [-0.070, 0.817], [-0.083, 0.811], [-0.092, 0.815], [-0.096, 0.824]], 14)[1:-1]])
EAR = oval(0.032, 0.815, 0.014, 0.031, 0.25)
EAR_FRONT = smooth([[0.086, 0.787], [0.100, 0.791], [0.112, 0.807], [0.121, 0.830], [0.118, 0.843], [0.104, 0.846]], 20)
LASH = np.concatenate([smooth([[0.017, 0.822], [0.032, 0.839], [0.048, 0.844], [0.064, 0.840], [0.077, 0.829]], 16), smooth([[0.077, 0.829], [0.063, 0.835], [0.048, 0.838], [0.033, 0.834], [0.017, 0.822]], 16)[1:-1]])
BROW = np.concatenate([smooth([[0.020, 0.858], [0.044, 0.869], [0.074, 0.866]], 12), smooth([[0.074, 0.866], [0.045, 0.862], [0.020, 0.853]], 12)])
LASH_SIDE = np.concatenate([smooth([[-0.097, 0.822], [-0.0985, 0.836], [-0.091, 0.844], [-0.074, 0.841], [-0.055, 0.829]], 16), smooth([[-0.055, 0.829], [-0.075, 0.836], [-0.088, 0.838], [-0.093, 0.832], [-0.097, 0.822]], 16)[1:-1]])
BROW_SIDE = np.concatenate([smooth([[-0.110, 0.858], [-0.107, 0.866], [-0.094, 0.869], [-0.066, 0.866]], 14), smooth([[-0.066, 0.866], [-0.089, 0.8635], [-0.105, 0.861], [-0.109, 0.854]], 14)])
BORDER = smooth([[-0.1235, 0.905], [-0.090, 0.903], [-0.055, 0.885], [-0.020, 0.862], [0.020, 0.856], [0.044, 0.846], [0.050, 0.812], [0.051, 0.782], [0.061, 0.760], [0.086, 0.746]], 40)
BANG = smooth([[-0.022, 0.975], [-0.030, 0.940], [-0.026, 0.900], [-0.004, 0.858]], 24), smooth([[0.026, 0.975], [0.034, 0.935], [0.022, 0.895], [-0.004, 0.858]], 24)
SIDE_LOCK = {
    "front": (smooth([[0.086, 0.940], [0.095, 0.880], [0.0885, 0.820], [0.088, 0.752]], 24), smooth([[0.106, 0.930], [0.1125, 0.880], [0.105, 0.820], [0.088, 0.752]], 24)),
    "side": (smooth([[-0.058, 0.940], [-0.062, 0.880], [-0.056, 0.820], [-0.036, 0.752]], 24), smooth([[-0.016, 0.930], [-0.014, 0.880], [-0.018, 0.820], [-0.036, 0.752]], 24)),
}
NAPE = np.array([[0.064, 0.800], [0.071, 0.640]])
ARM = np.array([[0.070, 0.030, 0.628], [0.182, -0.012, 0.440]])
HAND = np.array([[0.182, -0.012, 0.440], [0.209, -0.016, 0.391]])
LEG = np.array([[0.05, 0.0, 0.320], [0.05, 0.0, 0.050]])
RADII = {"arm": (0.022, 0.016), "hand": (0.016, 0.016), "leg": (0.027, 0.019)}
SHOE = [0.05, -0.014, 0.026], [0.028, 0.050, 0.026]
BUTTON, BUTTON_SIZE = [0.0, 0.575], 0.013
EARRING, EARRING_SIZE = [0.103, 0.036, 0.776], 0.009
IRIS = oval(0.046, 0.825, 0.0115, 0.0125)
PUPIL = oval(0.046, 0.825, 0.005, 0.0055)
PUPIL_SIDE = oval(-0.082, 0.825, 0.0031, 0.0055)
BELT = 0.485, 0.512
STRIPE = 0.300, 0.322


def edges(rows, k):
    return rows[:, [k, 0]]


def band_of(rows, low, high, left, right):
    z = np.linspace(low, high, 6)
    return np.concatenate([np.column_stack([np.interp(z, rows[:, 0], left), z]), np.column_stack([np.interp(z, rows[:, 0], right), z])[::-1]])


def hair_seen():
    z, half, front, back = MASS.T
    nape = BORDER[(BORDER[:, 0] > 0.043) & (BORDER[:, 1] < 0.846)][::-1]
    middle, deep = (front + back) / 2, (back - front) / 2
    near = np.where(z < nape[-1, 1], np.interp(z, nape[:, 1], nape[:, 0]), middle)
    return np.column_stack([half * np.sqrt(1 - (np.maximum(near - middle, 0) / deep) ** 2), z])


def bang_side():
    z = np.linspace(0.858, 0.975, 24)
    front, slim = np.interp(z, MASS[:, 0], MASS[:, 2]), np.clip((z - 0.858) / 0.03, 0, 1) ** 0.7
    return np.concatenate([np.column_stack([front - 0.0062 * slim, z]), np.column_stack([front + 0.0035 * slim, z])[-2:0:-1]])


def hairline():
    y, z = BORDER.T
    half, front, back = (np.interp(z, MASS[:, 0], MASS[:, k]) for k in (1, 2, 3))
    away = np.clip((y - (front + back) / 2) / ((back - front) / 2), -1, 1)
    x = half * np.sqrt(1 - away**2)
    seen = y < 0.01
    return np.column_stack([x[seen], z[seen]])


def limb(name, column, turned=rails, **caps):
    line = {"arm": ARM, "hand": HAND, "leg": LEG}[name]
    return turned(line[0, [column, 2]], line[1, [column, 2]], *RADII[name], **caps)


def shapes():
    flip = np.array([-1, 1])
    front, side, back = [], [], []

    def add(target, look, outline, ink=True):
        target.append((look, np.asarray(outline, float), ink))

    def both(look, outline, ink=True, target=front):
        add(target, look, outline, ink)
        add(target, look, outline * flip, ink)

    def arms(target):
        both("Skin", limb("hand", 0, tube, round_end=True), target=target)
        both("Skin", limb("arm", 0, tube, round_start=True), target=target)

    mass = np.concatenate([hair_seen() * flip, hair_seen()[::-1]])
    dress = np.concatenate([edges(DRESS, 1) * flip, edges(DRESS, 1)[::-1]])
    face = np.concatenate([JAW, [[0.088, 0.83], [0.088, 0.90], [0.0, 0.93]]])
    ear = np.concatenate([EAR_FRONT, [[0.080, 0.845], [0.080, 0.789]]])
    lock = np.concatenate([SIDE_LOCK["front"][0], SIDE_LOCK["front"][1][::-1]])
    bead = oval(EARRING[0], EARRING[2], EARRING_SIZE, EARRING_SIZE)
    for target in (front, back):
        if target is front:
            add(front, "Hair", mass)
        else:
            add(back, "Skin", np.concatenate([face, (face * flip)[::-1]]))
            both("Hair", lock, target=back)
            both("Skin", ear, target=back)
            both("Earring", bead, target=back)
        add(target, "Skin", np.concatenate([NECK, NECK[::-1] * flip]))
        both("Skin", limb("leg", 0, tube), target=target)
        both("Shoe", oval(SHOE[0][0], SHOE[0][2], SHOE[1][0], SHOE[1][2]), target=target)
        if target is front:
            arms(target)
        add(target, "Dress", dress)
        add(target, "Stripe", band_of(DRESS, *STRIPE, -DRESS[:, 1], DRESS[:, 1]))
        add(target, "Belt", band_of(DRESS, *BELT, -DRESS[:, 1] - 0.004, DRESS[:, 1] + 0.004))
        if target is back:
            arms(target)
    add(front, "Button", oval(*BUTTON, BUTTON_SIZE, BUTTON_SIZE))
    both("Skin", ear)
    add(front, "Skin", np.concatenate([face, (face * flip)[::-1]]))
    both("White", EYE, False)
    both("Iris", IRIS, False)
    both("Pupil", PUPIL, False)
    both("Lash", LASH, False)
    both("Brow", BROW, False)
    add(front, "Lips", [[-0.014, 0.7430], [0.014, 0.7430], [0.014, 0.7405], [-0.014, 0.7405]], False)
    both("Earring", bead)
    line = hairline()
    crown = mass[mass[:, 1] > line[-1, 1]]
    add(front, "Hair", np.concatenate([crown, line[::-1], line[1:] * flip]))
    both("Hair", lock)
    add(front, "Hair", np.concatenate([BANG[0], BANG[1][::-1]]))
    add(back, "Hair", mass)

    add(side, "Skin", limb("leg", 1, tube))
    add(side, "Shoe", oval(SHOE[0][1], SHOE[0][2], SHOE[1][1], SHOE[1][2]))
    add(side, "Skin", np.concatenate([THROAT[8:], NAPE[::-1], [[0.0, 0.800]]]))
    add(side, "Dress", np.concatenate([edges(DRESS, 2), edges(DRESS, 3)[::-1]]))
    add(side, "Stripe", band_of(DRESS, *STRIPE, DRESS[:, 2], DRESS[:, 3]))
    add(side, "Belt", band_of(DRESS, *BELT, DRESS[:, 2] - 0.004, DRESS[:, 3] + 0.004))
    add(side, "Skin", np.concatenate([PROFILE, [[0.05, 0.90], [0.05, 0.82]], JAWLINE[::-1], THROAT[12::-1]]))
    add(side, "Hair", np.concatenate([BORDER, edges(MASS, 3)[MASS[:, 0] > 0.748], edges(MASS, 2)[MASS[:, 0] > 0.905][::-1]]))
    add(side, "Hair", bang_side())
    add(side, "White", EYE_SIDE, False)
    add(side, "Iris", oval(-0.082, 0.825, 0.0070, 0.0125), False)
    add(side, "Pupil", PUPIL_SIDE, False)
    add(side, "Lash", LASH_SIDE, False)
    add(side, "Brow", BROW_SIDE, False)
    add(side, "Lips", [[-0.1045, 0.7430], [-0.094, 0.7430], [-0.094, 0.7405], [-0.1045, 0.7405]], False)
    add(side, "Skin", EAR)
    add(side, "Earring", oval(EARRING[1], EARRING[2], EARRING_SIZE, EARRING_SIZE))
    add(side, "Hair", np.concatenate([SIDE_LOCK["side"][0], SIDE_LOCK["side"][1][::-1]]))
    add(side, "Skin", limb("arm", 1, tube, round_start=True))
    add(side, "Skin", limb("hand", 1, tube, round_end=True))
    return {"front": front, "side": side, "back": back}


def rough_curves():
    spread = np.random.default_rng(7)

    def rough(points, count=14, closed=False, **options):
        p = np.asarray(points, float)
        if len(p) > count:
            p = p[np.unique(np.linspace(0, len(p) - (2 if closed else 1), count).round().astype(int))]
        loose = min(0.6 * UNIT, 0.03 * np.ptp(p, axis=0).max())
        moved = p + spread.uniform(-loose, loose, p.shape)
        return {"points": moved.round(5).tolist(), **({"closed": True} if closed else {}), **options}

    def cut(line, low, high):
        z = np.linspace(low, high, 8)
        p = line[np.argsort(line[:, 1])]
        return np.column_stack([np.interp(z, p[:, 1], p[:, 0]), z])

    arm, leg = ([limb(name, k) for k in (0, 1)] for name in ("arm", "leg"))
    twice = {"mirror": True}
    line = hairline()
    front = {
        "Jaw": rough(JAW, **twice),
        "Neck": rough(cut(NECK, 0.665, 0.714), **twice),
        "Eye": rough(EYE, 16, True, **twice),
        "Iris": rough(IRIS, 12, True, **twice),
        "Pupil": rough(PUPIL, 10, True, snap="none", **twice),
        "Lash": rough(LASH, 18, True, snap="none", **twice),
        "Brow": rough(BROW, 14, True, snap="none", **twice),
        "Mouth": rough([[-0.014, 0.7418], [0.014, 0.7418]], snap="none"),
        "Ear": rough(EAR_FRONT, 10, **twice),
        "Mass": rough(cut(hair_seen(), 0.755, 0.9995), 20, **twice),
        "Hairline": rough(line[(line[:, 0] > 0.037) & (line[:, 0] < 0.076)], 8, **twice),
        "Bang a": rough(BANG[0], 8),
        "Bang b": rough(BANG[1], 8),
        "Side lock a": rough(SIDE_LOCK["front"][0], 8, **twice),
        "Side lock b": rough(SIDE_LOCK["front"][1], 8, **twice),
        "Arm in": rough(cut(arm[0][1], 0.445, 0.585), **twice),
        "Arm out": rough(cut(arm[0][0], 0.445, 0.630), **twice),
        "Hand": rough(limb("hand", 0, tube, round_end=True), 16, **twice),
        "Leg in": rough(cut(leg[0][1], 0.06, 0.275), **twice),
        "Leg out": rough(cut(leg[0][0], 0.06, 0.275), **twice),
        "Dress": rough(edges(DRESS, 1), 12, **twice),
        "Hem": rough([[-0.128, 0.28], [0.0, 0.28], [0.128, 0.28]]),
        "Belt top": rough([[-0.064, BELT[1]], [0.0, BELT[1]], [0.064, BELT[1]]]),
        "Belt low": rough([[-0.068, BELT[0]], [0.0, BELT[0]], [0.068, BELT[0]]]),
        "Stripe": rough(band_of(DRESS, *STRIPE, -DRESS[:, 1], DRESS[:, 1]), 12, True, snap="none"),
        "Shoe": rough(oval(SHOE[0][0], SHOE[0][2], SHOE[1][0], SHOE[1][2]), 14, True, snap="ink", **twice),
        "Button": rough(oval(*BUTTON, BUTTON_SIZE, BUTTON_SIZE), 12, True, snap="ink"),
        "Earring": rough(oval(EARRING[0], EARRING[2], EARRING_SIZE, EARRING_SIZE), 12, True, snap="none", **twice),
    }
    side = {
        "Profile": rough(PROFILE, 24),
        "Throat": rough(THROAT[THROAT[:, 1] > 0.658], 10),
        "Nape": rough(cut(NAPE, 0.662, 0.750), 6),
        "Jawline": rough(JAWLINE, 8),
        "Eye": rough(EYE_SIDE, 14, True),
        "Pupil": rough(PUPIL_SIDE, 10, True, snap="none"),
        "Lash": rough(LASH_SIDE, 14, True, snap="none"),
        "Brow": rough(BROW_SIDE, 12, True, snap="none"),
        "Mouth": rough([[-0.1045, 0.7418], [-0.094, 0.7418]], snap="none"),
        "Ear": rough(EAR, 16, True, snap="ink"),
        "Mass front": rough(cut(edges(MASS, 2), 0.979, 0.9995), 6),
        "Bang": rough(bang_side()[1:22], 8),
        "Mass back": rough(cut(edges(MASS, 3), 0.752, 0.9995), 20),
        "Hair border": rough(BORDER, 16),
        "Side lock a": rough(SIDE_LOCK["side"][0], 8),
        "Side lock b": rough(SIDE_LOCK["side"][1], 8),
        "Arm front": rough(cut(arm[1][1], 0.445, 0.628)),
        "Arm back": rough(cut(arm[1][0], 0.445, 0.628)),
        "Hand": rough(limb("hand", 1, tube, round_end=True), 16),
        "Leg front": rough(cut(leg[1][1], 0.06, 0.275)),
        "Leg back": rough(cut(leg[1][0], 0.06, 0.275)),
        "Dress front": rough(edges(DRESS, 2), 12),
        "Dress back": rough(edges(DRESS, 3), 12),
        "Hem": rough([[-0.108, 0.28], [0.0, 0.28], [0.110, 0.28]]),
        "Belt top": rough([[-0.052, BELT[1]], [-0.032, BELT[1]]]),
        "Belt low": rough([[-0.054, BELT[0]], [-0.032, BELT[0]]]),
        "Stripe": rough(band_of(DRESS, *STRIPE, DRESS[:, 2], DRESS[:, 3]), 12, True, snap="none"),
        "Shoe": rough(oval(SHOE[0][1], SHOE[0][2], SHOE[1][1], SHOE[1][2]), 14, True, snap="ink"),
        "Earring": rough(oval(EARRING[1], EARRING[2], EARRING_SIZE, EARRING_SIZE), 12, True, snap="none"),
    }
    return {"front": front, "side": side}


def inventory():
    return {
        "face": [
            {"name": "Skull", "outlines": {"front": ["Jaw", "Neck"], "side": ["Profile", "Throat", "Nape", "Jawline"]}, "color_at": ["front", 0.0, 0.80]},
            {"name": "Nose", "outlines": {"side": ["Profile"]}, "on": "Skull", "color_at": ["side", -0.116, 0.778]},
            {"name": "Eye white", "outlines": {"front": ["Eye"], "side": ["Eye"]}, "color_at": ["front", 0.0305, 0.823]},
            {"name": "Iris", "outlines": {"front": ["Iris"]}, "on": "Eye white", "color_at": ["front", 0.0385, 0.825]},
            {"name": "Pupil", "outlines": {"front": ["Pupil"], "side": ["Pupil"]}, "on": "Iris", "color_at": ["front", 0.046, 0.825]},
            {"name": "Lash", "outlines": {"front": ["Lash"], "side": ["Lash"]}, "color_at": ["front", 0.048, 0.841]},
            {"name": "Brow", "outlines": {"front": ["Brow"], "side": ["Brow"]}, "color_at": ["front", 0.046, 0.8655]},
            {"name": "Mouth", "outlines": {"front": ["Mouth"], "side": ["Mouth"]}, "color_at": ["front", 0.0, 0.7418]},
            {"name": "Ear", "outlines": {"front": ["Ear"], "side": ["Ear"]}, "color_at": ["side", 0.032, 0.815]},
        ],
        "hair": [
            {"name": "Hair mass", "outlines": {"front": ["Mass", "Hairline"], "side": ["Mass front", "Mass back", "Hair border"]}, "color_at": ["side", 0.10, 0.90]},
            {"name": "Hair bang", "outlines": {"front": ["Bang a", "Bang b"], "side": ["Bang"]}, "on": "Hair mass", "color_at": ["front", 0.0, 0.93]},
            {"name": "Hair side lock", "outlines": {"front": ["Side lock a", "Side lock b"], "side": ["Side lock a", "Side lock b"]}, "color_at": ["front", 0.099, 0.86]},
        ],
        "body": [
            {"name": "Arm", "outlines": {"front": ["Arm in", "Arm out"], "side": ["Arm front", "Arm back"]}, "color_at": ["front", 0.13, 0.535]},
            {"name": "Hand", "outlines": {"front": ["Hand"], "side": ["Hand"]}, "color_at": ["front", 0.196, 0.415]},
            {"name": "Leg", "outlines": {"front": ["Leg in", "Leg out"], "side": ["Leg front", "Leg back"]}, "color_at": ["front", 0.05, 0.17]},
        ],
        "clothes": [
            {"name": "Dress", "outlines": {"front": ["Dress", "Hem"], "side": ["Dress front", "Dress back", "Hem"]}, "color_at": ["front", 0.03, 0.42]},
            {"name": "Belt", "outlines": {"front": ["Belt top", "Belt low"], "side": ["Belt top", "Belt low"]}, "on": "Dress", "color_at": ["front", 0.03, 0.4985]},
            {"name": "Stripe", "outlines": {"front": ["Stripe"], "side": ["Stripe"]}, "painted": True, "on": "Dress", "color_at": ["front", 0.03, 0.311]},
            {"name": "Shoe", "outlines": {"front": ["Shoe"], "side": ["Shoe"]}, "color_at": ["front", 0.05, 0.026]},
        ],
        "accessories": [
            {"name": "Button", "outlines": {"front": ["Button"]}, "on": "Dress", "color_at": ["front", 0.0, 0.575]},
            {"name": "Earring", "outlines": {"front": ["Earring"], "side": ["Earring"]}, "color_at": ["side", 0.036, 0.776]},
        ],
    }


def parts():
    tip = HAND[1] + (HAND[1] - HAND[0]) / np.linalg.norm(HAND[1] - HAND[0]) * RADII["hand"][0]
    way = (ARM[1] - ARM[0]) / np.linalg.norm(ARM[1] - ARM[0])
    arm = [(ARM[0] - way * RADII["arm"][0]).round(4).tolist(), ARM[1].tolist()]
    long = round(float(np.linalg.norm(ARM[1] - ARM[0])) + RADII["arm"][0], 4)
    round_table = [[0, -RADII["arm"][0], RADII["arm"][0]], [long, -RADII["arm"][1], RADII["arm"][1]]]
    volume = MASS[[*range(0, len(MASS) - 1, 6), len(MASS) - 1]].round(4).tolist()
    lid = {"mirror": True, "on": "Head", "thickness": 0.0008, "sink": 0.0002, "crown": 0.2, "outline": False}
    listed = [
        {
            "name": "Hair volume", "guide": True, "assumed": "the hair below the hairline is hidden by the head",
            "front": [[z, -x, x] for z, x, _, _ in volume], "side": [[z, a, b] for z, _, a, b in volume], "end": "crown", "rings": 24, "around": 40,
        },
        {
            "name": "Head", "material": "Skin", "under": "Hair volume",
            "head": {
                "profile": "side/Profile", "throat": "side/Throat", "nape": "side/Nape", "jawline": "side/Jawline", "jaw": "front/Jaw", "neck": "front/Neck",
                "eye": "front/Eye", "eye_side": "side/Eye", "brow": "front/Brow", "brow_side": "side/Brow", "mouth": "front/Mouth", "mouth_side": "side/Mouth", "ear": "side/Ear", "ear_front": "front/Ear",
            },
            "low": {"cells": {"neck": 5, "mouth": 2, "nose": 4, "eye": 4, "top": 4, "middle": 3, "lids": 5, "sides": 9}, "rings": {"eye": 3, "mouth": 4, "ear_side": 1, "ear_face": 2}},
        },
        {"name": "Eye white", "material": "White", "plate": "front/Eye", "grow": 0.004, "offset": -0.004, **lid, "low": {"spacing": 0.009}},
        {"name": "Iris", "material": "Iris", "plate": "front/Iris", "offset": -0.003, **lid, "low": {"spacing": 0.007}},
        {"name": "Pupil", "material": "Pupil", "plate": "front/Pupil", "offset": -0.002, "follows": ["side/Pupil"], **lid, "low": {"spacing": 0.003}},
        {"name": "Lash", "material": "Lash", "plate": "front/Lash", "offset": 0.0006, "spacing": 0.005, "follows": ["side/Lash"], **lid, "low": {"spacing": 0.01}},
        {"name": "Brow", "material": "Brow", "plate": "front/Brow", "offset": 0.0006, "spacing": 0.006, "follows": ["side/Brow"], **lid, "low": {"spacing": 0.012}},
        {"name": "Lip line", "material": "Lips", "strip": "front/Mouth", "on": "Head", "width": 0.002, "thickness": 0.0006, "outline": False, "low": {"segments": 6}},
        {
            "name": "Hair cap", "material": "Hair", "like": "Hair volume", "lower": "side/Hair border", "rings": 14, "around": 48, "thickness": 0.004,
            "follows": ["front/Mass", "side/Mass front", "side/Mass back", "side/Hair border", "front/Hairline"], "low": {"around": 24, "rings": 7},
        },
        {"name": "Hair roots", "material": "Hair", "scalp": "Head", "outline": False, "item": "Hair mass", "low": {"columns": 8, "rows": 6}},
        {"name": "Bang", "material": "Hair", "band": ["front/Bang a", "front/Bang b"], "on": "Hair volume", "thickness": 0.006, "root": 0.004, "follows": ["side/Bang"], "low": {"segments": 7}},
        {"name": "Side lock", "material": "Hair", "mirror": True, "band": ["front/Side lock a", "front/Side lock b", "side/Side lock a", "side/Side lock b"], "thickness": 0.006, "low": {"segments": 8}},
        {
            "name": "Arm", "material": "Skin", "mirror": True, "path": arm, "front": round_table, "side": round_table, "around": 16, "rings": 9, "round_start": RADII["arm"][0],
            "joints": [[round(0.45 * long, 4), 0.03, 4]], "follows": ["front/Arm in", "front/Arm out", "side/Arm front", "side/Arm back"], "low": {"around": 8, "rings": 4},
        },
        {"name": "Hand", "material": "Skin", "mirror": True, "mesh": "hand.blend", "object": "Mitten", "seat": [HAND[0].tolist(), tip.round(4).tolist()], "follows": ["front/Hand", "side/Hand"], "low": {"mesh": "hand.blend", "object": "Mitten low"}},
        {"name": "Leg", "material": "Skin", "mirror": True, "path": "drawn", "front": ["front/Leg in", "front/Leg out"], "side": ["side/Leg front", "side/Leg back"], "extend": [0.03, 0.03], "around": 16, "rings": 9, "low": {"around": 8, "rings": 3}},
        {
            "name": "Dress", "material": "Dress", "front": ["-front/Dress", "front/Dress"], "side": ["side/Dress front", "side/Dress back"], "around": 32, "rings": 16,
            "thickness": 0.004, "follows": ["front/Hem", "side/Hem"], "low": {"around": 16, "rings": 7},
        },
        {"name": "Belt", "material": "Belt", "like": "Dress", "span": list(BELT), "grow": 0.004, "rings": 3, "follows": ["front/Belt top", "front/Belt low", "side/Belt top", "side/Belt low"], "low": {"around": 16, "rings": 2}},
        {"name": "Shoe", "material": "Shoe", "mirror": True, "ball": SHOE[0], "radius": SHOE[1], "divisions": 6, "follows": ["front/Shoe", "side/Shoe"], "low": {"divisions": 2}},
        {"name": "Button", "material": "Button", "plate": "front/Button", "on": "Dress", "thickness": 0.003, "low": {"spacing": 0.008}},
        {"name": "Earring", "material": "Earring", "mirror": True, "ball": EARRING, "radius": EARRING_SIZE, "divisions": 4, "follows": ["front/Earring", "side/Earring"], "low": {"divisions": 2}},
    ]
    return {
        "drawing": "drawn/curves.json",
        "materials": {name: {"color": color} for name, color in LOOKS.items()},
        "outline": {"color": INK, "width": 0.0012},
        "parts": listed,
    }


def views():
    marks = {"Chin": 0.70, "Belt": BELT[1], "Hem": 0.28}
    across = {"front": {"Chin": 0.0, "Belt": 0.0, "Hem": 0.0}, "side": {"Chin": -0.088, "Belt": -0.05, "Hem": -0.11}, "back": {}}
    out = []
    for name, view in (("front", "front"), ("side", "side_pos_x"), ("back", "back")):
        spots = {mark: [AXIS + x / UNIT, GROUND - marks[mark] / UNIT] for mark, x in across[name].items()}
        out.append({"name": name, "view": view, "image": f"{name}.png", "sheet": {"axis_x": AXIS, "top_y": GROUND - 1 / UNIT, "ground_y": GROUND, "landmarks": spots}})
    out[2]["check_only"] = True
    return out


def write(path, data):
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")


def mitten(root):
    from section_loft import loft

    size = RADII["hand"][0]
    long = float(np.linalg.norm(HAND[1] - HAND[0])) + size
    hands = []
    for name, around, rings in (("Mitten", 16, 5), ("Mitten low", 8, 3)):
        plain = [[0, -size, size], [long, -size, size]]
        cage = loft(plain, plain, path=[[0, 0, 0], [0, 0, -long]], around=around, rings=rings, round_end=size)
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(cage.points.tolist(), [], cage.faces)
        mesh.uv_layers.new(name="UV").uv.foreach_set("vector", np.concatenate(cage.uvs).astype(np.float32).ravel())
        hands.append(bpy.data.objects.new(name, mesh))
    bpy.data.libraries.write(str(root / "hand.blend"), set(hands), compress=True)
    mesh = bpy.data.meshes.new("Splinter")
    mesh.from_pydata([[x, -0.12, z] for z in (0.80, 0.81) for x in (0.0, 0.002, 0.004)] + [[x, -0.12, 0.85] for x in (0.0, 0.002, 0.004)], [], [(0, 1, 4, 3), (1, 2, 5, 4), (3, 4, 7, 6), (4, 5, 8, 7)])
    mesh.uv_layers.new(name="UV")
    bpy.data.libraries.write(str(root / "splinter.blend"), {bpy.data.objects.new("Splinter", mesh)}, compress=True)


def filled(points, box):
    a, b, c, d = box
    v, u = np.mgrid[b:d, a:c] + 0.5
    inside = np.zeros(u.shape, dtype=bool)
    for (x0, y0), (x1, y1) in zip(points, np.roll(points, -1, axis=0)):
        cross = (y0 > v) != (y1 > v)
        if y0 != y1:
            inside ^= cross & (u < x0 + (v - y0) * (x1 - x0) / (y1 - y0))
    return inside


def inked(picture, points, half):
    height, width = picture.shape[:2]
    for p, q in zip(points, np.roll(points, -1, axis=0)):
        a, b = np.maximum(np.floor(np.minimum(p, q) - half - 1), 0).astype(int)
        c, d = np.minimum(np.ceil(np.maximum(p, q) + half + 1), (width, height)).astype(int)
        v, u = np.mgrid[b:d, a:c] + 0.5
        spot = np.stack([u, v], axis=-1) - p
        way = q - p
        t = np.clip((spot @ way) / max(way @ way, 1e-9), 0, 1)
        picture[b:d, a:c][np.linalg.norm(spot - t[..., None] * way, axis=-1) < half] = rgb(INK)


def rgb(text):
    return np.array([int(text[i : i + 2], 16) / 255 for i in (1, 3, 5)])


def save(path, picture):
    height, width = picture.shape[:2]
    data = np.ones((height, width, 4), dtype=np.float32)
    data[..., :3] = picture
    image = bpy.data.images.new(path.stem, width=width, height=height, is_data=True)
    image.pixels.foreach_set(data[::-1].ravel())
    image.filepath_raw = str(path)
    image.file_format = "PNG"
    image.save()


def paint(root):
    for name, parts in shapes().items():
        picture = np.ones((SIZE[1] * FINE, SIZE[0] * FINE, 3))
        for look, outline, ink in parts:
            points = np.stack([AXIS + outline[:, 0] / UNIT, GROUND - outline[:, 1] / UNIT], axis=1) * FINE
            low = np.maximum(np.floor(points.min(axis=0)).astype(int), 0)
            high = np.minimum(np.ceil(points.max(axis=0)).astype(int) + 1, picture.shape[1::-1])
            box = (*low, *high)
            picture[box[1] : box[3], box[0] : box[2]][filled(points, box)] = rgb(LOOKS[look])
            if ink:
                inked(picture, points, 0.7 * FINE)
        save(root / f"{name}.png", picture.reshape(SIZE[1], FINE, SIZE[0], FINE, 3).mean(axis=(1, 3)))


def main(root):
    paint(root)
    write(root / "views.json", views())
    write(root / "inventory.json", inventory())
    drawn, face = rough_curves(), {f"{view}/{name}" for item in inventory()["face"] for view, names in item["outlines"].items() for name in names}
    write(root / "rough.json", drawn)
    write(root / "rough-face.json", {view: {name: curve for name, curve in curves.items() if f"{view}/{name}" in face} for view, curves in drawn.items()})
    write(root / "parts.json", parts())
    write(root / "early.json", {**parts(), "drawing": "drawn-face/curves.json"})
    mitten(root)


if __name__ == "__main__":
    folder, scripts = sys.argv[sys.argv.index("--") + 1 :][:2]
    sys.path.insert(0, scripts)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    main(Path(folder))
