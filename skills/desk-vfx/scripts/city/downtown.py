from .layout import *
from PIL import Image, ImageFont, ImageDraw
from pathlib import Path
from functools import lru_cache

cyan = (0.12, 1.65, 2.24)
cobalt = (0.28, 0.69, 2.3)
ice = (1.37, 1.76, 1.82)
gold = (2.44, 1.24, 0.38)
red = (2.16, 0.21, 0.11)
lilac = (1.36, 0.41, 2.14)
pink = (2.26, 0.15, 0.68)
shade = (0.08, 0.115, 0.173)
steel = (0.24, 0.32, 0.405)
roof = (0.182, 0.239, 0.313)
copper = (0.46, 0.297, 0.184)
black = (0.073, 0.082, 0.131)


@lru_cache
def _label_font(size, style):
    families = {
        "cjk": [
            "msyhbd.ttc",
            "msyh.ttc",
            "NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        ],
        "latin": ["arialbd.ttf", "DejaVuSans-Bold.ttf"],
    }
    for family in families[style]:
        try:
            return ImageFont.truetype(family, size)
        except OSError:
            continue
    if style == "latin":
        return ImageFont.load_default(size)
    return None


def signs():
    im = Image.new("L", (1024, 1024))
    d = ImageDraw.Draw(im)

    def txt(x, y, v, sz, font="msyhbd.ttc", fill=255):
        cjk = font == "msyhbd.ttc"
        font = _label_font(sz, "cjk" if cjk else "latin")
        if font is None:
            # An all-latin skyline when no CJK font is installed.
            v = {
                "云": "C",
                "港": "P",
                "星": "O",
                "际": "R",
                "霓": "N",
                "虹": "E",
                "未": "F",
                "来": "U",
                "航站楼": "T1",
                "新 城": "NC",
                "时 空": "A2",
                "天 际": "SKY",
            }.get(v, "+")
            font = _label_font(sz, "latin")
        if v == "↗":
            d.line((x - 18, y + 16, x + 18, y - 20, x - 8, y - 20), fill=fill, width=7)
            d.line((x + 18, y - 20, x + 18, y + 5), fill=fill, width=7)
            return
        d.text((x, y), v, font=font, anchor="mm", fill=fill)

    for i, (s, cap) in enumerate(
        [("云 港", "CLOUD  PORT"), ("星 际", "ORBITAL"), ("霓 虹", "NEON"), ("未 来", "FUTURE")]
    ):
        x = 128 + i * 256
        d.rounded_rectangle((x - 106, 10, x + 106, 501), radius=17, outline=190, width=4)
        txt(x, 132, s[0], 177)
        txt(x, 334, s[2], 177)
        txt(x, 460, cap, 25, "arialbd.ttf")
    for i, (v, c) in enumerate(
        [
            ("航站楼", "TERMINAL  01"),
            ("新 城", "NOVA  CITY"),
            ("时 空", "AEROLINK"),
            ("天 际", "SKYLINE"),
        ]
    ):
        x = 128 + i * 256
        txt(x, 649, v, 73)
        txt(x, 745, c, 28, "arialbd.ttf", 197)
        d.line([(x - 105, 796), (x + 105, 796)], fill=223, width=4)
        for j in range(10):
            d.line([(x - 90 + 20 * j, 850), (x - 76 + 20 * j, 818)], fill=190, width=8)
        txt(x, 916, "↗", 66, "arial.ttf", 200)
    return np.array(im)


class City(Parts):
    def __init__(self):
        super().__init__()
        self.rng = np.random.default_rng(93152)
        self.rise = (4.0, 2.0, 360.0, 0.0)
        self.build()

    def add(self, a):
        self.all.append(
            np.column_stack((a, np.zeros((len(a), 2)), np.broadcast_to(self.rise, (len(a), 4))))
        )

    def wall(self, verts, uv, col, kind):
        v = np.array(verts)
        n = unit(np.cross(v[1] - v[0], v[2] - v[0]))
        ix = [0, 1, 2, 0, 2, 3]
        a = xyzcolor(v[ix], n, col, kind)
        self.all.append(np.column_stack((a, np.array(uv)[ix], np.broadcast_to(self.rise, (6, 4)))))

    def beam(self, p, q, w, h, col, kind=0):
        a = np.array(p, float)
        b = np.array(q, float)
        d = b - a
        xy = np.hypot(*d[:2])
        l = np.linalg.norm(d)
        self.box(
            (a + b) * 0.5,
            [l + 0.045, w, h],
            col,
            kind,
            rot(math.atan2(d[1], d[0])) @ pitch(-math.atan2(d[2], xy)),
        )

    def display(self, x, y, z, w, h, index, color, side=0):
        f = np.array([x, y, z])
        u = np.array([1, 0, 0] if side == 0 else [0, 1, 0])
        n = np.array([0, -1, 0] if side == 0 else [1, 0, 0])
        self.box(f, [w + 1.1, 1.4, h + 1.2] if not side else [1.4, w + 1.1, h + 1.2], black, 0)
        p = f + 0.77 * n
        v = vec(0, 0, h / 2)
        self.wall(
            [p - u * w * 0.5 - v, p + u * w * 0.5 - v, p + u * w * 0.5 + v, p - u * w * 0.5 + v],
            [[0, 1], [1, 1], [1, 0], [0, 0]],
            color,
            40 + index,
        )

    def floorplate(
        self,
        x,
        y,
        w,
        d,
        z0,
        z1,
        style,
        body,
        glow,
        facets=4,
        taper=1.0,
        fin=0,
        twist=0.0,
        offset=0.0,
    ):
        z1 = float(z1)
        if facets == 4:
            pts = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * 0.5 * [w, d]
        elif facets == 8:
            b = 0.64
            pts = (
                np.array([[-b, -1], [b, -1], [1, -b], [1, b], [b, 1], [-b, 1], [-1, b], [-1, -b]])
                * 0.5
                * [w, d]
            )
        else:
            a = np.arange(facets) * (2 * pi / facets)
            pts = np.stack([np.cos(a) * w, np.sin(a) * d], 1) * 0.5
        btm = vec(pts[:, 0] + x, pts[:, 1] + y, z0)
        pts2 = pts @ rot(twist)[:2, :2].T * taper
        top = vec(pts2[:, 0] + x + offset, pts2[:, 1] + y, z1)
        u0 = 0.0
        for j in range(facets):
            k = (j + 1) % facets
            u1 = u0 + np.linalg.norm(pts[j] - pts[k])
            self.wall(
                [btm[j], btm[k], top[k], top[j]],
                [[u0, z0], [u1, z0], [u1, z1], [u0, z1]],
                body,
                10 + style,
            )
            u0 = u1
            if fin and j % fin == 0:
                self.beam(btm[j], top[j], 1.56, 1.25, steel, 2)
                if style in [1, 2, 5] and z1 > 25:
                    self.beam(btm[j] * 0.29 + top[j] * 0.71, top[j], 0.94, 0.96, glow, 4)
        tris = np.stack(
            (top, np.roll(top, -1, axis=0), np.broadcast_to([x + offset, y, z1], top.shape)), axis=1
        )
        self.add(xyzcolor(tris, [0, 0, 1], roof, 0))
        a = top - [0, 0, 1.15]
        b = np.roll(a, -1, axis=0)
        h = [0.0, 0.0, 1.36]
        self.quads(np.stack((a, b, b + h, a + h), 1), glow, 4)

    def block(self, x, y, w, d, h, style=None, hero=False, sign=None):
        rng = self.rng
        ch = lambda items: items[rng.integers(len(items))]
        style = int(style if style is not None else rng.integers(0, 6))
        facets = ch([4, 4, 4, 4, 8, 8, 16])
        glow = ch([cyan, cyan, ice, cobalt, pink, lilac, gold, red])
        body = ch(
            [
                (0.075, 0.187, 0.289),
                (0.104, 0.137, 0.234),
                (0.15, 0.197, 0.321),
                (0.146, 0.123, 0.211),
                (0.072, 0.145, 0.221),
                (0.102, 0.202, 0.235),
            ]
        )
        tall = h > 78.0
        if sign is not None:
            facets = 4
        no = rng.uniform(-0.28, 0.28)
        self.rise = (
            3.96 + (x + 240.0) * 0.0024 + no + (0.67 if tall else 0.0),
            1.77 + rng.random() + (tall * 0.4),
            max(78, h + 164),
            0.0,
        )
        num = 3 if tall and rng.random() < 0.33 else 1
        if sign is not None:
            num = 1
        if hero:
            num = 3
        z = -215.0
        for i in range(num):
            H = (h + 4.0) * [0.59, 0.841, 1.0][i] if num == 3 else h
            form = facets
            self.floorplate(
                x,
                y,
                w,
                d,
                z,
                H,
                style,
                body,
                glow,
                form,
                fin=(1 if facets == 4 and tall else 2 if tall and facets == 8 else 0),
            )
            if facets == 4:
                self.box([x, y, H - 2.8], [w + 1.0, d + 1.0, 2.3], roof, 2)
                self.box([x, y, H + 0.17], [w - 1.9, d - 1.9, 0.9], shade, 0)
            w *= 0.79
            d *= 0.79
            z = H
        if h > 14:
            self.box([x, y, z + 2.8], [w * 0.74, d * 0.67, 6.1], steel, 2)
            self.box([x, y, z + 5.9], [w * 0.68, d * 0.63, 1.1], shade, 0)
            for k in [-1, 1]:
                q = np.array([x + k * w * 0.152, y, z + 7.15])
                self.box(q, [w * 0.24, d * 0.42, 2.4], roof, 2)
                self.cyl(q, q + [0, 0, 1.6], min(w, d) * 0.092, black, 0, 8)
            if rng.random() < 0.45 or hero:
                p = vec(x - w * 0.22, y - d * 0.28, z + 2.1)
                tip = p + vec(0, 0, rng.uniform(11, 34))
                self.cyl(p, tip, 0.56, steel, 2, 6)
                self.box(tip, [1.39, 1.39, 1.89], red, 4)
        if sign is not None:
            side = 1 if x < -107 else 0
            self.display(
                x + (w * 0.64 + 0.25) * side,
                y - (d * 0.64 + 0.25) * (1 - side),
                h - 34.0,
                min(24.0, w * 0.76),
                55.0,
                sign,
                ch([pink, cyan, gold, red]),
                side,
            )

    def beacon(self):
        self.rise = (5.09, 3.23, 508.0, 1.0)
        x, y = -35.0, 39.0
        body = (0.068, 0.162, 0.261)
        self.floorplate(x, y, 85.0, 73.0, -189.0, 78.0, 3, body, cyan, 8, fin=2)
        for i, (wd, h0, h1, ds) in enumerate(
            [(66.0, 78.0, 161.0, 0.0), (53.0, 161.0, 243.0, 0.0), (39.0, 243.0, 299.0, 0.0)]
        ):
            self.floorplate(
                x,
                y,
                wd,
                wd * 0.81,
                h0,
                h1,
                2,
                body,
                ice if i % 2 == 0 else gold,
                8,
                taper=0.8,
                fin=1,
            )
            for j in range(-1, 2):
                a = [x + j * 6.0, y - wd * 0.405, h0]
                b = [x + j * 6.0, y - wd * 0.33, h1]
                self.beam(a, b, 1.59, 2.1, steel, 2)
            for k in (-1.0, 1.0):
                self.beam(
                    [x + k * wd * 0.37, y - 9.0, h0],
                    [x + k * wd * 0.33, y - 8.0, h1 + 6.0],
                    2.54,
                    2.43,
                    copper,
                    2,
                )
        # A stack of circular, cantilevered observation decks and a telescoping spire.
        for r, a, b, col, m in [
            (24.0, 284.0, 287.0, gold, 4),
            (27.0, 287.0, 296.0, shade, 2),
            (28.0, 291.0, 292.0, cyan, 4),
            (26.0, 295.0, 297.0, ice, 4),
            (13.0, 297.0, 312.0, steel, 2),
            (12.0, 312.0, 314.0, gold, 4),
            (7.0, 314.0, 320.0, roof, 2),
            (4.0, 320.0, 337.0, steel, 2),
            (2.0, 337.0, 363.0, gold, 4),
            (1.0, 363.0, 381.0, steel, 2),
            (1.7, 381.0, 385.0, red, 4),
        ]:
            self.cyl([x, y, a], [x, y, b], r, col, m, 26)
        for i in range(8):
            a = i * pi / 4
            self.beam(
                [x + 18.0 * cos(a), y + 18.0 * sin(a), 246.0],
                [x + 28.0 * cos(a), y + 28.0 * sin(a), 287.0],
                1.5,
                1.5,
                gold,
                4,
            )

    def build(self):
        rng = self.rng
        # The stepped silhouette faces the front edge of the desk.
        for j, (y, lo, hi, n, xx) in enumerate(
            [
                (-168, -43, 13, 7, 178),
                (-115, 9, 68, 9, 205),
                (-52, 35, 131, 10, 249),
                (32, 84, 193, 9, 252),
                (102, 97, 235, 9, 225),
                (161, 13, 95, 7, 166),
            ]
        ):
            for k, x in enumerate(np.linspace(-xx - 43.0, xx - 43.0, n)):
                if j == 3 and abs(x + 35) < 49.0:
                    continue
                if j == 3 and k == n - 2:
                    continue
                if j == 4 and k == 1:
                    continue
                w = float(rng.uniform(0.55, 0.89) * 2 * xx / (n - 1))
                d = float(rng.uniform(24, 43))
                h = float(rng.uniform(lo, hi))
                self.block(
                    x,
                    y,
                    w,
                    d,
                    h,
                    sign=(
                        (j + k) % 4
                        if (j, k) in [(2, 1), (2, 3), (2, 8), (3, 2), (4, 6), (3, 6)]
                        else None
                    ),
                )
        self.beacon()
        # The lit district continues under the intact portion of the desktop.
        self.rise = (1.98, 1.28, 0.0, 0.0)
        for y in np.arange(-340.0, 466.0, 48.0):
            for x in np.arange(-614.0, 531.0, 48.0):
                if abs(y) < 167 and abs(x + 41.0) < 219:
                    continue
                w, d = rng.uniform(18.0, 41.0, 2)
                top = rng.uniform(-201.0, -92.0)
                col = [cyan, gold, pink, ice, cobalt][rng.integers(5)]
                self.floorplate(
                    x,
                    y,
                    w,
                    d,
                    -328.0,
                    top,
                    int(rng.integers(6)),
                    (0.06, 0.11, 0.18),
                    np.array(col) * 0.61,
                )
                if rng.random() < 0.66:
                    self.box([x, y, top + 3.0], [w * 0.57, d * 0.64, 6.0], roof)
                    self.box([x - 4.0, y, top + 7.0], [2.0, 2.0, 1.0], col, 4)
        self.box([-44.0, 0.0, -294.0], [1600.0, 1200.0, 8.0], shade, 0)
        self.rise = (5.37, 3.0, 365.0, 0.0)
        self.floorplate(
            -213.0,
            103.0,
            49.0,
            53.0,
            -164.0,
            236.0,
            1,
            (0.096, 0.15, 0.25),
            pink,
            16,
            0.89,
            fin=4,
            twist=0.44,
        )
        for h in (219.0, 237.0, 241.0):
            self.cyl([-213.0, 103.0, h], [-213.0, 103.0, h + 1.5], 24.1, pink, 4, 24)
        self.cyl([-213.0, 103.0, 238.0], [-213.0, 103.0, 251.0], 15.0, roof, 2, 16)
        self.rise = (5.4, 3.05, 422.0, 0.27)
        self.floorplate(
            143.0,
            26.0,
            59.0,
            53.0,
            -176.0,
            257.0,
            5,
            (0.113, 0.183, 0.25),
            gold,
            8,
            0.63,
            fin=1,
            offset=-9.0,
        )
        for s in (-1, 1):
            self.beam(
                [143 + s * 31.0, 26.0, -100.0],
                [134 + s * 12.0, 26.0, 282.0 - s * 18.0],
                4.0,
                5.0,
                steel,
                2,
            )
            self.beam(
                [143 + s * 31.0, 23.0, -91.0],
                [134 + s * 12.0, 23.0, 282.0 - s * 18.0],
                1.56,
                1.5,
                ice,
                4,
            )
        self.display(136.0, 7.5, 222.0, 21.0, 52.0, 2, cyan)
        self.rise = (4.8, 2.7, 235.0, 0.0)
        self.roads()

    def roads(self):
        for j in range(3):
            if j == 0:
                a = np.linspace(-300, 201, 95)
                route = vec(a, -84.0 + np.sin(a * 0.014) * 8.5, 31.0 + 12.0 * np.sin(a * 0.014))
            if j == 1:
                a = np.linspace(-171, 162, 66)
                route = vec(55.0 + 9.0 * np.sin(0.02 * a), a, 59.0 + 15.0 * np.cos(a * 0.023))
            if j == 2:
                a = np.linspace(-1.83, 1.62, 76)
                route = vec(
                    145.0 * np.sin(a) - 47.0, -143.0 * np.cos(a) - 1.0, 63.0 + 11.0 * np.cos(2 * a)
                )
            n = unit(np.cross(np.gradient(route, axis=0), [0, 0, 1]))
            for k in range(1, len(a)):
                p = route[k - 1]
                q = route[k]
                self.beam(p, q, 14.0, 4.0, shade, 0)
                for s in [-1, 1]:
                    for d, z, m, c in [
                        (6.9, 1.62, 4, cyan if j == 1 else gold),
                        (6.0, 0.07, 2, steel),
                        (2.52, 2.34, 4, red if s > 0 else ice),
                    ]:
                        self.beam(
                            p + s * d * n[k - 1] + [0, 0, z],
                            q + s * d * n[k] + [0, 0, z],
                            1.12 if d > 3 else 0.42,
                            0.64 if m == 4 else 3.0,
                            c,
                            m,
                        )
                if k % 7 == 1:
                    self.box(p - [0, 0, 98.0], [4.0, 4.0, 196.0], steel, 0)
        self.box([-40.0, 0.0, -206.0], [1024.0, 740.0, 6.0], shade, 0)
