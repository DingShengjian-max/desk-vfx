import numpy as np
from .model import world, ease, xyz, Whale, unit
from scipy.interpolate import PchipInterpolator

clock = PchipInterpolator(
    [8.6, 9.6, 9.9, 10.2, 10.62, 11.2, 11.53, 11.94, 12.3, 13.22, 15.0],
    [-1.0, 0.0, 0.247, 0.441, 0.613, 0.79, 0.91, 1.185, 1.51, 2.47, 4.25],
)


def grid(row, col):
    a = np.arange(row * col).reshape(row, col)[:-1, :-1].reshape(-1, 1)
    return (a + np.array([0, 1, col, col, 1, col + 1])).reshape(-1)


def spurts(angle, seed):
    h = angle + seed * 0.19
    return (
        0.57
        + 0.21 * np.sin(h * 5 + seed)
        + 0.12 * np.sin(9 * h + 1.73)
        + 0.115 * np.cos(h * 17)
        + 0.073 * np.sin(37 * h + seed * 0.3)
        + 0.056 * np.sin(h * 63)
    ).clip(0.1, 1.1)


events = [
    (0.0, 14.0, 21.0, 38.0, 0.88, 1),
    (0.208, 67.0, 20.0, 58.0, 1.0, 2),
    (0.442, 153.0, 29.0, 27.0, 0.8, 3),
    (1.171, -197.0, -19.0, 38.0, 1.02, 4),
    (1.36, -131.0, -26.0, 49.0, 1.16, 5),
    (1.61, -66.0, -16.0, 41.0, 0.83, 6),
]


def curtain(evt, t, n=361, m=26):
    start, x, y, r, scale, index = evt
    age = t - start
    if age < 0 or age > 1.06:
        return None
    f, a = np.meshgrid(np.linspace(0, 1, m), np.linspace(0, 2 * np.pi, n), indexing="ij")
    pulse = spurts(a, index)
    h = np.maximum(0.0, (495 * age - 533 * age * age)) * scale
    lift = h * pulse * f * 1.42
    twist = (
        0.082 * np.sin(4 * a + 2 * age + index)
        + f * 0.12 * np.sin(a * 7 + f + index)
        + 0.006 * np.sin(a * 43 + f * 7)
    )
    radius = r + age * 114.0 + f * (10.0 + 72.0 * age) * (1.0 + 0.3 * np.sin(a * 6 + index))
    radius += (
        np.sin(3 * a + age) * 12.0 + 5 * np.cos(13 * a + f * 3.4) + 1.7 * np.sin(38 * a + f * 8.0)
    )
    radius -= h * 0.12 * np.sin(3.5 * f)
    P = world(x + radius * np.cos(a + twist), y + radius * np.sin(a + twist), lift - 1.8)
    normal = unit(np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)))
    data = xyz(a / (2 * np.pi), f, f * 0 + age)
    return np.concatenate((P, normal, data), axis=-1)


