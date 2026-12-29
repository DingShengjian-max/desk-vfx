"""Original tilt-shuttle airliner and electric taxicab meshes. X points forward."""

from functools import lru_cache
from math import pi, sin, cos
import numpy as np


def _unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1.0e-12)


def _xyz(x, y, z):
    return np.stack(np.broadcast_arrays(x, y, z), -1)


def _color(rgb, m=1):
    return (*(np.frombuffer(bytes.fromhex(rgb), dtype=np.uint8) / 255.0), m)


_white = _color("e7eaed")
_pearl = _color("f9f6ee")
_wing = _color("c7cfd7", 2)
_tin = _color("8d9aa8", 2)
_rim = _color("d5dfe5", 2)
_dark = _color("222932", 0)
_rubber = _color("151923", 0)
_gap = _color("333a45", 2)
_glass = _color("102638", 3)
_blue = _color("214563", 3)
_amber = _color("ff931f")
_red = _color("f43c0e")
_blueflame = (0.17, 1.55, 2.65, 4)
_ice = (1.95, 2.13, 2.35, 4)
_warn = (2.36, 0.17, 0.035, 4)
_green = (0.14, 1.95, 0.29, 4)
_gold = (1.82, 1.09, 0.22, 4)


class _Mesh:
    def __init__(self):
        self.v = []

    def triangles(self, p, c, n=None, guide=None):
        p = np.asarray(p, float).reshape(-1, 3, 3)
        face = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        good = np.linalg.norm(face, axis=1) > 1.0e-8
        if n is None:
            if guide is not None:
                flip = np.sum(face * guide, axis=1) < 0.0
                p = p.copy()
                p[flip] = p[flip, ::-1]
                face[flip] *= -1.0
            n = np.broadcast_to(_unit(face)[:, None, :], p.shape)
        else:
            n = _unit(np.array(n, float).reshape(-1, 3, 3))
            flip = np.sum(face * n.mean(1), axis=1) < 0.0
            p = p.copy()
            p[flip] = p[flip, ::-1]
            n[flip] = n[flip, ::-1]
        m = np.broadcast_to(c, (*p.shape[:2], 4))
        self.v.append(np.concatenate((p, n, m), 2)[good].reshape(-1, 10))

    def poly(self, p, c, guide=None):
        p = np.asarray(p, float)
        self.triangles(
            np.stack([np.broadcast_to(p[0], p[1:-1].shape), p[1:-1], p[2:]], 1), c, guide=guide
        )

    def grid(self, p, c, n=None, guide=None, wrap=False, cap=False):
        p = np.asarray(p, float)
        if wrap:
            p = np.concatenate([p, p[:, :1]], 1)
            if n is not None:
                n = np.concatenate([n, n[:, :1]], 1)

        def quads(a):
            u, v, w, x = a[:-1, :-1], a[:-1, 1:], a[1:, 1:], a[1:, :-1]
            return np.stack((u, v, w, u, w, x), 2)

        self.triangles(quads(p), c, None if n is None else quads(n), guide)
        if cap:
            for end, other in ((0, 1), (-1, -2)):
                a = p[end]
                center = a.mean(0)
                direction = center - p[other].mean(0)
                self.triangles(
                    np.stack([np.broadcast_to(center, a[1:].shape), a[:-1], a[1:]], 1),
                    c,
                    guide=direction,
                )

    def tube(self, a, b, r, c, k=8, r2=None, cap=True):
        a, b = np.array(a, float), np.array(b, float)
        delta = b - a
        L = np.linalg.norm(delta)
        if L < 1.0e-5:
            return
        d = delta / L
        e = _unit(np.cross(d, [0, 0, 1] if abs(d[2]) < 0.8 else [0, 1, 0]))
        f = np.cross(d, e)
        angles = np.arange(k)[:, None] * 2 * pi / k
        side = e * np.cos(angles) + f * np.sin(angles)
        if r2 is None:
            r2 = r
        normal = side + d * ((r - r2) / L)
        self.grid(
            np.stack((a + side * r, b + side * r2)),
            c,
            np.stack((normal, normal)),
            wrap=True,
            cap=cap,
        )

    def rod(self, points, r, c, k=6):
        for a, b in zip(points[:-1], points[1:]):
            self.tube(a, b, r, c, k, cap=False)

    def box(self, center, dim, c, axes=None):
        v = (
            np.array(
                [
                    [-1, -1, -1],
                    [-1, 1, -1],
                    [1, 1, -1],
                    [1, -1, -1],
                    [-1, -1, 1],
                    [-1, 1, 1],
                    [1, 1, 1],
                    [1, -1, 1],
                ],
                float,
            )
            * np.array(dim)
            * 0.5
        )
        if axes is not None:
            v = v @ np.asarray(axes)
        p = v + center
        f = np.array(
            [[0, 1, 2, 3], [4, 7, 6, 5], [4, 5, 1, 0], [7, 3, 2, 6], [0, 3, 7, 4], [1, 5, 6, 2]]
        )
        self.triangles(p[f[:, [0, 1, 2, 0, 2, 3]]], c)

    def shell(self, sections, c, k=28, power=1.0, cap=True):
        # Fuselage and upper deck cross sections. X, half-width, center Z, half-height.
        x, r, z, h = np.array(sections, float).T[:, :, None]
        a = np.arange(k) * 2 * pi / k

        def sp(n):
            return np.sign(n) * np.abs(n) ** power

        p = _xyz(x, r * sp(np.cos(a)), z + h * sp(np.sin(a)))
        n = np.cross(np.roll(p, -1, axis=1) - np.roll(p, 1, axis=1), np.gradient(p, axis=0))
        self.grid(p, c, n, wrap=True, cap=cap)

    def bake(self):
        a = np.vstack(self.v)
        a[:, :3] *= 0.01
        return np.ascontiguousarray(a, np.float32)


