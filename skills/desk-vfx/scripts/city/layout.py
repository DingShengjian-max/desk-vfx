"""Parametric scene geometry in right, away and upward desk coordinates."""

import math
import numpy as np
from scipy.interpolate import PchipInterpolator, CubicSpline
from math import pi, sin, cos


def sat(x):
    return min(1.0, max(0.0, x))


def sm(a, b, x):
    s = sat((x - a) / (b - a))
    return s * s * (3.0 - 2.0 * s)


def ease(a, b, x):
    s = np.clip((x - a) / (b - a), 0, 1)
    return s * s * (3.0 - 2.0 * s)


def keys(p):
    return PchipInterpolator(*zip(*p))


def unit(x):
    return x / np.maximum(1.0e-8, np.linalg.norm(x, axis=-1, keepdims=True))


def vec(x, y, z):
    return np.stack(np.broadcast_arrays(x, y, z), -1)


def rot(a):
    c = cos(a)
    s = sin(a)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def roll(a):
    c = cos(a)
    s = sin(a)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])


def pitch(a):
    c = cos(a)
    s = sin(a)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


travel = keys(
    [
        (0, -366.0),
        (1.79, -366.0),
        (2.22, -324.0),
        (4.75, 238.0),
        (5.36, 284.0),
        (16.28, 284.0),
        (16.59, 235.0),
        (17.92, -328.0),
        (18.18, -366.0),
        (20, -366.0),
    ]
)


def night(t):
    return sm(2.0, 6.5, t) * sm(18.4, 15.26, t)


def xyzcolor(verts, norm, col, mat):
    v = np.asarray(verts).reshape(-1, 3)
    n = np.broadcast_to(norm, v.shape) if np.size(norm) == 3 else np.asarray(norm).reshape(-1, 3)
    return np.column_stack((v, n, np.broadcast_to(col, v.shape), np.full(len(v), mat)))


class Parts:
    def __init__(self):
        self.all = []

    def add(self, a):
        self.all.append(a)

    def mesh(self):
        return np.ascontiguousarray(np.concatenate(self.all), "f")

    def quads(self, p, col, mat, n=None):
        a = np.array(p).reshape(-1, 4, 3)
        v = a[:, [0, 1, 2, 0, 2, 3], :]
        if n is None:
            n = unit(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]))
            n = np.repeat(n, 6, axis=0)
        elif np.size(n) > 3:
            n = np.asarray(n).reshape(-1, 4, 3)[:, [0, 1, 2, 0, 2, 3]]
        self.add(xyzcolor(v, n, col, mat))

    def box(self, cen, dim, col, mat=0, R=None):
        xyz = boxverts * dim
        if R is not None:
            xyz = xyz @ R.T
        self.quads(xyz + cen, col, mat)

    def cyl(self, a, b, r, col, mat=0, m=12):
        a = np.array(a)
        b = np.array(b)
        z = unit(b - a)
        u = unit(np.cross(z, [1, 0, 0] if abs(z[0]) < 0.71 else [0, 1, 0]))
        v = np.cross(z, u)
        ang = np.arange(m) * math.tau / m
        dirs = u * np.cos(ang[:, None]) + v * np.sin(ang[:, None])
        p = a + r * dirs
        q = b + r * dirs
        rot1 = lambda x: np.roll(x, -1, axis=0)
        self.quads(
            np.stack((p, rot1(p), rot1(q), q), axis=1),
            col,
            mat,
            np.stack((dirs, rot1(dirs), rot1(dirs), dirs), 1),
        )
        for end, pts, n in [(a, p, -z), (b, q, z)]:
            self.add(
                xyzcolor(
                    np.stack((pts, rot1(pts), np.broadcast_to(end, pts.shape)), axis=1), n, col, mat
                )
            )


boxverts = (
    np.array(
        [
            [-1, -1, -1],
            [1, -1, -1],
            [1, 1, -1],
            [-1, 1, -1],
            [-1, -1, 1],
            [1, -1, 1],
            [1, 1, 1],
            [-1, 1, 1],
        ]
    )[
        np.array(
            [[0, 3, 2, 1], [4, 5, 6, 7], [1, 2, 6, 5], [0, 1, 5, 4], [2, 3, 7, 6], [3, 0, 4, 7]]
        )
    ]
    * 0.5
)


def move(v, m, a):
    b = v.copy()
    b[:, :3] = v[:, :3] @ m.T + a
    b[:, 3:6] = unit(v[:, 3:6] @ m.T)
    return b
