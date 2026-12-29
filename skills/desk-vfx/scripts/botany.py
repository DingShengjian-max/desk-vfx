"""Generate a dry branch bearing individually timed moss, leaves and ferns.

Vertices contain 22 float32 attributes in the order read by shaders/plant.vert.
All lengths are expressed in local model units, not output pixels. The growth
coordinate is measured along X, which is approximately the length of the wood.
"""

import random
from functools import lru_cache
from math import pi, cos, sin, sqrt
from operator import index

import numpy as np
from scipy.interpolate import CubicHermiteSpline
from scipy.ndimage import gaussian_filter1d


DEFAULT_SEED = 592
tau = 2 * pi
v = np.array
up = v([0.0, 0.0, 1.0])
ex = v([1.0, 0.0, 0.0])


def norm(x):
    return x / np.sqrt(np.maximum((x * x).sum(-1, keepdims=True), 1.0e-12))


def vec(a, z=0):
    return v([cos(a), sin(a), z])


def mix(a, b, t):
    return a + (b - a) * t


def sideways(d):
    return norm(np.cross(d, up if abs(d[2]) < 0.94 else ex))


@lru_cache(maxsize=128)
def grid(h, w):
    """Two triangles per quad. Duplicate seam columns are already in the mesh."""
    a = np.arange(h * w, dtype=np.int32).reshape(h, w)[:-1, :-1].reshape(-1, 1)
    return (a + v([0, 1, w, 1, w + 1, w], np.int32)).ravel()


def curve(nodes, res, stiff=0.52):
    nodes = np.array(nodes, float)
    d = np.linalg.norm(np.diff(nodes[:, :3], axis=0), axis=1)
    t = np.r_[0, np.cumsum(d)]
    deriv = np.gradient(nodes, t, axis=0)
    deriv[1:-1] *= stiff
    f = CubicHermiteSpline(t, nodes, deriv)
    return f(np.linspace(0, t[-1], res))


def frames(points):
    # rotation-minimising frame
    D = norm(np.gradient(points, axis=0))
    B = [sideways(D[0])]
    for d in D[1:]:
        B.append(norm(B[-1] - np.dot(B[-1], d) * d))
    B = v(B)
    T = np.cross(D, B)
    return D, B, T


# Control points give x, y, z and radius, from the broken base to the narrow tip.
wood = [
    [-322, -9, 12, 12.3],
    [-310, -7, 11, 11.8],
    [-275, -8, 11, 11.2],
    [-246, -6, 13, 11.7],
    [-205, 6, 21, 11.1],
    [-183, 10, 28, 11.7],
    [-166, 15, 42, 10.2],
    [-152, 16, 49, 11.7],
    [-127, 11, 47, 10.2],
    [-103, 4, 49, 10.4],
    [-83, 1, 63, 10.6],
    [-70, -3, 85, 9.0],
    [-49, -12, 94, 10.3],
    [-27, -16, 100, 8.3],
    [-14, -15, 110, 8.1],
    [9, -13, 113, 9.2],
    [35, -6, 111, 8.5],
    [53, 12, 99, 7.6],
    [60, 14, 86, 7.8],
    [76, 20, 80, 8.1],
    [106, 21, 85, 6.7],
    [139, 27, 84, 6.2],
    [164, 31, 77, 7.4],
    [179, 37, 68, 5.3],
    [211, 38, 57, 4.9],
    [234, 32, 43, 4.1],
    [254, 23, 36, 4.9],
    [283, 12, 23, 3.1],
    [329, -4, 2, 0.88],
]

# Groundcover and leafy whorls
moss = [
    (83, 105, 38),
    (102, 121, 45),
    (117, 133, 65),
    (136, 151, 66),
    (167, 168, 74),
    (68, 92, 39),
    (111, 117, 57),
]
olive = [
    (98, 126, 47),
    (125, 148, 64),
    (156, 175, 84),
    (105, 133, 58),
    (151, 159, 82),
    (150, 161, 70),
]
jade = [(57, 103, 50), (77, 115, 55), (95, 131, 51), (68, 117, 65), (101, 143, 64), (132, 154, 68)]
pale = [
    (173, 181, 110),
    (175, 183, 103),
    (154, 161, 75),
    (160, 178, 95),
    (188, 184, 107),
    (179, 195, 112),
]
ferns = [
    (83, 131, 56),
    (107, 146, 71),
    (91, 135, 56),
    (103, 145, 58),
    (92, 148, 72),
    (131, 154, 58),
]


