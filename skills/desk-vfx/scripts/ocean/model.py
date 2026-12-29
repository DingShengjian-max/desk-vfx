"""A humpback with a deforming spine. Local x runs nose to tail, y across the flippers, z dorsal."""

import numpy as np, math
from scipy.interpolate import PchipInterpolator as smooth
from scipy.integrate import cumulative_trapezoid
from scipy.ndimage import gaussian_filter1d
from math import pi


def unit(a):
    return a / np.maximum(1.0e-10, np.linalg.norm(a, axis=-1, keepdims=True))


def xyz(*args):
    return np.stack(np.broadcast_arrays(*args), axis=-1)


def spline(x, k):
    return smooth(*np.array(k).T)(x)


def ease(x):
    q = np.clip(x, 0.0, 1.0)
    return q * q * (3 - 2 * q)


def meshgrid(a, b):
    return np.meshgrid(a, b, indexing="ij")


def make_mesh():
    vertices = []
    idx = []
    count = 0
    rand = np.random.default_rng(740)

    def patch(p, kind, u, v, flip=False, ring=True, fin=0):
        nonlocal count
        h, w = p.shape[:2]
        one = np.ones((h, w))
        N = unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1)))
        if ring:
            N[:, 0] = N[:, -1] = unit(N[:, 0] + N[:, -1])
        if flip:
            N = -N
        vertices.append(
            np.concatenate(
                [p, N, xyz(u * one, v * one, one * kind), (one * fin)[..., None]], axis=2
            ).reshape(-1, 10)
        )
        f = np.arange(w * h, dtype=np.uint32).reshape(h, w)[:-1, :-1].reshape(-1, 1) + count
        idx.append((f + np.array([0, 1, w, w, 1, w + 1], dtype=np.uint32)).ravel())
        count += h * w

    # Body outline. Broad, blunt rostrum and strongly tapered caudal peduncle.
    profile = np.array(
        [
            [0, 0.004, 0.004, 0.019],
            [0.004, 0.025, 0.013, 0.02],
            [0.015, 0.046, 0.026, 0.02],
            [0.042, 0.065, 0.042, 0.021],
            [0.095, 0.082, 0.060, 0.021],
            [0.158, 0.091, 0.074, 0.018],
            [0.25, 0.103, 0.092, 0.011],
            [0.33, 0.106, 0.100, 0.006],
            [0.40, 0.102, 0.101, 0.004],
            [0.49, 0.091, 0.095, 0.002],
            [0.59, 0.073, 0.081, 0.004],
            [0.65, 0.061, 0.075, 0.008],
            [0.70, 0.052, 0.071, 0.011],
            [0.77, 0.038, 0.053, 0.01],
            [0.84, 0.026, 0.035, 0.009],
            [0.90, 0.019, 0.024, 0.007],
            [0.936, 0.027, 0.016, 0.006],
            [0.963, 0.034, 0.009, 0.005],
            [0.985, 0.005, 0.001, 0.006],
        ]
    )
    shape = smooth(profile[:, 0], profile[:, 1:])

    def hull(x, theta):
        w, h, z = np.moveaxis(shape(x), -1, 0)
        ct = np.cos(theta)
        si = np.sin(theta)
        # The lip and lower jaw are formed in the skin surface.
        jaw = 1.45 + 0.52 * ease(x / 0.264)
        d = np.abs(theta) - jaw
        front = 1.0 - ease((x - 0.235) / 0.065)
        k = (
            1.0
            - 0.048 * np.exp(-((d / 0.038) ** 2)) * front
            + 0.052 * np.exp(-(((d - 0.12) / 0.109) ** 2)) * front
        )
        k += 0.03 * np.cos(3 * theta) ** 4 * (ct > 0.4) * front
        k -= (
            0.031
            * np.cos(3 * theta) ** 6
            * (ct > 0.1)
            * ease((x - 0.26) / 0.06)
            * ease((0.59 - x) / 0.27)
        )
        k += (
            0.006
            * np.sin(35 * theta + 2 * x)
            * ease((0.56 - x) / 0.15)
            * ease((np.abs(theta) - 1.85) / 0.5)
        )
        return xyz(x, w * si * k, z + h * ct * k)

    X, A = meshgrid(
        np.unique(np.r_[np.geomspace(0.00007, 0.28, 104), np.linspace(0.025, 0.985, 204)]),
        np.linspace(-pi, pi, 155),
    )
    patch(hull(X, A), 0, X, A, True)

    def knob(center, radius, kind, U=0, V=0, res=8):
        phi, th = meshgrid(np.linspace(0.01, pi - 0.01, res), np.linspace(0, 2 * pi, res + 3))
        q = xyz(np.cos(phi), np.sin(phi) * np.cos(th), np.sin(phi) * np.sin(th))
        patch(center + q * radius, kind, phi, th)

    # Lines of sensory tubercles and barnacle patches
    for a, n, x1, x2 in [
        (0, 10, 0.012, 0.192),
        (0.685, 8, 0.025, 0.184),
        (-0.685, 8, 0.025, 0.184),
        (1.29, 13, 0.013, 0.217),
        (-1.29, 13, 0.013, 0.217),
        (-1.82, 11, 0.009, 0.178),
        (1.82, 11, 0.009, 0.178),
    ]:
        for x in np.linspace(x1, x2, n):
            x = x + rand.uniform(-0.003, 0.003)
            theta = (
                a
                + rand.uniform(-0.07, 0.07)
                + (0.26 * (x / 0.23) * np.sign(a) if abs(a) > 1 else 0)
            )
            c = hull(x, theta)
            rad = rand.uniform(0.0033, 0.0077)
            knob(c, rad * np.array([1.35, 0.82, 0.92]), 3)
            if rand.random() > 0.61:
                for i in range(rand.integers(2, 6)):
                    off = unit(rand.normal(0, 1, 3) + np.array([0, np.sin(theta), np.cos(theta)]))
                    knob(c + off * rad, rand.uniform(0.001, 0.0026), 6, res=5)
    for side in [-1, 1]:
        eye = hull(0.264, 1.887 * side)
        knob(eye, [0.015, 0.0058, 0.010], 3, res=13)
        knob(eye + [0, 0.0043 * side, 0.0007], [0.0091, 0.0058, 0.0065], 4, res=15)
        knob(eye + [-0.0008, 0.0084 * side, 0.0005], [0.0048, 0.0031, 0.0048], 5)
        knob(eye + [-0.0026, 0.0111 * side, 0.0022], [0.0015] * 3, 6)
        knob(hull(0.202, 0.114 * side), [0.016, 0.0044, 0.0019], 5)
        # Long, scalloped pectoral fins with a twisted leading edge
        s, t = meshgrid(np.linspace(0, 1, 129), np.linspace(0, 2 * pi, 31))
        xs = spline(
            s,
            [
                (0, 0.275),
                (0.12, 0.293),
                (0.31, 0.319),
                (0.52, 0.356),
                (0.7, 0.412),
                (0.87, 0.466),
                (1, 0.532),
            ],
        )
        w = spline(
            s,
            [
                (0, 0.04),
                (0.16, 0.044),
                (0.32, 0.048),
                (0.55, 0.043),
                (0.68, 0.038),
                (0.85, 0.022),
                (0.98, 0.006),
                (1, 0.0003),
            ],
        )
        ripple = (
            0.0038
            * (np.sin(54 * s + 0.6) + 0.36 * np.cos(s * 121))
            * np.maximum(0, -np.cos(t)) ** 2
            * ease(s / 0.3)
            * ease((1 - s) / 0.18)
        )
        y = 0.081 + 0.274 * s - 0.002 * np.cos(t) * s
        z = -0.031 - 0.068 * np.sin(s * 2.67) - 0.006 * s
        dx = w * np.cos(t) + ripple
        q = xyz(
            xs + dx,
            side * y,
            z + 0.015 * np.sin(t) * (1.0 - 0.94 * s**0.67) - 0.4 * dx * np.cos(s * 3.5),
        )
        patch(q, 1, s, t, side == 1, True, side * s)
        # Crescent flukes with centre notch and a serrated trailing edge
        s, t = meshgrid(np.linspace(0, 1, 106), np.linspace(0, 2 * pi, 28))
        lead = spline(
            s, [(0, 0.893), (0.23, 0.907), (0.5, 0.935), (0.7, 0.961), (0.9, 1.01), (1, 1.05)]
        )
        trail = spline(
            s,
            [
                (0, 0.986),
                (0.051, 1.001),
                (0.21, 1.003),
                (0.56, 1.018),
                (0.75, 1.021),
                (0.91, 1.033),
                (1, 1.05),
            ],
        )
        dx = (trail - lead) * (0.5 - 0.5 * np.cos(t))
        q = xyz(
            lead + dx + 0.002 * np.sin(76 * s) * np.sin(t * 0.5) ** 6,
            s * 0.179 * side,
            0.004
            + 0.026 * s**3
            - 0.012 * np.sin(s * 3.4)
            + 0.014 * (1 - s**1.3) * np.sin(t)
            + 0.23 * dx * np.sin(s * 5),
        )
        patch(q, 2, s, t, side == -1)
    # Small bent dorsal fin
    s, t = meshgrid(np.linspace(0, 1, 43), np.linspace(0, 2 * pi, 25))
    xs = spline(s, [(0, 0.661), (0.4, 0.68), (0.7, 0.703), (1, 0.727)])
    w = spline(s, [(0, 0.079), (0.34, 0.04), (0.58, 0.027), (0.86, 0.014), (1, 0.001)])
    patch(xyz(xs + w * np.cos(t), 0.016 * (1.0 - s) * np.sin(t), 0.066 + s * 0.064), 3, s, t, True)
    return np.vstack(vertices).astype("f"), np.concatenate(idx)


