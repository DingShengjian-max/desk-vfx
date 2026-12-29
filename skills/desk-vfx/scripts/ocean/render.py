"""The underwater pass shades the body separately from the breach."""

from pathlib import Path
import cv2 as cv
import numpy as np
from scipy.ndimage import gaussian_filter
from OpenGL.GL import *
from graphics import Scene, program, screen, tex, clip_matrix, uniforms, fbo, Geometry
from .model import Whale, ease
from .shoal import Fish
from .spray import Drops, grid, curtain, clock, events


def code(name):
    root = Path(__file__).resolve().parent
    read = lambda p: (root / p).read_text(encoding="utf-8")
    return read(name).replace("#include", read("base.glsl")).replace("#waves", read("waves.glsl"))


def randomfield():
    n = 1024
    rng = np.random.default_rng(5)
    y, x = np.meshgrid(np.fft.fftfreq(n), np.fft.fftfreq(n), indexing="ij")

    def spec(lo, hi, damp=1.0, ratio=1.0):
        l = np.sqrt(x * x * ratio * ratio + y * y) * n
        amp = np.exp(-((l / hi) ** 2)) / (1.0 + (l / lo) ** 2) ** (damp * 0.5)
        f = np.fft.ifft2(np.fft.fft2(rng.normal(size=(n, n))) * amp).real
        return f / f.std()

    def convert(*args):
        return np.ascontiguousarray(np.stack(args, -1).clip(0, 1) * 255, "uint8")

    a = convert(
        *[
            0.5 + 0.184 * spec(lo, hi, exp)
            for lo, hi, exp in [(15, 485, 0.93), (4, 321, 1.21), (9, 107, 1.55), (5, 45, 2.06)]
        ]
    )
    # Tileable ocean normal map and refracted caustic footprints
    h = spec(7, 86, 1.65, 1.14) + 0.08 * spec(32, 321, 1.99)
    gy, gx = np.gradient(h)
    water = spec(4, 25, 1.41)
    yy, xx = np.mgrid[:n, :n]
    dy, dx = np.gradient(water)
    # Focus an array of incident rays onto a receiver, in the three color bands of the water.
    caust = np.zeros((n, n))
    for r in np.linspace(199, 239, 9):
        caust += (
            np.bincount(
                (np.mod(np.int32(yy + r * dy), n) * n + np.mod(np.int32(xx + r * dx), n)).ravel(),
                minlength=n * n,
            ).reshape(n, n)
            / 9
        )
    caust = (gaussian_filter(caust, 1.98, mode="wrap") * 0.235) ** 1.44
    b = convert(0.5 + gx / gx.std() * 0.167, 0.5 + gy / gy.std() * 0.167, caust, h * 0.16 + 0.5)

    return a, b


