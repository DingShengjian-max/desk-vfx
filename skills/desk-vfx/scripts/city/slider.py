"""Cast brass slider with a folding, perforated pull. Coordinates in desk units.

The single pivot is parallel to +Y through hinge. The free end is +X at rest.
Use a negative rotation to lift it, or fold through to -pi to tow in reverse.
Each mesh is a triangle list of position, unit normal, display RGB, material.
"""

import numpy as np
from functools import lru_cache

hinge = np.array([-6.0, 0.0, 18.8])
BRASS = (0.90, 0.675, 0.355)
GOLD = (0.978, 0.782, 0.472)
POLISH = (1.0, 0.859, 0.595)
EDGE = (0.837, 0.546, 0.212)
OXIDE = (0.42, 0.25, 0.119)
DARK = (0.184, 0.118, 0.078)
STEEL = (0.71, 0.754, 0.782)
CHROME = (0.918, 0.92, 0.914)
SLATE = (0.299, 0.30, 0.312)
I = np.eye(3)
X, Y, Z = I


def unit(u):
    return u / np.maximum(np.linalg.norm(u, axis=-1, keepdims=True), 1.0e-12)


def _rounded(vertices, sub=5):
    """Corners described by control point and distance along the two tangents."""
    v = np.array(vertices, float)
    p = v[:, :2]
    dist = np.linalg.norm(np.roll(p, 1, axis=0) - p, axis=1, keepdims=True)
    radius = np.minimum(v[:, 2, None], 0.48 * np.minimum(dist, np.roll(dist, -1, axis=0)))
    a = p + unit(np.roll(p, 1, axis=0) - p) * radius
    c = p + unit(np.roll(p, -1, axis=0) - p) * radius
    t = np.linspace(0, 1, sub + 1)[:, None]
    out = []
    for i, r in enumerate(radius[:, 0]):
        if r <= 0:
            out.append(p[i : i + 1])
        else:
            out.append(a[i] * (1.0 - t) ** 2 + 2 * t * (1 - t) * p[i] + c[i] * t**2)
    return np.vstack(out)


def _mirrored(half, sub=5):
    """CCW outline, consisting of the lower half and its reflection."""
    return _rounded(half + [(x, -y, r) for x, y, r in reversed(half[1:-1])], sub)