@lru_cache(maxsize=1)
def jet():
    m = _Mesh()
    rings = np.array(
        [
            [-50, 0.19, 2.11],
            [-49.1, 0.56, 2.14],
            [-46, 1.56, 1.84],
            [-41, 3.04, 1.17],
            [-34, 4.41, 0.49],
            [-28, 5.1, 0.12],
            [-23, 5.28, 0],
            [29, 5.28, 0],
            [35, 5.22, -0.03],
            [38, 4.99, -0.17],
            [40, 4.7, -0.36],
            [42, 4.22, -0.67],
            [43.8, 3.72, -0.97],
            [46, 2.89, -1.32],
            [47.7, 2.12, -1.53],
            [49, 1.39, -1.59],
            [49.72, 0.69, -1.61],
            [50, 0.075, -1.63],
        ]
    )
    m.shell(np.c_[rings, rings[:, 1]], _white, 44)

    def skin(x, t, s, delta=0.045):
        r = np.interp(x, rings[:, 0], rings[:, 1]) + delta
        h = np.interp(x, rings[:, 0], rings[:, 2])
        return _xyz(x, s * r * np.cos(t), h + r * np.sin(t))

    def strip(s, x, t0, t1, c, d=0.042):
        v = np.linspace(0.0, 1.0, 5)[:, None]
        angle = t0 + (t1 - t0) * v
        p = skin(x, angle, s, d)
        m.grid(p, c, guide=(0, s, 0))

    def panel(s, x0, x1, t0, t1, c, delta):
        x = np.linspace(x0, x1, 3)[None, :]
        t = np.linspace(t0, t1, 4)[:, None]
        m.grid(skin(x, t, s, delta), c, guide=(0, s, 0))

    # A swept vermilion tail flash dissolves into a two-tone belly stripe.
    for s in (-1, 1):
        x = np.linspace(-49.1, 48.0, 60)
        a = np.clip((-x - 11.0) / 28.0, 0, 1)
        bend = -0.22 + a * a * 1.78
        strip(s, x, bend - 0.183, bend, _red)
        strip(s, x, bend - 0.43 - 0.61 * a * a, bend - 0.272, _amber)
        # doors complete with thin borders and window inserts.
        for x0 in (-28.1, -2.4, 1.25, 33.4):
            panel(s, x0 - 1.38, x0 + 1.38, -0.262, 0.83, _tin, 0.07)
            panel(s, x0 - 1.25, x0 + 1.25, -0.245, 0.806, _pearl, 0.088)
            panel(s, x0 - 0.32, x0 + 0.32, 0.229, 0.426, _glass, 0.123)
            panel(s, x0 + 0.60, x0 + 0.86, 0.018, 0.058, _red, 0.123)
        for x0 in np.arange(-25.2, 32.0, 1.91):
            if -4.81 < x0 < 3.48:
                continue
            # Optical outlines are visible from a banked side view.
            profile = np.array(
                [
                    [-0.42, 0.228],
                    [-0.29, 0.177],
                    [0.25, 0.177],
                    [0.42, 0.227],
                    [0.42, 0.372],
                    [0.27, 0.423],
                    [-0.25, 0.423],
                    [-0.42, 0.372],
                ]
            )
            m.poly(skin(x0 + profile[:, 0], profile[:, 1], s, 0.102), _glass, (0, s, 0.26))
            m.poly(
                skin(
                    x0 + np.array([-0.27, -0.27, 0.26, 0.26]),
                    np.array([0.212, 0.267, 0.267, 0.212]),
                    s,
                    0.126,
                ),
                _blue,
                (0, s, 0.25),
            )
        # cockpit screen, three panes on each side tapering across nose
        for aa, bb, x0, x1 in [
            (1.018, 1.55, 42.55, 45.18),
            (0.489, 0.984, 41.08, 44.83),
            (0.17, 0.455, 39.7, 42.0),
        ]:
            angle = np.linspace(aa, bb, 5)
            x = np.linspace(x0 + (angle - aa) * 0.92, x1 + (angle - aa) * 1.51, 5)
            m.grid(skin(x, angle, s, 0.11), _glass, guide=(1, s, 1))
        # Cabin emergency latches
        for x0 in (-9, 12):
            p = skin(x0, 0.03, s, 0.08)
            m.tube(p, p + [0, s * 0.08, 0], 0.15, _tin, 8)
    # Navigation beacon and antenna fairings
    m.tube((8.0, 0, 5.25), (8.0, 0, 5.72), 0.40, _warn, 12, 0.29)
    m.tube((-49.8, 0, 2.1), (-50, 0, 2.1), 0.25, _dark, 12)
    for x in (-22, 23):
        m.poly(
            [(x - 0.6, 0, 5.14), (x + 0.58, 0, 5.14), (x - 0.42, 0, 6.29), (x - 0.82, 0, 6.29)],
            _tin,
            (0, -1, 0),
        )

    # Wing and tail airfoils with a rounded leading edge and stepped trailing edge.
    def airfoil(rows, s, vertical=False):
        u = np.array([0, 0.026, 0.092, 0.2, 0.36, 0.55, 0.76, 0.87, 1.0])

        def skin(row, q, side):
            y, rear, front, z, b = row
            x = front + (rear - front) * q
            t = b * np.sqrt(q) * (1.0 - q) * 2.52
            rise = 0.17 * b * np.sin(pi * q)
            if vertical:
                return _xyz(x, t * side, y)
            return _xyz(x, y * s, z + t * side + rise)

        for side in (1, -1):
            for i in range(len(rows) - 1):
                a, b = rows[i : i + 2]
                guide = (0, side, 0) if vertical else (0, 0, side)
                for lo, hi, paint in [(0, 2, _rim), (2, 6, _white), (6, 7, _wing), (7, 8, _white)]:
                    if vertical:
                        paint = (
                            (_amber if i >= 2 else _red) if lo < 6 else (_white if i != 0 else _red)
                        )
                    elif i >= len(rows) - 3:
                        paint = _red if lo < 6 else _amber
                    q = u[lo : hi + 1]
                    m.grid([skin(a, q, side), skin(b, q, side)], paint, guide=guide)
                if side == 1 and i < len(rows) - 3:
                    offset = (0, 0.05, 0) if vertical else (0, 0, 0.045)
                    p = skin(a, np.linspace(0.17, 0.96, 4), 1) + offset
                    m.rod(p, 0.041, _tin, 4)
                    p = skin(a, 0.76, 1)
                    q = skin(b, 0.76, 1)
                    m.tube(p + offset, q + offset, 0.059, _tin, 4)

    airfoil(
        [
            (2.0, -48.0, -28.3, 0, 1.22),
            (5.0, -47.9, -32.7, 0, 1.11),
            (14.0, -48.4, -39.8, 0, 0.76),
            (17.95, -48.8, -42.5, 0, 0.55),
            (18.16, -48.6, -43.0, 0, 0.16),
        ],
        1,
        True,
    )
    m.tube((-46.0, 0, 18.0), (-46.0, 0, 18.45), 0.33, _ice, 8, 0.22)
    for s in (-1, 1):
        airfoil(
            [
                (2.0, -12.0, 14.0, -1.33, 1.55),
                (9.0, -12.55, 10.1, -1.41, 1.31),
                (15.2, -12.75, 6.56, -0.96, 1.04),
                (23.0, -14.0, 2.0, -0.35, 0.93),
                (34.0, -17.2, -4.48, 0.62, 0.62),
                (43.0, -19.91, -10.29, 1.58, 0.44),
                (47.0, -20.8, -13.24, 2.28, 0.31),
                (48.05, -21.46, -14.52, 3.38, 0.27),
                (49.96, -23.19, -19.76, 8.48, 0.12),
            ],
            s,
        )
        airfoil(
            [
                (0, -45.2, -34.4, 1.74, 0.81),
                (10, -47.2, -39.4, 3.04, 0.44),
                (17, -48.4, -43.1, 3.8, 0.27),
                (18.4, -48.6, -44.35, 3.94, 0.20),
                (18.85, -48.72, -45.33, 4.0, 0.12),
            ],
            s,
        )
        tip = (-17.55, s * 47.9, 3.4)
        m.tube(tip, (-16.49, s * 48.1, 3.4), 0.46, _warn if s > 0 else _green, 10, 0.26)
        for yc, x0, z in [
            (12, -12.0, -1.58),
            (22, -13.56, -1.12),
            (31, -16.11, -0.52),
            (39, -18.46, 0.55),
        ]:
            m.tube([x0 + 2, yc * s, z], [x0 - 3.3, yc * s, z], 0.46, _wing, 9, 0.07)
        # Twin high bypass turbofans mounted ahead of the wing.
        jet_y = 15.37 * s
        jet_z = -6.31
        center = np.array([0.0, jet_y, jet_z])

        def run(x, y, ra, rb, c, k=28, cap=True):
            m.tube(center + [x, 0, 0], center + [y, 0, 0], ra, c, k, rb, cap)

        m.box((5.0, jet_y, -2.61), (11.3, 1.15, 3.11), _tin)
        run(-2.0, 2.65, 1.76, 2.55, _gap)
        run(-3.9, -1.9, 0.08, 1.19, _rim, 16)
        run(1.32, 4.86, 2.58, 3.54, _red)
        run(4.85, 5.54, 3.56, 3.69, _amber)
        run(5.52, 10.8, 3.69, 3.97, _white)
        run(10.8, 12.2, 3.97, 3.86, _white, cap=False)
        run(12.18, 12.9, 3.86, 3.62, _rim, cap=False)
        run(12.94, 12.65, 3.62, 3.27, _rim, cap=False)
        run(12.65, 11.24, 3.28, 3.16, _dark, cap=False)
        run(10.94, 11.04, 3.31, 3.41, _rubber)
        run(11.0, 12.17, 0.93, 0.17, _tin, 16)
        for t in np.arange(16) * pi / 8:
            q = np.array([t, t + 0.39, t + 0.53, t + 0.21])
            r = np.array([0.71, 3.15, 3.15, 0.75])
            blade = center + _xyz(11.23, r * np.cos(q), r * np.sin(q))
            m.poly(blade, _tin, (1, 0, 0))
        m.tube((8.0, s * 9.3, -0.8), (9.2, s * 9.3, -0.8), 0.55, _ice, 10)
    return m.bake()


