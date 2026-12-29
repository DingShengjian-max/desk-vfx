from .layout import *
from . import vehicles
from .downtown import cyan, pink, ice, gold, red


def path(points):
    a = np.asarray(points)
    return CubicSpline(a[:, 0], a[:, 1:], axis=0)


plane = path(
    [
        (11.83, -810, 188, 134),
        (12.52, -435, 37, 199),
        (13.11, -219, -137, 283),
        (13.62, -122, -266, 433),
        (13.92, -42, -376, 560),
        (14.12, 144, -550, 698),
        (14.48, 612, -905, 955),
    ]
)
taxiX = keys(
    [
        (13.8, 430),
        (14.31, 176),
        (14.75, 44),
        (15.41, -60),
        (16.34, -71),
        (17.54, -56),
        (18.13, -19),
        (19.29, 145),
        (19.55, 156),
        (20, 156),
    ]
)
taxiY = keys(
    [
        (13.8, -17),
        (14.2, -57),
        (14.75, -144),
        (15.45, -237),
        (16.43, -255),
        (17.39, -255),
        (18.14, -246),
        (19.28, -166),
        (19.55, -154),
        (20, -154),
    ]
)
taxiZ = keys(
    [
        (13.8, 194),
        (14.43, 215),
        (14.96, 176),
        (15.65, 102),
        (16.34, 56),
        (17.25, 32),
        (17.75, 20),
        (18.14, 0.0),
        (18.23, 3.0),
        (18.34, 0.0),
        (20.0, 0.0),
    ]
)
angle = keys(
    [
        (13.8, -2.76),
        (14.5, -2.79),
        (15.27, -2.15),
        (16.1, -1.03),
        (16.93, -0.31),
        (17.66, 0.009),
        (18.8, 0.51),
        (19.24, 0.31),
        (19.51, -0.089),
        (20, -0.025),
    ]
)


def cabpos(t):
    return vec(taxiX(t), taxiY(t), taxiZ(t))


def hero(t, pieces):
    if 11.92 < t < 14.35:
        p = plane(t)
        d = unit(plane(t, 1))
        m = (
            rot(math.atan2(d[1], d[0]))
            @ pitch(-0.44 * math.asin(d[2]) - 0.06)
            @ roll(0.12 - 0.61 * sm(13.13, 13.81, t) + 0.47 * sm(13.94, 14.24, t))
        )
        pieces.append(move(vehicles.jet(), m * 218.0, p))
    if t > 13.91:
        size = 45.0 + 65.0 * sm(14.31, 17.92, t)
        p = cabpos(t)
        m = (
            rot(float(angle(t)))
            @ pitch(
                0.107 * sin(t * 4.43) * sm(17.91, 16.24, t)
                + 0.056 * sin(36.0 * t) * sm(19.73, 19.33, t) * sm(19.03, 19.32, t)
            )
            @ roll(0.27 * sin(t * 2.6) * sm(17.95, 15.39, t))
        )
        pieces.append(move(vehicles.cab(), m * size, p))


class Traffic:
    def __init__(self):
        rng = np.random.default_rng(48)
        self.flow = rng.uniform(size=(56, 7))
        self.ships = []
        for i in range(4):
            b = Parts()
            b.box(
                [0, 0, 0],
                [12.5, 5.1, 2.75],
                [(0.2, 0.24, 0.3), (0.62, 0.35, 0.12), (0.71, 0.71, 0.81), (0.57, 0.14, 0.19)][i],
                1,
            )
            b.box([0.2, 0, 1.52], [6.6, 4.0, 1.48], [0.084, 0.20, 0.26], 3)
            for s in [-1.0, 1.0]:
                b.box([6.28, s * 1.52, 0], [0.46, 1.26, 0.88], ice, 4)
                b.box([-6.41, s * 1.5, 0], [0.56, 1.35, 0.91], red if i % 2 else cyan, 4)
            self.ships.append(b.mesh())

    def traffic(self, t):
        parts = []
        hero(t, parts)
        if 5.0 < t < 16.01:
            for j, (a, b, c, d, e, f, g) in enumerate(self.flow):
                strength = sm(5.06, 7.9, t) * sm(15.97, 14.62, t)
                theta = 2.0 * pi * a + t * (0.4 + b * 1.1) * (-1.0 if j % 3 else 1.0)
                radius = 231.0 + 92.0 * c
                depth = radius * 0.736
                height = 22.0 + 184.0 * e + 8.2 * sin(theta * 2.1 + d * 6.0)

                def pt(q):
                    return vec(
                        -44.0 + radius * np.cos(q),
                        0.2 + depth * np.sin(q),
                        height + 8.0 * np.sin(q * 2.0),
                    )

                p = pt(theta)
                v = pt(theta + (0.016 if j % 3 == 0 else -0.016)) - p
                if j % 4 == 1:
                    phase = (t * (0.16 + d * 0.12) + a) % 1.0
                    p = vec(
                        -430 + 881.0 * phase,
                        -179.0 - 61.0 * b,
                        57.0 + 128 * e + 23.0 * sin(6.28 * phase),
                    )
                    v = vec(1.0, 0.0, 0.16 * cos(6.28 * phase))
                    strength *= sm(0.0, 0.14, phase) * sm(1.0, 0.86, phase)
                if strength < 0.02:
                    continue
                size = (0.56 + 1.04 * g) * strength
                m = rot(math.atan2(v[1], v[0])) @ roll(0.08 * sin(theta * 2.0) + 0.07)
                parts.append(move(self.ships[j % 4], m * size, p))
                trails = Parts()
                for s in [-1.0, 1.0]:
                    for k in range(3):
                        length = 4.3 + 10.6 * f
                        trails.box(
                            [-6.5 - length * (k + 0.5), s * 1.5, 0.0],
                            [length, 0.53, 0.48],
                            np.array(red if j % 2 else cyan) * (0.74 - 0.206 * k),
                            4,
                        )
                parts.append(move(trails.mesh(), m * size, p))
        return np.vstack(parts) if len(parts) else np.empty((0, 10), "f")