def _turn(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def _stamp(p):
    # Triangulate the planar lands between the edge sweeps. The solid is
    # symmetric about the local X axis, so a hole is just a bite from a half.
    k = list(range(len(p)))
    out = []
    if _turn(p, np.roll(p, -1, axis=0)).sum() < 0:
        k.reverse()
    while len(k) >= 3:
        q = p[k]
        area = _turn(q - np.roll(q, 1, axis=0), np.roll(q, -1, axis=0) - q)
        free = np.where(abs(area) < 1e-8)[0]
        if len(free):
            k.pop(free[0])
            continue
        for i in np.argsort(-area):
            if area[i] < 0:
                raise ValueError("Profile " + str(q))
            tri = [k[i - 1], k[i], k[(i + 1) % len(k)]]
            a, b, c = p[tri]
            in_face = (
                (_turn(b - a, q - a) >= -1.0e-8)
                & (_turn(c - b, q - b) >= -1.0e-8)
                & (_turn(a - c, q - c) >= -1.0e-8)
            )
            if in_face.sum() == 3:
                out.append(tri)
                k.pop(i)
                break
        else:
            raise ValueError("Overlapping profile")
    return np.int32(out)


def _offset(p):
    d = unit(np.roll(p, -1, axis=0) - p)
    edge = np.stack([d[:, 1], -d[:, 0]], 1)
    prev = np.roll(edge, 1, axis=0)
    return (edge + prev) / (1.0 + (edge * prev).sum(1)[:, None])


class Builder:
    def __init__(self):
        self.parts = []

    def faces(self, v, n, c, m=2):
        p = np.array(v, dtype=float).reshape(-1, 3, 3)
        u = np.broadcast_to(np.asarray(n).reshape(-1, 3, 3) if np.size(n) > 3 else n, p.shape)
        cross = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        rev = np.sum(cross * u.mean(1), axis=1) < 0
        target = np.where(rev[:, None, None], p[:, ::-1], p)
        normals = np.where(rev[:, None, None], u[:, ::-1], u)
        emit = np.empty((len(p), 3, 10))
        emit[:, :, :3] = target
        emit[:, :, 3:6] = normals
        emit[:, :, 6:9] = c
        emit[:, :, 9] = m
        self.parts.append(emit[np.linalg.norm(cross, axis=1) > 1e-7].reshape(-1, 10))

    def band(self, a, b, na, nb, c, m=2):
        def tris(a, b):
            a1 = np.roll(a, -1, axis=0)
            b1 = np.roll(b, -1, axis=0)
            return np.stack([a, b, b1, a, b1, a1], 1)

        self.faces(tris(a, b), tris(na, nb), c, m)

    def plate(
        self,
        loop,
        zmin,
        zmax,
        b,
        c,
        inner=None,
        origin=None,
        axes=I,
        flank=EDGE,
        shine=POLISH,
        base=OXIDE,
    ):
        origin = np.zeros(3) if origin is None else np.asarray(origin)
        height = zmax - zmin
        b = min(0.485 * height, b)
        # A fillet cannot extend beyond the local radius of the rim.
        for boundary in [loop] if inner is None else [loop, inner]:
            delta = boundary - np.roll(boundary, 1, axis=0)
            gradient = _offset(boundary)
            rates = gradient - np.roll(gradient, 1, axis=0)
            slope = np.sum(unit(delta) * rates, axis=1)
            b = min(b, 0.94 * (np.linalg.norm(delta, axis=1) / np.maximum(slope, 1e-7)).min())
        # Rounded casting with a broad top shoulder, a machined edge stripe
        # and a darkened underside. Inward-facing hole walls share this sweep.
        profile = [
            (b, zmin, -90, base),
            (0.33 * b, zmin + 0.19 * b, -48, flank),
            (0.0, zmin + 0.78 * b, 0, flank),
            (0.0, zmax - b, 0, flank),
            (0.116 * b, zmax - 0.536 * b, 29, shine),
            (0.50 * b, zmax - 0.131 * b, 60, shine),
            (b, zmax, 90, c),
        ]
        outs = [loop] if inner is None else [loop, inner[::-1]]
        for j, ring in enumerate(outs):
            off = _offset(ring)
            for i, (inset, z, a, col) in enumerate(profile):
                uv = ring - inset * off
                p = origin + np.column_stack([uv, np.full(len(ring), z)]) @ axes
                slope = np.deg2rad(a)
                n = (
                    np.column_stack([unit(off) * np.cos(slope), np.full(len(ring), np.sin(slope))])
                    @ axes
                )
                if i:
                    self.band(last, p, nlast, n, col if not j or i > 3 else base)
                last, nlast = p, n
        land = loop - b * _offset(loop)
        if inner is not None:
            cut = inner + b * _offset(inner)
            land = np.vstack((land[: len(land) // 2 + 1], cut[len(cut) // 2 :: -1]))
        for side in [1] if inner is None else [1, -1]:
            uv = land * [1, side]
            triangles = _stamp(uv)
            for z, col, sign in [(zmax, c, 1), (zmin, flank, -1)]:
                points = origin + np.column_stack([uv, np.full(len(uv), z)]) @ axes
                self.faces(points[triangles], sign * axes[2], col)

    def spool(self, center, length, r, b, c, axis=Y, n=28, edge=POLISH, face=None):
        axis = unit(np.asarray(axis))
        tangent = X if abs(axis[0]) < 0.8 else Y
        d = unit(np.cross(axis, tangent))
        theta = np.arange(n) * 2.0 * np.pi / n
        rim = np.cos(theta[:, None]) * d + np.sin(theta[:, None]) * np.cross(axis, d)
        half = length / 2.0
        w = min(b, 0.9 * half, r * 0.72)
        for i, (dr, h, a, col) in enumerate(
            [
                (w, -half, -90, edge),
                (0.25 * w, -half + 0.25 * w, -45, edge),
                (0.0, -half + w, 0, edge),
                (0.0, half - w, 0, c),
                (0.25 * w, half - 0.25 * w, 45, edge),
                (w, half, 90, edge),
            ]
        ):
            p = np.asarray(center) + h * axis + (r - dr) * rim
            ang = np.deg2rad(a)
            uv = np.cos(ang) * rim + np.sin(ang) * axis
            if i:
                self.band(prev, p, nprev, uv, col)
            if i == 0 or i == 5:
                mid = np.broadcast_to(np.asarray(center) + h * axis, p.shape)
                self.faces(
                    np.stack([mid, p, np.roll(p, 1, axis=0)], 1), axis * np.sign(h), face or c
                )
            prev, nprev = p, uv

    def mesh(self):
        return np.ascontiguousarray(np.vstack(self.parts), np.float32)


def _rect(x, y, w, h, k, sub=4):
    return _rounded(
        [
            (x - w / 2, y - h / 2, k),
            (x + w / 2, y - h / 2, k),
            (x + w / 2, y + h / 2, k),
            (x - w / 2, y + h / 2, k),
        ],
        sub,
    )


@lru_cache(maxsize=1)
def base():
    b = Builder()
    # Wide bell mouth for the two tapes on the left; crimp throat on the right.
    shape = _mirrored(
        [
            (-21.0, 0.0, 0.0),
            (-27.0, -10.0, 4.0),
            (-27.0, -20.8, 4.6),
            (-21.0, -24.0, 2.4),
            (-11.0, -24.0, 4.6),
            (7.0, -17.4, 6.8),
            (25.0, -17.4, 3.6),
            (27.0, -15.0, 1.35),
            (27.0, 0.0, 0.0),
        ],
        4,
    )
    b.plate(shape * 0.989, 4.80, 7.70, 0.92, OXIDE, flank=DARK, shine=BRASS, base=DARK)
    b.plate(shape, 6.35, 10.72, 1.85, BRASS, flank=EDGE)
    # Wraparound lips and narrow dark grooves milled just inside the outer rail.
    lip = _rounded(
        [
            (-25.0, -22.0, 1.6),
            (-20.0, -23.7, 1.7),
            (-11.0, -23.7, 3.2),
            (7.0, -17.2, 6.0),
            (25.0, -17.2, 1.43),
            (25.0, -14.1, 1.43),
            (6.0, -14.1, 6.0),
            (-12.0, -20.5, 3.35),
            (-24.0, -20.5, 0.58),
        ],
        3,
    )
    groove = _rounded(
        [
            (-22.0, -19.75, 0.48),
            (-11.0, -19.75, 2.2),
            (7.1, -13.6, 4.2),
            (22.0, -13.6, 0.42),
            (22.0, -12.5, 0.42),
            (7.0, -12.5, 3.5),
            (-11.4, -18.68, 2.2),
            (-22.0, -18.68, 0.4),
        ],
        3,
    )
    for s in (-1, 1):
        b.plate(lip[::s] * [1, s], 0.6, 6.83, 1.0, EDGE, flank=BRASS)
        b.plate(groove[::s] * [1, s], 10.59, 10.91, 0.12, OXIDE, flank=EDGE)
    # Sloped, raised spine and a small polished steel saddle plate.
    spine = _mirrored(
        [
            (-18.0, 0.0, 0.0),
            (-18.0, -8.0, 3.8),
            (-9.0, -10.4, 3.3),
            (19.0, -8.8, 4.35),
            (22.0, 0.0, 0.0),
        ]
    )
    b.plate(spine, 10.3, 11.74, 0.69, EDGE, shine=GOLD)
    b.plate(spine * [0.944, 0.904], 11.43, 12.49, 0.49, GOLD)
    b.plate(_rect(13.1, 0.0, 10.6, 9.2, 3.9), 12.4, 12.81, 0.19, SLATE, shine=STEEL)
    b.plate(_rect(13.1, 0.0, 9.7, 8.3, 3.4), 12.7, 13.05, 0.15, STEEL, shine=CHROME)
    for y in (-1.78, 0.0, 1.78):
        b.plate(_rect(13.1, y, 5.4, 0.78, 0.35, 2), 13.02, 13.18, 0.066, SLATE, shine=CHROME)
    # Support fillet, barrel, and stainless pivot. The tab shoulders fit
    # between the thrust washers at either end of the barrel.
    arch = _rounded(
        [
            (-10.0, -6.52, 0.76),
            (11.0, -6.52, 0.9),
            (6.3, -3.2, 1.5),
            (4.2, 1.2, 1.64),
            (-4.7, 1.45, 1.55),
            (-6.42, -3.0, 1.74),
        ],
        4,
    )
    b.plate(arch, -4.74, 4.74, 0.89, BRASS, origin=hinge, axes=np.stack([X, Z, -Y]))
    b.spool(hinge, 9.93, 5.25, 0.66, BRASS, edge=POLISH)
    b.spool(hinge, 23.98, 2.38, 0.5, STEEL, edge=CHROME)
    for s in (-1, 1):
        b.spool(hinge + Y * s * 5.31, 0.7, 4.73, 0.25, DARK, n=22, edge=GOLD)
        b.spool(hinge + Y * s * 11.13, 1.38, 4.13, 0.52, STEEL, n=22, edge=CHROME)
        b.spool(hinge + Y * s * 11.88, 0.65, 2.92, 0.3, BRASS, n=22, edge=POLISH)
        b.spool(hinge + Y * s * 12.24, 0.36, 1.51, 0.14, SLATE, n=18, edge=STEEL)
    return b.mesh()


@lru_cache(maxsize=1)
def pull():
    b = Builder()
    paddle = _mirrored(
        [
            (15.9, 0.0, 0.0),
            (15.9, -5.94, 2.4),
            (0.05, -5.94, 1.5),
            (0.05, -10.55, 1.62),
            (20.0, -10.18, 7.0),
            (65.0, -15.82, 4.1),
            (74.0, -15.82, 4.05),
            (74.0, 0.0, 0.0),
        ]
    )
    window = _mirrored(
        [(23.0, 0.0, 0.0), (23.0, -4.65, 3.98), (65.11, -9.48, 4.34), (65.11, 0.0, 0.0)], 7
    )
    b.plate(
        paddle,
        -2.57,
        2.57,
        1.46,
        GOLD,
        inner=window,
        origin=hinge,
        flank=BRASS,
        shine=POLISH,
        base=OXIDE,
    )
    for s in (-1, 1):
        b.spool(hinge + Y * s * 8.10, 4.64, 4.56, 0.57, BRASS, n=28, edge=POLISH)
        b.spool(hinge + Y * s * 8.10, 1.22, 4.62, 0.19, EDGE, n=28, edge=GOLD)
    # Milled finger purchase and shallow pressed lines on the end bridge.
    for side in (-1, 1):
        axes = np.stack((X, side * Y, side * Z))
        for x in (67.95, 69.69, 71.43):
            b.plate(
                _rect(x, 0.0, 0.97, 20.25, 0.44, 3),
                2.47,
                2.98,
                0.23,
                BRASS,
                origin=hinge,
                axes=axes,
                flank=OXIDE,
                shine=POLISH,
            )
        for s in (-1, 1):
            line = _rounded(
                [
                    (24.0, -8.52, 0.3),
                    (62.0, -13.15, 0.33),
                    (62.0, -12.30, 0.33),
                    (24.0, -7.68, 0.3),
                ],
                3,
            )
            b.plate(
                line[::s] * [1, s],
                2.51,
                2.76,
                0.115,
                EDGE,
                origin=hinge,
                axes=axes,
                flank=OXIDE,
                shine=GOLD,
            )
    return b.mesh()
