from .layout import *


def width(u, runner):
    return (
        220.0
        * ease(-353.0, -238.0, runner)
        * ease(-391.0, -167.0, u)
        * ease(runner - 1.0, runner - 236.0, u)
    )


def presence(t, u):
    return ease(0.14, 0.48, t - (u + 383.0) * 0.00173) * ease(
        18.96, 18.48, t + 0.00037 * (u + 380.0)
    )


def tooth():
    p = np.array(
        [
            [-3.67, 12.4],
            [-3.95, 7.1],
            [-3.45, 4.6],
            [-2.17, 3.8],
            [-2.17, 2.5],
            [-3.0, 1.6],
            [-3.0, -0.87],
            [-1.96, -1.68],
            [1.96, -1.68],
            [3.0, -0.87],
            [3.0, 1.6],
            [2.17, 2.5],
            [2.17, 3.8],
            [3.45, 4.6],
            [3.95, 7.1],
            [3.67, 12.4],
        ]
    )
    # beveled dog-bone teeth
    m = Parts()
    color = [0.889, 0.685, 0.392]
    for j, (scale, z) in enumerate(
        [(0.93, 0.32), (1.0, 1.4), (1.0, 4.11), (0.78, 5.23), (0.54, 5.4)]
    ):
        a = vec(p[:, 0] * scale, 5.4 + (p[:, 1] - 5.4) * (0.4 + 0.6 * scale), z)
        if j:
            m.quads(
                np.stack([b, np.roll(b, -1, axis=0), np.roll(a, -1, axis=0), a], axis=1), color, 2
            )
        b = a
    m.add(
        xyzcolor(
            np.stack([a, np.roll(a, -1, axis=0), np.broadcast_to([0, 5.4, 5.4], a.shape)], 1),
            [0, 0, 1],
            color,
            2,
        )
    )
    return m.mesh()


class Zipper:
    def __init__(self):
        self.tooth = tooth()
        self.U = np.linspace(-396.0, 298.0, 295)
        u, d = np.meshgrid(
            self.U,
            np.array(
                [
                    -69.0,
                    -0.31,
                    0.0,
                    3.0,
                    12.0,
                    16.0,
                    20.0,
                    24.0,
                    27.0,
                    29.0,
                    33.0,
                    37.0,
                    40.0,
                    44.0,
                    49.0,
                    54.0,
                    60.0,
                    66.0,
                    72.0,
                    80.0,
                    92.0,
                    105.0,
                    121.0,
                    139.0,
                    159.0,
                ]
            ),
        )
        a = np.arange(u.size).reshape(u.shape)[:-1, :-1].ravel()
        n = u.shape[1]
        self.indices = (a[:, None] + [0, 1, n, n, 1, n + 1]).ravel()
        self.u = u
        self.d = d
        from . import slider

        self.head = slider.base()
        self.tab = slider.pull()
        self.hinge = np.array(slider.hinge, dtype=float)

    def surface(self, t, runner, side):
        u, d = self.u, self.d
        w = width(u, runner)
        g = presence(t, u)
        raised = ease(0.0, 154.0, w)
        der = (width(u + 0.4, runner) - width(u - 0.4, runner)) / 0.8
        stretch = np.sqrt(1.0 + der**2)
        v = w + np.maximum(0.0, d) * np.clip(
            1.0 + (stretch - 1.0) * ease(109.0, 25.0, d), 1.0, 1.66
        )
        v = np.minimum(v, 336.0 - 0.045 * np.abs(u))
        v = w + (v - w) * np.where(d < 0, 0.0, 1.0)
        rim = self.fold(u, w, t)
        drape = np.exp(-np.maximum(0.0, d) ** 2 / 1298.0)
        waves = (
            raised
            * 6.1
            * np.sin(0.097 * d)
            * np.exp(-np.maximum(d, 0.0) * 0.018)
            * np.sin(u * 0.063 + t * 1.32)
        )
        z = g * (
            np.maximum(rim * drape + waves, 0.0) * ease(103.0, 57.0, d)
            + 0.51 * ease(29.0, 24.0, d)
            + 0.113
        )
        z += np.minimum(0.0, d) * g * ease(0.01, 13.0, w)
        p = vec(u, v * side, z)
        dy, dx = np.gradient(p, axis=(0, 1))
        n = unit(np.cross(dx, dy)) * side
        n[:2] = [0, -side, 0]
        n[2] = n[3]
        # The wood follows the fabric toward its lip. The longitudinal coordinate is continuous.
        v0 = side * (v - w * 0.69 * ease(100.0, 17.0, d))
        q = vec(u, v0, d)
        k = np.concatenate((p, n, q, g[:, :, None]), -1)
        return k.reshape(-1, 10)[self.indices]

    def fold(self, u, w, t):
        return ease(0.0, 156.0, w) * (
            36.0 + 4.6 * np.sin(u * 0.042 + t * 1.14) + 4.2 * np.cos(u * 0.064 - t * 1.42)
        )

    def metal(self, t, runner):
        gear = []
        for s in (-1, 1):
            u = np.arange(-387.0, 289.0, 10.12) + (s + 1) * 2.53
            w = width(u, runner)
            f = presence(t, u)
            e = f > 0.013
            if not np.any(e):
                continue
            u = u[e]
            w = w[e]
            f = f[e]
            P = self.tooth
            du = P[None, :, 0] * f[:, None]
            dv = P[None, :, 1] * f[:, None]
            deriv = (width(u + 0.1, runner) - width(u - 0.1, runner)) / 0.2
            normal = 1.0 / np.sqrt(1.0 + deriv**2)
            h = (deriv * normal)[:, None]
            X = u[:, None] + du - h * dv
            Y = s * (w[:, None] + dv * normal[:, None] + du * deriv[:, None])
            Z = self.fold(u, w, t)[:, None] + (P[None, :, 2] + 0.64) * f[:, None]
            new = np.broadcast_to(P, (*X.shape, 10)).copy()
            new[:, :, :3] = vec(X, Y, Z)
            new[:, :, 3] = normal[:, None] * P[:, 3] - h * P[:, 4]
            new[:, :, 4] = s * (h * P[:, 3] + normal[:, None] * P[:, 4])
            gear.append(new.reshape(-1, 10))
        k = sm(0.15, 0.64, t) * sm(18.92, 18.33, t)
        if k > 0.003:
            anchor = np.array([runner, 0.0, 0.95 + 10.0 * sin(3.14 * sm(0.17, 0.57, t))])
            front = sm(1.07, 1.95, t) * sm(5.89, 5.16, t)
            back = sm(15.76, 16.38, t)
            shake = sm(1.89, 2.12, t) * sm(5.17, 4.89, t) + sm(16.28, 16.54, t) * sm(
                18.19, 17.96, t
            )
            m = rot(0.012 * shake * sin(41.0 * t)) * k * 1.13
            phi = (
                0.112
                + front * 0.87
                + back * (2.22 + 0.46 * sm(18.14, 18.4, t))
                + 0.061 * shake * sin(22.0 * t)
                + 0.126 * front * cos(5.0 * t)
            )
            r = pitch(-phi)
            gear += [
                move(self.head, m, anchor),
                move(self.tab, m @ r, anchor + m @ (self.hinge - r @ self.hinge)),
            ]
        return np.vstack(gear) if gear else np.empty((0, 10), "f")

    def build(self, t):
        x = float(travel(t))
        if not 0.14 < t < 18.96:
            return np.empty((0, 10), "f"), np.empty((0, 10), "f")
        return np.vstack([self.surface(t, x, s) for s in [-1, 1]]), self.metal(t, x)