class Drops:
    def __init__(self, whale):
        rng = np.random.default_rng(398)
        attrs = []
        for event in events:
            start, x, y, r, scale, index = event
            # Coherent jets break into beads of spray and fine spindrift.
            for count, mode in [(1280, 0), (4900, 1), (250, 2), (480, 3)]:

                def U(lo=0.0, hi=1.0):
                    return rng.uniform(lo, hi, count)

                def N():
                    return rng.normal(0.0, 1.0, count)

                if mode == 1:
                    a = np.repeat(rng.uniform(0, 6.28, 245), 20) + 0.03 * N()
                    correlated = np.repeat(rng.uniform(0.35, 1.14, 245), 20)
                    radvel = 92.0 + np.repeat(rng.uniform(0, 295, 245), 20) + N() * 25
                else:
                    a = U(0, 6.283)
                    correlated = U(0.53, 1.25)
                    radvel = U(130, 435)
                shape = spurts(a, index)
                velZ = (322 + shape * 440.0) * correlated * scale**0.48 + N() * 41
                s = start + U(-0.027, 0.174)
                velZ = velZ.clip(55, 970)
                if mode == 3:
                    velZ *= 0.75
                    radvel *= 1.55
                if mode == 2:
                    velZ *= 0.72
                    radvel *= 0.76
                radius = r + 8 * N()
                A = world(x + radius * np.cos(a), y + radius * np.sin(a), U(-3, 9))
                V = world(np.cos(a) * radvel, np.sin(a) * radvel, velZ) - world(0, 0)
                sizes = [
                    0.84 + 4.0 * U() ** 3,
                    0.53 + 1.42 * U() ** 2,
                    13 + U() * 50,
                    1.33 + 7.3 * U() ** 5,
                ][mode]
                attrs.append(np.column_stack([A, V, s, sizes, s * 0 + mode, U()]))
        # Sample the actual animated skin for water peeling off the flukes, jaw and flippers.
        emit = np.arange(9.75, 12.46, 0.064)
        for t in emit:
            pose = whale.pose(t)
            surface = (pose[:, 2] > 29) & (pose[:, 8] < 3.0)
            if not surface.any():
                continue
            take = rng.choice(np.nonzero(surface)[0], size=78)
            A = pose[take, :3]
            N = pose[take, 3:6]
            V = (
                N * rng.uniform(5, 68, (len(A), 1))
                + np.array([-24.0, 15.0, -22.0])
                + rng.normal(0, 21, A.shape)
            )
            td = clock(t) + rng.uniform(-0.016, 0.016, len(A))
            if t < 10.38:
                V[:, 2] += 118
            size = rng.uniform(0.85, 3.8, len(A))
            attrs.append(np.column_stack([A, V, td, size, td * 0 + 4, rng.random(len(A))]))
        self.data = np.ascontiguousarray(np.vstack(attrs), "f")
        # Sprinkle a few larger beads around the pool, in virtual desk units.
        release = []
        for x, y, w in [
            (382, 91, 8),
            (394, 87, 5),
            (398, 22, 7),
            (141, -273, 4),
            (-177, 251, 6),
            (-322, -179, 8),
            (-321, -184, 4),
            (-395, 38, 5),
        ]:
            goal = world(x, y, 0.35)
            start = rng.uniform(1.30, 1.61)
            dt = rng.uniform(0.95, 1.23)
            release.append(
                (
                    world(-78 + rng.uniform(-32, 42), -11 + rng.uniform(-33, 51), 15.0),
                    goal,
                    start,
                    dt,
                    w,
                )
            )
        self.targets = release

    def geom(self, t):
        T = float(clock(t))
        dt = T - self.data[:, 6]
        use = (dt >= 0) & (dt < 1.98)
        props = self.data[use]
        if len(props) == 0 and t < 12.0:
            return None
        dt = dt[use]
        gravity = 1190.0
        hit = (
            props[:, 5] + np.sqrt(np.maximum(0.0, props[:, 5] ** 2 + 2 * gravity * props[:, 2]))
        ) / gravity
        ground = dt >= hit
        phase = np.minimum(hit, dt)
        V = props[:, 3:6].copy()
        P = props[:, :3] + V * phase[:, None]
        P[:, 2] -= 0.5 * gravity * phase**2
        V[:, 2] -= gravity * phase
        mode = props[:, 8].copy()
        size = props[:, 7].copy()
        uv = P[:, :2] - [-54.0, 44.0]
        u = uv[:, 0] * 0.827 - uv[:, 1] * 0.562
        v = uv[:, 0] * 0.562 + uv[:, 1] * 0.827
        dist = np.sqrt((u / 383) ** 2 + (v / 270) ** 2)
        outside = (u > 328) | (u < -510) | (v < -341) | (v > 394)
        keep = ~ground & (P[:, 2] > 0) & (P[:, 2] < 530)
        resting = (mode == 3) & (dist > 1.09) & ground & ~outside
        keep |= resting
        size[resting] *= 1.5
        mode[resting] = 5
        P[resting, 2] = 1.2
        V[resting, :] = 0
        opacity = np.where(
            resting, ease((hit + 0.86 - dt) / 0.45), ease((hit - dt) / 0.056)
        ) * ease((dt + 0.007) / 0.04)
        opacity *= np.where(mode == 2, 0.09, np.where(mode == 1, 0.55, 0.91))
        opacity *= ease((14.41 - t) / 0.59)
        data = np.column_stack([P, V, size, mode, opacity, props[:, 9]])[keep]
        add = []
        for start, end, t0, span, w in self.targets:
            if T < t0:
                continue
            age = min(span, T - t0)
            pos = start + (end - start) * age / span
            pos[2] += 590 * age * (span - age)
            vel = (end - start) / span
            vel[2] += 590 * (span - 2 * age)
            land = age >= span
            add.append(
                np.r_[
                    pos,
                    np.zeros(3) if land else vel,
                    w if land else w * 0.58,
                    5.0 if land else 4.0,
                    0.9,
                    0.5,
                ]
            )
        return np.vstack([data, add]) if add else data