class Ocean(Scene):
    def _init(self):
        self.animal = program(code("animal.vert"), code("animal.frag"))
        self.desk = program(screen, code("ocean.frag"))
        self.empty = glGenVertexArrays(1)
        self.whale = Whale()
        self.shoal = Fish()
        self.fish = Geometry([3, 3, 3, 1], self.shoal.idx)
        self.obj = Geometry([3, 3, 3, 1], self.whale.idx)
        self.background = tex(GL_TEXTURE_2D, GL_CLAMP_TO_EDGE)
        glTexStorage2D(GL_TEXTURE_2D, 1, GL_RGB8, *self.output_size)
        self.targets = {}
        self.textures = {"plate": self.background}
        for n, (w, h), fmt in [
            ("shadows", (1024, 1024), GL_R16F),
            ("sub", self.size, GL_RGBA8),
            (
                "mirrored",
                (max(96, self.output_size[0] * 3 // 4), max(96, self.output_size[1] * 3 // 4)),
                GL_RGBA8,
            ),
            ("shot", self.size, GL_RGBA8),
        ]:
            f, t = fbo(w, h, fmt)
            self.targets[n] = (f, w, h)
            if n != "shot":
                self.textures[n] = t
        for n, data in zip(["noises", "surf"], randomfield()):
            self.textures[n] = tex(GL_TEXTURE_2D, GL_REPEAT, GL_LINEAR_MIPMAP_LINEAR)
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, 1024, 1024, 0, GL_RGBA, GL_UNSIGNED_BYTE, data)
            glGenerateMipmap(GL_TEXTURE_2D)
        self.rain = program(code("particle.vert"), code("particle.frag"))
        self.sheets = program(code("sheet.vert"), code("sheet.frag"))
        self.splash = Geometry([3, 3, 3], grid(26, 361))
        self.beads = Geometry([3, 3, 4])
        self.drops = Drops(self.whale)
        self.snapshot = tex(GL_TEXTURE_2D, GL_CLAMP_TO_EDGE)
        glTexStorage2D(GL_TEXTURE_2D, 1, GL_RGBA8, *self.size)
        self.textures["imageTex"] = self.snapshot
        self.glows = program(code("glows.vert"), code("glows.frag"))
        self.plankton = Geometry([3, 2])
        particles = np.random.default_rng(766).random((1790, 5))
        particles[:, :2] = (particles[:, :2] - 0.5) * 571
        self.plankton.upload(particles)
        self.programs = [self.animal, self.desk, self.rain, self.sheets, self.glows]
        for i, (key, t) in enumerate(self.textures.items()):
            glActiveTexture(GL_TEXTURE0 + i)
            glBindTexture(GL_TEXTURE_2D, t)
            for prog in self.programs:
                uniforms(prog, **{key: i})
        glEnable(GL_PROGRAM_POINT_SIZE)

        glClearColor(0.0, 0.0, 0.0, 0.0)
        glDisable(GL_DITHER)

    def target(self, name):
        f, w, h = self.targets[name]
        glBindFramebuffer(GL_FRAMEBUFFER, f)
        glViewport(0, 0, w, h)
        glDepthMask(GL_TRUE)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

    def animalPass(self, k):
        uniforms(self.animal, passId=k)
        if self.show:
            self.obj.draw()

    def render(self, bg, P, t, *, spray=True):
        glActiveTexture(GL_TEXTURE0)
        glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, *self.output_size, GL_BGR, GL_UNSIGNED_BYTE, bg)
        for prog in self.programs:
            uniforms(
                prog,
                proj=clip_matrix(P, *self.output_size),
                eye=np.linalg.solve(P[:, :3], -P[:, 3]),
                resolution=self.size,
                baseSize=self.output_size,
                toWorld=np.linalg.inv(P[:, [0, 1, 3]]),
                time=float(t),
            )
        glEnable(GL_DEPTH_TEST)
        body = self.whale.pose(t)
        self.show = body is not None
        if self.show:
            self.obj.upload(body)
        self.target("shadows")
        if t > 9.4:
            self.animalPass(3)
        self.target("mirrored")
        if t > 9.4:
            self.animalPass(2)
        self.target("sub")
        self.animalPass(1)
        fish = self.shoal.pose(t)
        if fish is not None:
            self.fish.upload(fish)
            self.fish.draw()
        if 2.86 < t < 9.85:
            glDepthMask(GL_FALSE)
            glEnable(GL_BLEND)
            glBlendFunc(GL_ONE, GL_ONE)
            glUseProgram(self.glows)
            self.plankton.draw(GL_POINTS)
            glDisable(GL_BLEND)
            glDepthMask(GL_TRUE)
        self.target("shot")
        glDisable(GL_DEPTH_TEST)
        glBindVertexArray(self.empty)
        glUseProgram(self.desk)
        glDrawArrays(GL_TRIANGLES, 0, 3)
        glEnable(GL_DEPTH_TEST)
        if t > 9.4:
            self.animalPass(0)
        if spray and 9.52 < t < 15.1:
            glActiveTexture(GL_TEXTURE0 + list(self.textures).index("imageTex"))
            glCopyTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, 0, 0, *self.size)
            glDepthMask(GL_FALSE)
            glEnable(GL_BLEND)
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
            glUseProgram(self.sheets)
            for evt in events:
                vertices = curtain(evt, float(clock(t)))
                if vertices is not None:
                    self.splash.upload(vertices)
                    self.splash.draw()
            glUseProgram(self.rain)
            drops = self.drops.geom(t)
            if drops is not None and len(drops):
                self.beads.upload(drops)
                self.beads.draw(GL_POINTS)
            glDisable(GL_BLEND)
            glDepthMask(GL_TRUE)
        return self.read()


def grade(frame, bg, t):
    size = (bg.shape[1], bg.shape[0])
    # A little diffusion, light spill around the pool and local highlight bloom.
    strength = ease((t - 1.0) / 2.1) * ease((14.6 - t) / 1.38)
    diff = cv.absdiff(frame, bg)
    small = cv.resize(diff, (160, 90), interpolation=cv.INTER_AREA)
    loc = cv.GaussianBlur(cv.cvtColor(small, cv.COLOR_BGR2GRAY), (27, 27), 5)
    loc = cv.resize(loc, size).astype("f") / 111.0
    blurred = cv.GaussianBlur(frame, (5, 5), 0.62)
    glint = cv.threshold(
        cv.resize(frame, (427, 240), interpolation=cv.INTER_AREA), 169, 255, cv.THRESH_TOZERO
    )[1]
    halo = cv.GaussianBlur(cv.subtract(glint, (165, 165, 165, 0)), (19, 19), 5.4)
    frame = cv.addWeighted(blurred, 0.78, frame, 0.22, 0.0)
    frame = cv.addWeighted(frame, 1.0, cv.resize(halo, size), 0.152 * strength, 0)
    lift = cv.resize((0.982 - 0.083 * strength * falloff).astype("f"), size)[:, :, None]
    scale = lift + 0.035 + 0.052 * strength * np.minimum(1.0, loc[:, :, None])
    scale = scale * np.array([1.0 + 0.012 * strength, 1.0, 0.995 - 0.011 * strength], dtype="f")
    frame = frame * scale + np.array([-1.0, -2.0, -2.0], np.float32)
    frame += loc[:, :, None] * strength * np.array([6.5, 2.55, -1.4], np.float32)
    return np.uint8(np.clip(frame, 0, 255))


Y, X = np.mgrid[-1:1:90j, -1:1:160j]
falloff = np.clip((X * X + Y * Y) * 0.7, 0, 1.15)
