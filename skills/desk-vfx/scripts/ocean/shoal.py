import numpy as np
from .model import unit, xyz, meshgrid, ease, world
from .spray import grid


class Fish:
    def __init__(self):
        rng = np.random.default_rng(18)
        # Two schools and one small amber koi.
        self.n = 83
        self.speed = rng.uniform(0.86, 1.17, self.n)
        self.phase = rng.uniform(0, 6.28, self.n)
        self.shift = rng.normal(0, 1, (self.n, 3))
        self.sz = rng.uniform(16.0, 31.0, self.n)
        self.sz[-1] = 121
        self.batches = np.arange(self.n) % 2
        st = []
        ii = []

        def patch(p, k):
            ii.append(grid(*p.shape[:2]) + sum(len(q) for q in st))
            n = unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1)))
            st.append(
                np.column_stack(
                    (
                        p.reshape(-1, 3),
                        n.reshape(-1, 3),
                        p[:, :, 0].ravel(),
                        p[:, :, 1].ravel(),
                        np.full(p.shape[0] * p.shape[1], k),
                        p[:, :, 2].ravel(),
                    )
                )
            )

        s, t = meshgrid(np.linspace(0, 0.808, 16), np.linspace(0, np.pi * 2, 11))
        w = 0.127 * np.sin(np.pi * (s / 0.838) ** 0.72) ** 0.72
        patch(xyz(s, w * np.sin(t) * 0.675, w * np.cos(t)), 7)
        s, t = meshgrid(np.linspace(0, 1, 5), np.linspace(-1, 1, 5))
        patch(
            xyz(0.75 + s * (0.151 + 0.112 * t * t), 0.01 * (1.0 - t * t), t * (0.026 + s * 0.146)),
            8,
        )
        for side in [-1, 1]:
            patch(
                xyz(
                    0.32 + s * 0.23 + 0.08 * t * s,
                    0.047 * side + side * s * 0.122,
                    -0.04 + s * t * 0.047,
                ),
                8,
            )
            patch(
                xyz(0.16 + 0.038 * t, side * (0.063 + 0.02 * np.sin(s * np.pi)), (s - 0.2) * 0.052),
                9,
            )
        self.base = np.vstack(st)
        self.idx = (np.concatenate(ii) + np.arange(self.n)[:, None] * len(self.base)).astype(
            "uint32"
        )

    def centers(self, t):
        n = self.n
        x, y, z = self.shift.T
        g = self.batches
        a = self.phase
        sc = ease((t - 4.25 + 0.17 * np.sin(a)) / 0.92)
        fly = ease((t - 8.42 + 0.15 * x) / 1.06)
        s = t + 0.23 * x
        first = np.where(y < 0, -1.0, 1.0)
        u = np.where(
            g == 0,
            -295 + (s - 1.97) * 155 + 46 * np.sin(a + s * 2.14) - sc * 119,
            446 - (s - 5.33) * 167 + x * 19 + 21 * np.cos(a + s * 1.39) + fly * 135,
        )
        v = np.where(
            g == 0,
            80 * np.sin((s - 2.1) * 1.85) + y * 28 + sc * (first * 199 - 42.0),
            127 * np.sin(s * 2.54 + 1.24) + y * 24 + fly * first * 302,
        )
        v += 11 * np.sin(a + s * 3.01)
        d = np.minimum(-21.0, -68.0 + z * 24.0 + 18.0 * np.sin(s * 1.62 + a))
        d -= np.where(g == 0, 415 * ease((t - 5.34) / 1.15), 540 * (1 - ease((t - 5.86) / 0.71)))
        u[-1] = -131.0 + (t - 13.49) * 168.0
        v[-1] = -11.0 + np.sin((t - 13.66) * 4.11) * 53.0
        d[-1] = -19.0 - 240 * (1.0 - ease((t - 13.32) / 0.71))
        return world(u, v, d)

    def pose(self, t):
        if t < 1.72 or 9.83 < t < 13.29:
            return None
        c = self.centers(t)
        v = self.centers(t + 0.033) - self.centers(t - 0.033)
        v[:, 2] = np.clip(v[:, 2], -1.0, 1.0)
        X = -unit(v)
        Y = unit(np.cross([0.0, 0.0, 1.0], X))
        Z = np.cross(X, Y)
        f = np.stack([X, Y, Z], axis=1)
        m = np.broadcast_to(self.base, (self.n, len(self.base), 10)).copy()
        m[-1, :, 8] += 3
        m[:, :, 0] -= 0.33
        wave = self.phase[:, None] + self.speed[:, None] * t * 16.0 - m[:, :, 0] * 6.4
        m[:, :, 1] += np.sin(wave) * 0.179 * ease((m[:, :, 0] + 0.195) / 0.91)
        m[:, :, :3] = np.matmul(m[:, :, :3], f) * self.sz[:, None, None] + c[:, None, :]
        m[:, :, 3:6] = np.matmul(m[:, :, 3:6], f)
        return m.reshape(-1, 10)