forward = np.array([0.827, -0.562, 0.0])
back = np.array([0.562, 0.827, 0.0])
up = np.array([0.0, 0.0, 1.0])


def world(u, v, z=0):
    return xyz(u * 0.827 + v * 0.562 - 54.0, -u * 0.562 + v * 0.827 + 44.0, z)


def path(t):
    # centre coordinates, elevation, heading, pitch up, roll, arc amount, length
    keys = np.array(
        [
            [0, -880, 154, -130, 197, 0, 0, -8, 680],
            [1.42, -5, 4, -85, 189, 0, 7, -10, 734],
            [2.95, 895, -85, -153, 174, -7, -4, 8, 645],
            [3.19, 900, 0, -210, 15, 0, 0, 0, 505],
            [4.55, 240, 46, -138, -8, 14, 10, -12, 480],
            [5.64, -29, 39, -80, 9, 1, 7, -7, 479],
            [6.5, -281, -8, -109, 25, -5, -7, 8, 476],
            [7.66, -754, -323, -296, 47, -48, -14, 12, 488],
            [8.1, 195, 64, -865, 34, 53, -4, -14, 501],
            [8.92, 130, 21, -510, 10, 65, -1, -13, 496],
            [9.53, 93, 15, -232, 3, 63, -5, -14, 494],
            [9.81, 56, 20, -71, 3, 65, -9, -12, 491],
            [10.16, 26, 23, 86, 6, 56, -19, -23, 495],
            [10.61, -14, 22, 241, 5, 37, -32, -34, 505],
            [11.11, -61, 9, 354, 0, 9, -42, -48, 520],
            [11.37, -74, -1, 346, -2, -8, -47, -58, 518],
            [11.78, -105, -19, 204, -6, -43, -59, -44, 502],
            [12.12, -119, -28, 4, -11, -63, -52, -26, 482],
            [12.56, -145, -28, -283, -15, -72, -25, 5, 480],
            [13.3, -154, -12, -668, -15, -70, 0, 0, 480],
            [15.0, -200, 5, -900, 0, -62, 0, 0, 492],
        ]
    )
    return smooth(keys[:, 0], keys[:, 1:])(t)