@lru_cache(maxsize=1)
def cab():
    gold = _color("ffbf12")
    sun = _color("ffcf27")
    orange = _color("e77c07")
    tyre = _color("20212a", 0)
    door = _color("ab5d0d")
    m = _Mesh()

    def slab(cx, cy, cz, l, w, h, paint, r=1.0):
        # Round horizontal bumper corners and edge catchers.
        edge = []
        for j, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for a in np.linspace(j * pi / 2, (j + 1) * pi / 2, 5):
                edge.append([sx * (l / 2 - r) + r * cos(a), sy * (w / 2 - r) + r * sin(a), 0.0])
        pts = np.array(edge)
        levels = np.array(
            [
                pts * [u, u, 1] + (cx, cy, cz + z * h)
                for z, u in ((-0.5, 0.962), (-0.33, 1), (0.28, 1), (0.5, 0.965))
            ]
        )
        n = np.cross(
            np.roll(levels, -1, axis=1) - np.roll(levels, 1, axis=1), np.gradient(levels, axis=0)
        )
        m.grid(levels, paint, n, wrap=True, cap=True)

    slab(0, 0, 6.6, 94, 38, 6.5, _dark, 4.2)
    slab(0, 0, 5.24, 96, 39, 1.21, _tin, 3.1)
    slab(-1.0, 0, 12.0, 98, 41.0, 13.0, gold, 5.0)
    slab(0.0, 0, 17.0, 96.0, 41.12, 8.0, gold, 4.0)
    slab(0.0, 0, 20.0, 91.0, 40.1, 2.6, sun, 4.0)
    slab(34.2, 0, 21.16, 22.0, 30.0, 1.85, gold, 5.0)
    slab(-38.9, 0, 21.32, 14.0, 32.0, 1.65, sun, 3.0)

    # Narrow smoke-colored greenhouse, visibly raked windscreen and back glass
    def outline(z, w, a, b, t):
        return np.array(
            [
                (a + t, w, z),
                (b - t, w, z),
                (b, w - t, z),
                (b, -w + t, z),
                (b - t, -w, z),
                (a + t, -w, z),
                (a, -w + t, z),
                (a, w - t, z),
            ]
        )

    base = outline(21.19, 19.38, -36.0, 30.0, 2.8)
    roof = outline(33.36, 15.65, -22.0, 12.8, 3.1)
    m.grid([base[::-1], roof[::-1]], _glass, wrap=True, cap=True)
    # edge lines and highlighted windshield
    for s in (-1, 1):
        m.poly(
            [
                (27.9, s * 0.19, 22.84),
                (27.9, s * 15.56, 22.84),
                (14.32, s * 12.37, 32.51),
                (14.32, s * 0.19, 32.51),
            ],
            _blue,
            (1, 0, 1),
        )
    slab(-4.5, 0.0, 33.54, 35.9, 32.89, 2.57, gold, 5.16)
    # Small boot spoiler and full-width brake lamp
    slab(-45.27, 0, 23.11, 6.15, 37.45, 1.3, orange, 1.87)
    for s in (-1, 1):
        m.box((-45.0, s * 13.3, 22.3), (2.1, 1.3, 2.8), _dark)
    # Distinct checker strip and external trim.
    for s in (-1, 1):

        def at(x, y, z):
            return np.array((x, s * y, z))

        def along(x, y, z, l, w, h, p):
            m.box(at(x, y, z), (l, w, h), p)

        def surface(pts, p):
            m.poly([at(*q) for q in pts], p, (0, s, 0))

        def window(pt):
            return [(x, 19.463 - 0.3064 * (z - 21.19), z) for x, z in pt]

        surface(window([(-31.11, 22.5), (-6.45, 22.5), (-6.39, 32.36), (-18.7, 32.36)]), _blue)
        surface(window([(-4.35, 22.5), (24.45, 22.5), (9.71, 32.36), (-4.35, 32.36)]), _blue)
        m.tube(at(-33.56, 19.16, 21.41), at(-19.12, 15.65, 33.56), 1.4, gold)
        m.tube(at(27.46, 19.19, 21.53), at(9.92, 15.48, 33.69), 1.14, gold)
        m.tube(at(-5.4, 19.49, 21.52), at(-5.37, 15.72, 33.34), 0.93, _dark)
        m.tube(at(-35.0, 19.66, 21.17), at(29.0, 19.66, 21.17), 0.53, _rim)
        m.tube(at(19.88, 19.011, 22.41), at(22.0, 23.1, 23.2), 0.74, _gap)
        slab(21.02, s * 23.06, 23.61, 4.37, 4.2, 2.88, gold, 1.41)
        along(18.78, 23.23, 23.71, 0.18, 3.03, 1.68, _glass)
        # Luminous electric rails, bumper accents and side moulding
        along(0, 20.4, 7.34, 42.0, 1.39, 2.67, _dark)
        along(0, 21.2, 7.55, 34.0, 0.27, 0.76, _blueflame)
        along(0, 20.95, 6.28, 38.3, 0.94, 0.45, _rim)
        along(-1.5, 20.64, 15.47, 42.0, 0.19, 3.88, _dark)
        for k in range(22):
            along(-21.45 + 1.9 * k, 20.81, 14.53 + 1.89 * (k % 2), 1.89, 0.224, 1.88, sun)
        # Door reveals, handles and small side indicators
        for dx in (-17.4, -4.92, 17.94):
            along(dx, 20.8, 14.36, 0.224, 0.32, 10.97, door)
        for dx in (-14.0, -0.8):
            along(dx, 20.76, 18.73, 4.45, 0.54, 0.81, _tin)
            along(dx, 21.03, 18.94, 4.0, 0.29, 0.32, _rim)
        along(-43.46, 20.53, 13.33, 3.15, 0.4, 1.69, _warn)
        along(42.43, 20.57, 13.33, 3.16, 0.5, 1.82, _gold)
        # Headlights sit below the upper fenders, split daytime-running lamps
        m.box(at(48.26, 12.66, 15.93), (1.2, 10.9, 5.39), _dark)
        m.box(at(48.89, 12.99, 16.16), (0.29, 8.78, 2.67), _rim)
        m.box(at(49.12, 12.97, 16.19), (0.31, 8.11, 1.49), _ice)
        m.box(at(48.67, 12.34, 13.38), (0.37, 9.35, 0.53), _blueflame)
        m.box(at(48.29, 11.34, 8.76), (0.58, 8.82, 2.51), _gap)
        m.box(at(48.73, 11.34, 8.67), (0.49, 7.23, 0.8), _ice)
        m.box(at(-49.72, 12.14, 15.92), (0.53, 10.6, 5.19), _dark)
        m.box(at(-49.97, 12.04, 16.94), (0.058, 8.89, 1.22), _warn)
        m.box(at(-49.97, 12.04, 15.04), (0.058, 8.89, 1.12), _warn)
        m.tube(at(-47.34, 12.44, 5.84), at(-49.9, 12.44, 5.84), 1.95, _tin, 16)
        m.tube(at(-49.9, 12.44, 5.84), at(-50, 12.44, 5.84), 1.35, _blueflame, 16)
        # Hood seams and cowl air intakes
        m.rod([at(29.0, 9.0, 22.14), at(39.0, 10.72, 22.14), at(44.0, 13.44, 21.86)], 0.12, orange)
        for j in range(4):
            along(31.12 + j * 1.04, 6.7, 22.18, 0.4, 4.91, 0.16, _gap)
        # Stylized aero wheel with an exposed illuminated rim and turbine spokes
        for x in (-30.8, 30.8):

            def tire(y1, y2, r1, r2, c, k=32, cap=True):
                m.tube(at(x, y1, 9.0), at(x, y2, 9.0), r1, c, k, r2, cap)

            tire(16.12, 21.49, 9.0, 9.0, _rubber)
            tire(21.49, 22.34, 9.0, 8.41, tyre)
            tire(22.34, 22.78, 8.42, 6.87, _rubber)
            tire(22.78, 22.89, 6.88, 6.47, _rim)
            tire(22.89, 23.0, 6.47, 6.17, _blueflame)
            tire(23.0, 23.06, 6.16, 5.96, _gap)
            tire(23.07, 23.13, 5.32, 5.32, _dark)
            for j in range(7):
                a = j * pi * 2 / 7
                pts = [
                    (x + r * cos(a + t), 23.26, 9.0 + r * sin(a + t))
                    for r, t in ((1.62, 0.0), (5.94, 0.27), (5.94, 0.62), (1.62, 0.6))
                ]
                surface(pts, _rim)
            tire(23.17, 23.45, 2.47, 2.01, _tin, 16)
            tire(23.43, 23.58, 1.66, 1.49, sun, 14)
            # Extruded arch with dark gasket
            angle = np.linspace(-0.2, pi + 0.2, 19)

            def profile(r, y):
                return _xyz(x + r * np.cos(angle), s * y, 9.0 + r * np.sin(angle))

            m.grid([profile(9.0, 21.67), profile(9.72, 21.74)], _dark, guide=(0, s, 0))
            m.grid(
                [profile(9.7, 21.76), profile(10.34, 21.94), profile(11.05, 20.32)],
                gold,
                guide=(0, s, 0),
            )
            # Lift pods only visible in the low-angle hovering shots
            m.tube(at(x, 12.38, 4.3), at(x, 12.38, 3.11), 5.66, _gap, 20, 4.76)
            m.tube(at(x, 12.38, 3.11), at(x, 12.38, 2.94), 4.06, _blueflame, 18)
    m.box((48.46, 0, 14.85), (1.91, 14.13, 6.4), _dark)
    for j in range(4):
        m.box((49.49, 0.0, 12.71 + j * 1.36), (0.32, 13.5, 0.49), _tin)
    m.box((49.29, 0.0, 11.19), (0.77, 31.0, 0.47), _rim)
    m.box((49.83, 0.0, 15.33), (0.34, 2.64, 1.16), _blueflame)
    for s in (-1, 1):
        x = s * (49.33 if s == 1 else 49.71)
        m.box((x, 0.0, 9.07), (0.47, 8.96, 3.82), _gap)
        m.box((x + 0.241 * s, 0.0, 9.07), (0.032, 8.21, 3.08), _pearl)
        for k in range(-2, 3):
            m.box((x + 0.265 * s, k * 1.26, 9.07), (0.032, 0.77, 1.46), _dark)
    # Illuminated double-sided roof marquee. Letter strokes are geometry.
    slab(-3.0, 0.0, 35.32, 8.4, 20.78, 1.39, _dark, 0.67)
    m.box((-3.0, 0.0, 38.29), (5.8, 19.42, 5.35), gold)
    glyph = (
        "111011101010111",
        "010010101010010",
        "010011100100010",
        "010010101010010",
        "010010101010111",
    )
    for s in (-1, 1):
        x = -3.0 + s * 2.96
        m.box((x, 0.0, 38.29), (0.18, 18.69, 4.64), _gold)
        for i, line in enumerate(glyph):
            for j, k in enumerate(line):
                if k == "1":
                    m.box(
                        (x + 0.13 * s, (j - 7) * s, 38.29 + (2 - i) * 0.814),
                        (0.11, 1.02, 0.83),
                        _dark,
                    )
    return m.bake()