def shape(x):
    return np.interp(
        x,
        [-325, -280, -241, -210, -153, -95, -59, -22, 42, 78, 123, 174, 221, 253, 289, 330],
        [
            0.35,
            0.91,
            1.11,
            0.87,
            0.96,
            1.14,
            0.83,
            0.92,
            0.86,
            0.74,
            1.02,
            1.12,
            0.88,
            0.93,
            0.66,
            0.10,
        ],
    )


class _Builder:
    def __init__(self, seed):
        # The original shot used two independent random streams. Never seed
        # Python's or NumPy's process-wide RNGs when a skill imports this file.
        rand = random.Random(seed)
        self.r, self.pick = rand.uniform, rand.choice
        self.rng = np.random.default_rng(42 if seed == DEFAULT_SEED else seed % (1 << 64))
        self.verts = []
        self.faces = []
        self.counter = 0
        self.trunk = None

    def color(self, colors, k=1):
        return v(self.pick(colors)) * self.r(0.83, 1.12) * k

    # pos 0:3, normal 3:6, albedo 6:9, uv & type 9:12, root 12:15,
    # growth coordinate, start, duration 15:18, local bud 18:21, leaf delay 21
    def mesh(self, P, N, C, U, V, kind, g=None, bud=None, delay=0):
        """Append a row-major patch. Growth data is shared across each bud."""
        h, w = P.shape[:2]
        a = np.zeros((h, w, 22), np.float32)
        a[:, :, :3] = P
        a[:, :, 3:6] = N
        a[:, :, 6:9] = C
        a[:, :, 9] = U
        a[:, :, 10] = V
        a[:, :, 11] = kind
        if g is not None:
            a[:, :, 12:15] = g[0]
            a[:, :, 15:18] = g[1:]
            a[:, :, 18:21] = bud if bud is not None else g[0]
            a[:, :, 21] = delay
        self.verts.append(a.reshape(-1, 22))
        self.faces.append(grid(h, w) + self.counter)
        self.counter += h * w

    def bark(self, nodes, sides=30, steps=120, base=False, grain=1.0):
        """Sweep a subtly fluted cylinder along a perturbed spline."""
        spine = curve(nodes, steps, 0.62)
        P = spine[:, :3]
        rad = spine[:, 3]
        for sig, k in [(4, 0.12), (1, 0.043)]:
            n = gaussian_filter1d(self.rng.normal(size=P.shape), sig, axis=0)
            P += n * (k * sqrt(sig)) * np.maximum(1.1, rad[:, None])
        D, B, T = frames(P)
        a = np.linspace(0, tau, sides + 1)[None, :, None]
        s = np.cumsum(np.linalg.norm(np.gradient(P, axis=0), axis=1))[:, None, None]
        u = a + 0.26 * np.sin(0.021 * s) + 0.07 * np.cos(0.08 * s + a * 2)
        N = B[:, None] * np.cos(u) + T[:, None] * np.sin(u)
        scale = (
            1
            + 0.074 * np.cos(u * 3 + 0.066 * s)
            + 0.059 * np.sin(u * 7 - 0.055 * s)
            + 0.053 * np.sin(u * 13 + 0.097 * s)
            + 0.033 * np.cos(u * 21 + 0.159 * s)
        )
        scale += self.rng.normal(size=(steps, sides + 1, 1)) * 0.036
        scale[:, -1] = scale[:, 0]
        q = P[:, None] + rad[:, None, None] * N * scale
        if base:
            q[0] += D[0] * (1.6 * np.sin(a[0] * 4) + self.rng.normal(size=(sides + 1, 1)) * 1.2)
        q[:, -1] = q[:, 0]
        q[:, :, 2] = np.maximum(q[:, :, 2], 0.12)
        normals = norm(np.cross(np.gradient(q, axis=1), np.gradient(q, axis=0)))
        normals = norm(0.55 * normals + 0.45 * N)
        A = a[0, :, 0] / tau
        self.mesh(
            q,
            normals,
            v([114, 94, 76]) * self.r(0.88, 1.06),
            A,
            s[:, :, 0] * grain / 198 + self.r(0, 1),
            1,
        )
        if base or rad[0] > 3.8:
            rings = np.linspace(0, 1, 7)[:, None, None]
            wood = mix(P[0] + 0.3 * D[0], q[0], rings)
            wood += D[0] * (0.45 * np.sin(a * 7) + 0.4 * np.cos(a * 4)) * rings
            self.mesh(
                wood,
                -D[0],
                v([157, 123, 83]),
                (rings * np.cos(a))[:, :, 0],
                (rings * np.sin(a))[:, :, 0],
                2,
            )
        return np.c_[P, rad]

    def stem(self, points, rad, C, g, sides=4, end=0.07, delay=0, bud=None, kind=3):
        P = v(points)
        D, B, T = frames(P)
        a = np.linspace(0, tau, sides + 1)[None, :, None]
        N = B[:, None] * np.cos(a) + T[:, None] * np.sin(a)
        t = np.linspace(0, 1, len(P))[:, None, None]
        q = P[:, None] + N * mix(rad, end, t)
        self.mesh(q, N, C, 0, t[:, :, 0], kind, g, bud, delay)

    def branch(self):
        self.trunk = self.bark(wood, 46, 414, True)
        for line in [
            [
                [7, -14, 112, 6.6],
                [27, -30, 105, 5.5],
                [44, -44, 94, 4.6],
                [63, -56, 84, 4.1],
                [89, -57, 81, 3.2],
                [108, -63, 88, 1.8],
                [129, -63, 91, 0.3],
            ],
            [[87, -57, 81, 2.4], [101, -69, 79, 1.7], [113, -81, 76, 0.47]],
            [[48, -46, 92, 2.8], [55, -50, 103, 1.6], [54, -53, 113, 0.68]],
            [
                [159, 31, 77, 5.4],
                [163, 45, 94, 4.4],
                [158, 60, 116, 3.7],
                [162, 62, 139, 2.3],
                [171, 67, 158, 0.52],
            ],
            [[159, 60, 119, 2.8], [145, 68, 133, 1.8], [134, 80, 139, 0.52]],
            [[163, 45, 94, 3.4], [175, 51, 106, 2.1], [194, 51, 115, 1.4], [210, 55, 129, 0.5]],
            [[192, 51, 114, 1.6], [200, 52, 111, 0.84], [208, 51, 114, 0.32]],
            [
                [207, 38, 57, 4.8],
                [223, 53, 44, 3.6],
                [245, 68, 33, 2.7],
                [260, 82, 11, 1.9],
                [279, 92, 1.1, 0.75],
            ],
            [
                [251, 23, 36, 4.5],
                [253, -3, 28, 3.9],
                [259, -22, 32, 3.4],
                [270, -36, 20, 2.8],
                [291, -61, 2, 1.3],
                [300, -72, 0.8, 0.48],
            ],
            [[257, -20, 31, 2.6], [274, -29, 44, 1.7], [290, -28, 49, 0.59]],
            [[270, -36, 20, 1.5], [271, -48, 14, 0.93], [270, -58, 17, 0.32]],
            [[-104, 3, 50, 5.8], [-105, -10, 43, 4.2], [-111, -19, 31, 1.7], [-109, -21, 27, 1.0]],
            [[-148, 15, 48, 4.4], [-159, 27, 62, 3.0], [-160, 30, 68, 1.9]],
            [[-45, -10, 96, 5.2], [-47, 1, 113, 3.5], [-44, 3, 119, 2.6]],
            [[-235, -3, 15, 4.3], [-229, -10, 19, 3], [-225, -15, 23, 2.2]],
        ]:
            self.bark(line, 15, len(line) * 10, False, 1.6)
        for x in [-296, -262, -185, -150, -100, -62, -42, 8, 53, 74, 160, 181, 210, 250, 279]:
            p, _, d, rr = self.attach(x, self.r(-1.13, 1.1))
            self.bark(
                [
                    list(p) + [rr * 0.57],
                    list(p + rr * d) + [rr * 0.45],
                    list(p + d * rr * 1.24 + ex * 1.8) + [rr * 0.36],
                ],
                13,
                8,
            )

    def attach(self, x, a):
        """Sample the local bark surface, including its radial direction."""
        j = np.abs(self.trunk[:, 0] - x).argmin()
        p = self.trunk[j, :3]
        rr = self.trunk[j, 3]
        f = norm(self.trunk[min(len(self.trunk) - 1, j + 2), :3] - self.trunk[max(j - 2, 0), :3])
        b = norm(np.cross(up, f))
        d = np.cross(f, b) * cos(a) + b * sin(a)
        return p, p + d * rr * 0.72, d, rr

    # A leaf is a folded, curved lamina with a central vein, attached to a shoot.
    def leaf(self, p, d, L, w, C, g, kind=4, curl=0.16, roll=0.0, delay=0.16, res=5, bend=0.12):
        d = norm(d)
        y = sideways(d)
        y = cos(roll) * y + sin(roll) * np.cross(y, d)
        n = np.cross(y, d)
        t = np.linspace(0, 1, res)[:, None, None]
        u = v([-1.0, 0.0, 1.0])[None, :, None]
        tip = 0.018
        wid = w * (
            tip
            + np.power(
                np.maximum(0, np.sin(np.pi * t ** (1.18 if kind == 4 else 0.87))),
                0.68 if kind in (4, 6) else 1.0,
            )
        )
        arc = curl * t * (1.45 - 2.0 * t)
        z = arc * L + wid * (0.24 * np.abs(u) + 0.31 * u * (t - 0.5))
        P = p + d * (L * t) + y * (wid * u + bend * L * t * (1 - t)) + n * z
        N = norm(n - 0.44 * u * y - d * curl * (1.45 - 4 * t) - 0.16 * y * (t - 0.5))
        self.mesh(P, N, C, u[..., 0], t[..., 0], kind, g, p, delay)

    def cushion(self, x, a):
        h = shape(x)
        p, q, d, rr = self.attach(x, a)
        if q[2] < 1.0:
            return
        e = sideways(d)
        f = np.cross(e, d)
        L = self.r(9, 24) * h
        g = (q, x + self.r(-8, 8), self.r(-0.04, 0.16), self.r(0.36, 0.59))
        C = self.color(moss)
        for j in range(8):
            phi = j * 2.40
            k = self.r(0.18, 1.05)
            dd = norm(d + (cos(phi) * e + sin(phi) * f) * k)
            leaflet_length = L * self.r(0.59, 1.17)
            self.leaf(
                q + dd * self.r(0, 3),
                dd,
                leaflet_length,
                leaflet_length * self.r(0.082, 0.21),
                C * self.r(0.71, 1.1),
                g,
                5,
                self.r(-0.09, 0.22),
                self.r(-1.4, 1.4),
                self.r(0.01, 0.12),
                3,
            )

    def shrub(self, x, a, large):
        p, q, d, rr = self.attach(x, a)
        if q[2] < 1.9:
            return
        scale = shape(x) * self.r(0.78, 1.23)
        L = (self.r(30, 63) if large else self.r(19, 48)) * scale
        D = norm(d + vec(self.r(0, tau), self.r(0.12, 0.77)) * 0.44)
        dir2 = norm(D + up * self.r(0.09, 0.97))
        if D[2] < -0.2:
            L = min(L, (q[2] - 1) / -D[2])
        if L < 7.0:
            return
        g = (q, x + self.r(-16, 16), self.r(0.08, 0.35), self.r(0.5, 0.73))
        colors = self.pick([olive, jade, jade, pale] if large else [pale, jade, olive, olive])
        C = self.color(colors)
        phase = self.r(-pi, pi)
        end = q + (D * 0.55 + dir2 * 0.45) * L
        self.stem([q, q + D * L * 0.62, end], max(0.48, L * 0.018), C * 0.76, g, 4, 0.27)
        er = sideways(dir2)
        et = np.cross(dir2, er)
        n = 7 if large else 9
        for j in range(n):
            t = 0.16 + j * 0.833 / (n - 1)
            frompt = (
                mix(q, q + D * L * 0.62, t / 0.62)
                if t < 0.62
                else mix(q + D * L * 0.62, end, (t - 0.62) / 0.38)
            )
            phi = phase + j * 2.38
            dd = norm(er * cos(phi) + et * sin(phi) + dir2 * (0.12 + t * 0.8) + up * 0.24)
            size = (self.r(16, 31) if large else self.r(9, 19)) * scale * (1.22 - 0.42 * t)
            C1 = C * self.r(0.89, 1.15) * (0.77 + 0.42 * t)
            self.leaf(
                frompt,
                dd,
                size,
                size * self.r(0.225, 0.42),
                C1,
                g,
                4 if large else 6,
                self.r(0.08, 0.4),
                self.r(-0.87, 0.87),
                0.05 + 0.36 * t,
                7 if large else 5,
                self.r(-0.6, 0.6),
            )

    def fern(self, x, a, az, L, tilt, curveamt=1.45):
        p, q, d, rr = self.attach(x, a)
        g = (q, x + self.r(-5, 5), self.r(0.21, 0.4), self.r(0.68, 0.78))
        C = self.color(ferns)
        rot = self.r(-0.65, 0.65)
        # Alternate leaflets on the two sides, delaying those nearer the tip.
        steps = int(L / 5.4) + 4
        T = np.linspace(0, 1, steps)
        pts = [q]
        for t in T[1:]:
            b = tilt + curveamt * t**1.7
            D = norm(d * 0.26 * (1 - t) + up * cos(b) + vec(az + rot * t) * sin(b))
            pts.append(pts[-1] + D * L / (steps - 1))
        self.stem(pts, 0.94, C * 1.21, g, 5, 0.12)
        for i in range(3, steps):
            t = T[i]
            D = norm(pts[i] - pts[i - 1])
            k = vec(az + rot * t + pi / 2)
            k = norm(k - D * np.dot(D, k))
            for side in (-1, 1):
                look = norm(k * side + D * (0.32 + t**3 * 0.94) + up * 0.14)
                size = (
                    L
                    * (0.065 + 0.104 * sin(t * pi) ** 0.7)
                    * (1 - 0.81 * t**3)
                    * self.r(0.87, 1.15)
                )
                o = mix(pts[i], pts[i - 1], 0.28 + 0.216 * side)
                self.leaf(
                    o,
                    look,
                    size,
                    min(3.3, size * 0.2) * self.r(0.81, 1.14),
                    C * self.r(0.88, 1.14) * (0.82 + 0.35 * t),
                    g,
                    7,
                    self.r(0.08, 0.32),
                    self.r(-0.4, 0.4),
                    0.18 + t * 0.51,
                    6,
                    side * 0.87,
                )

    def seed_head(self, p, d, L, C, g, delay):
        D = norm(d)
        B = sideways(D)
        T = np.cross(D, B)
        u = np.linspace(0, tau, 6)[None, :, None]
        t = np.linspace(0.01, pi - 0.01, 5)[:, None, None]
        N = (B * np.cos(u) + T * np.sin(u)) * np.sin(t) - D * np.cos(t)
        pts = p + L * (0.38 * N + 0.47 * D - 0.14 * D * np.cos(t))
        self.mesh(pts, N, C, 0, 0, 8, g, p, delay)

    def spray(self, x, a, az, L):
        p, q, d, rr = self.attach(x, a)
        g = (q, x + self.r(-7, 7), self.r(0.27, 0.43), self.r(0.6, 0.81))
        C = self.color(pale)
        D = norm(d * 0.5 + vec(az, self.r(0.58, 1.5)))
        mid = q + L * D * 0.52
        end = mid + norm(D + up * 0.49) * L * 0.52
        self.stem([q, mid, end], 0.98, v([137, 108, 62]), g, 5, 0.29)
        for j in range(7):
            t = 0.4 + 0.60 * j / 6
            o = mix(q, mid, t / 0.52) if t < 0.52 else mix(mid, end, (t - 0.52) / 0.48)
            step = norm(vec(j * 2.38 + az, self.r(-0.1, 1)) + D * 0.91)
            h = L * self.r(0.12, 0.36) * (1.65 - t)
            tip = o + h * step
            self.stem([o, tip], 0.61, C * 0.76, g, 4, 0.25, 0)
            for z in range(4):
                b = z / 3
                dir1 = norm(vec(j + 2.4 * z + az, self.r(0, 1)) + step * (0.5 + b))
                size = (0.14 - 0.064 * b) * L * self.r(0.78, 1.23)
                pt = mix(o, tip, b)
                self.leaf(
                    pt,
                    dir1,
                    size,
                    size * 0.31,
                    C * self.r(0.86, 1.23),
                    g,
                    6,
                    0.14,
                    self.r(-1.3, 1.3),
                    0.32 + 0.26 * t,
                    5,
                )
            for z in range(3):
                D2 = norm(vec(az + z * 2.1, self.r(0.1, 0.6)) + step * 0.8)
                self.seed_head(
                    tip, D2, self.r(2.25, 4.2), v([230, 219, 151]) * self.r(0.78, 1.14), g, 0.56
                )

    def heather(self, x, a, size):
        p, q, d, rr = self.attach(x, a)
        if q[2] < 2:
            return
        D = norm(d + vec(self.r(0, tau), self.r(0.26, 0.68)) * 0.7)
        L = self.r(49, 84) * size
        if D[2] < -0.14:
            L = min(L, (q[2] - 3) / -D[2])
        if L < 20:
            return
        C = self.color(self.pick([pale, pale, olive, jade]))
        g = (q, x + self.r(-12, 12), self.r(0.17, 0.4), self.r(0.5, 0.80))
        step = norm(D + up * 0.36)
        end = q + step * L
        self.stem([q, end], 0.67, C * 0.62, g, 3, 0.27)
        phase = self.r(-pi, pi)
        u = sideways(step)
        b = np.cross(step, u)
        for j in range(6):
            t = 0.45 + j * 0.11
            a = phase + 2.4 * j
            p = mix(q, end, t)
            d2 = norm(step * self.r(0.31, 1.34) + u * cos(a) + b * sin(a))
            tip = p + d2 * L * self.r(0.18, 0.36) * (1.52 - t)
            self.stem([p, tip], 0.38, C * 0.78, g, 3, 0.13)
            cc = C * self.r(0.82, 1.17)
            for k in range(5):
                pt = mix(p, tip, 0.25 + 0.18 * k)
                size1 = self.r(5.6, 11) * min(1.0, size + 0.11)
                dd = norm(d2 * (0.4 + 0.18 * k) + vec(k * 2.4 + a, self.r(-0.38, 0.75)))
                self.leaf(
                    pt,
                    dd,
                    size1,
                    size1 * self.r(0.18, 0.34),
                    cc * self.r(0.87, 1.21),
                    g,
                    6,
                    0.13,
                    self.r(-1.1, 1.1),
                    0.25 + 0.068 * k,
                    4,
                )
            if self.r(0, 1) < 0.31:
                self.seed_head(
                    tip, d2, self.r(1.7, 3.9), v([235, 223, 173]) * self.r(0.85, 1.18), g, 0.53
                )

    def grow(self):
        # Draw order is significant. Renderer can stop after wood or moss.
        self.branch()
        for i in range(801):
            self.cushion(self.r(-320, 306), self.r(-pi, pi))
        for i in range(295):
            self.shrub(self.r(-322, 298), self.r(-2.69, 2.69), i % 4 == 0)
        for x, az, l in [
            (-289, -2.7, 83),
            (-263, 2.7, 121),
            (-191, 0.7, 96),
            (-131, 1.5, 117),
            (-93, 2.95, 84),
            (-51, 2.05, 111),
            (6, 0.74, 91),
            (63, 2.2, 86),
            (124, 1.65, 114),
            (160, 0.08, 128),
            (211, 1.16, 102),
            (251, -0.36, 106),
        ]:
            self.spray(x, self.r(-0.55, 0.65), az, l)
        for x, angle, az, l, t, k in [
            (-286, 0.5, 2.8, 105, 0.55, 1.51),
            (-251, 0.21, 2.85, 152, 0.21, 1.72),
            (-222, -1.04, 3.8, 95, 0.5, 1.98),
            (-152, 0.65, 0.56, 111, 0.08, 1.36),
            (-116, -1.1, -1.8, 96, 0.5, 1.88),
            (-88, 0.13, 2.8, 138, 0.16, 1.1),
            (-39, -0.27, 0.15, 104, 0.47, 1.61),
            (6, 0.64, 2.18, 129, 0.09, 1.92),
            (21, -1.33, -0.79, 94, 0.61, 1.56),
            (97, 0.18, 2.72, 114, 0.21, 1.72),
            (151, -0.35, 0.28, 159, 0.18, 1.56),
            (167, 0.74, 0.54, 111, 0.29, 2.01),
            (195, -1.05, -1.24, 98, 0.43, 2.05),
            (233, 0.73, 1.29, 134, 0.14, 1.2),
            (262, -0.12, 0.37, 108, 0.44, 1.28),
        ]:
            self.fern(x, angle, az, l, t, k)
        for i in range(124):
            x = self.r(-324, 293)
            self.heather(x, self.r(-2.69, 2.69), shape(x) * self.r(0.76, 1.29))
        for i in range(24):
            x = self.r(-300, 271)
            self.fern(
                x,
                self.r(-1.89, 1.79),
                self.r(0, tau),
                self.r(72, 117) * shape(x),
                self.r(0.33, 1.27),
                self.r(0.77, 2.2),
            )


def build(seed=DEFAULT_SEED):
    """Return a new (N, 22) float32 vertex array and a flat uint32 index array.

    None and 592 reproduce the original shot. Other integer seeds change
    surface details and the placement of shoots without moving the anchor.
    """
    seed = DEFAULT_SEED if seed is None else index(seed)
    garden = _Builder(seed)
    garden.grow()
    return np.vstack(garden.verts), np.concatenate(garden.faces).astype(np.uint32)