class Whale:
    def __init__(self):
        self.mesh, self.idx = make_mesh()
        self.x = self.mesh[:, 0]
        self.m = np.clip((self.x * 560).round().astype("i"), 0, 599)
        self.fin = self.mesh[:, 9]
        self.s = np.arange(600) / 560

    def pose(self, t):
        a, b, c, h, p, r, curve, length = path(t)
        if 2.74 < t < 3.4 or 7.51 < t < 8.50 or t >= 13.4:
            return None
        h, p, r, curve = np.deg2rad([h, p, r, curve])
        s = self.s
        stroke = np.sin(t * 5.4 - s * 3.74)
        pitch = (
            -p
            + curve * (s - 0.41) * 1.76
            + stroke * ease((s - 0.44) / 0.53) * (0.50 if t < 9.8 else 0.32)
        )
        yaw = h + 0.09 * np.cos(t * 3.5 + s * 3) * s
        B = np.cos(yaw[:, None]) * forward + np.sin(yaw[:, None]) * back
        D = B * np.cos(pitch[:, None]) + up * np.sin(pitch[:, None])
        lat = np.cross(up, B)
        U = np.cross(D, lat)
        # negative roll exposes the white throat and the near-side fin
        peak = ease((t - 10.03) / 0.94) * ease((12.35 - t) / 0.86)
        rot = r + 0.08 * np.sin(2 * t + s * 4) + peak * 1.24 * ease((s - 0.59) / 0.365)
        Y = lat * np.cos(rot[:, None]) + U * np.sin(rot[:, None])
        Z = -lat * np.sin(rot[:, None]) + U * np.cos(rot[:, None])
        C = cumulative_trapezoid(D, s, axis=0, initial=0)
        C = C - C[230] + world(a, b, c) / length
        m = self.m
        xyz0 = self.mesh[:, :3].copy()
        n = self.mesh[:, 3:6].copy()
        target = self.fin != 0
        frac = self.fin[target]
        flap = 0.20 * np.sin(t * 3.8 + frac * 1.4) + 0.16
        spread = ease((t - 9.86) / 0.91) * ease((12.07 - t) / 0.6)
        flap = flap * (1 - spread) + np.where(frac < 0, -0.78, -0.02) * spread
        xyz0[target, 2] += frac * frac * flap * 0.27
        xyz0[target, 1] -= frac * frac * frac * (0.036 + 0.099 * spread * (frac < 0))
        xyz0[target, 0] -= frac * frac * 0.061 * spread * (frac < 0)
        n[target, 1] -= n[target, 2] * frac * flap * 1.6
        F = np.stack([D, Y, Z], axis=1).astype("f")[m]
        xyz0[:, 0] -= s[m]
        posed = self.mesh.copy()
        posed[:, :3] = (np.einsum("ij,ijk->ik", xyz0, F) + C[m]) * length
        posed[:, 3:6] = unit(np.einsum("ij,ijk->ik", n, F))
        return posed
