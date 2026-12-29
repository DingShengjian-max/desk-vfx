"""Render the table and zipper with a depth-tested aperture for the city."""

from pathlib import Path
import numpy as np
from OpenGL.GL import *
from graphics import Scene, program, screen, tex, setval, clip_matrix, Geometry, uniforms, fbo
from .layout import travel, night, sm
from .seam import Zipper
from .downtown import City, signs
from .flight import Traffic, cabpos, angle


def code(name):
    root = Path(__file__).resolve().parent
    return (
        (root / name).read_text("utf8").replace("#common", (root / "light.glsl").read_text("utf8"))
    )


def texture(a, internal, ch, mip=False):
    ty = GL_TEXTURE_2D
    m = tex(ty, GL_CLAMP_TO_EDGE, GL_LINEAR_MIPMAP_LINEAR if mip else GL_LINEAR)
    glTexImage2D(
        ty, 0, internal, a.shape[1], a.shape[0], 0, ch, GL_UNSIGNED_BYTE, np.ascontiguousarray(a)
    )
    if mip:
        glGenerateMipmap(ty)
    return m


class Stage(Scene):
    def _init(self):
        self.tri = glGenVertexArrays(1)
        w, h = self.size
        self.bg = program(screen, code("plate.frag"))
        self.model = program(code("mesh.vert"), code("mesh.frag"))
        self.sun = program(
            code("mesh.vert"), "#version 430\nin vec3 v;out float z;void main(){z=v.z;}"
        )
        self.finish = program(screen, code("finish.frag"))
        self.shadow, shadows = fbo(2048, 2048, GL_R16F)
        self.final, _ = fbo(w, h)
        self.buf, hdr = fbo(w, h, GL_R11F_G11F_B10F)
        glDeleteTextures([hdr])
        hdr = tex(GL_TEXTURE_2D, GL_CLAMP_TO_EDGE, GL_LINEAR_MIPMAP_LINEAR)
        glTexStorage2D(GL_TEXTURE_2D, min(10, int(np.log2(max(w, h))) + 1), GL_R11F_G11F_B10F, w, h)
        glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, hdr, 0)
        if glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE:
            raise RuntimeError("HDR buffer unavailable.")
        bg = np.zeros((self.output_size[1], self.output_size[0], 3), dtype=np.uint8)
        tx = dict(
            shot=texture(bg, GL_RGB8, GL_BGR),
            shadows=shadows,
            marks=texture(signs(), GL_R8, GL_RED, True),
            lit=hdr,
        )
        self.textures = {name: i for i, name in enumerate(tx)}
        for k, b in tx.items():
            glActiveTexture(GL_TEXTURE0 + self.textures[k])
            glBindTexture(GL_TEXTURE_2D, b)
        self.hatch = Zipper()
        self.cars = Traffic()
        self.town = Geometry([3, 3, 3, 1, 2, 4])
        self.town.upload(City().mesh())
        self.wood = Geometry([3, 3, 3, 1])
        self.gold = Geometry([3, 3, 3, 1])
        self.air = Geometry([3, 3, 3, 1])

    def render(self, bg, A, t, *, town=True, traffic=True):
        glActiveTexture(GL_TEXTURE0)
        glTexSubImage2D(
            GL_TEXTURE_2D,
            0,
            0,
            0,
            *self.output_size,
            GL_BGR,
            GL_UNSIGNED_BYTE,
            np.ascontiguousarray(bg)
        )
        B = A
        vp = clip_matrix(B, *self.output_size)
        runner = float(travel(t))
        w, h = self.size
        mats = dict(
            self.textures,
            vp=vp,
            sky2world=np.linalg.inv(B[:, [0, 1, 3]]),
            original=A[:, [0, 1, 3]],
            unzoom=np.eye(3),
            res=(w, h),
            frame=self.output_size,
            t=t,
            runner=runner,
            eye=np.linalg.solve(B[:, :3], -B[:, 3]),
            night=night(t),
            rise=218.0 * sm(12.775, 13.96, t) * sm(15.13, 14.10, t),
            pulse=0.0,
            cab=cabpos(t),
            yaw=float(angle(t)),
        )
        fabric, gear = self.hatch.build(t)
        self.wood.upload(fabric)
        self.gold.upload(gear)
        self.air.upload(self.cars.traffic(t) if traffic else np.empty((0, 10), np.float32))
        layers = [(self.wood, 1), (self.gold, 0), (self.air, 0)]
        if town and 2.03 < t < 17.99:
            layers.append((self.town, 2))

        def render(prog, shadowMode):
            uniforms(prog, shadowMode=shadowMode, **mats)
            for g, kind in layers:
                if not g.count:
                    continue
                setval(prog, "kind", kind)
                g.draw()

        glEnable(GL_DEPTH_TEST)
        glDepthFunc(GL_LEQUAL)
        glBindFramebuffer(GL_FRAMEBUFFER, self.shadow)
        glViewport(0, 0, 2048, 2048)
        glClearColor(0, 0, 0, 0)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        render(self.sun, 1)
        glBindFramebuffer(GL_FRAMEBUFFER, self.buf)
        glViewport(0, 0, w, h)
        glClear(GL_DEPTH_BUFFER_BIT)
        glBindVertexArray(self.tri)
        uniforms(self.bg, **mats)
        glDrawArrays(GL_TRIANGLES, 0, 3)
        render(self.model, 0)
        glBindFramebuffer(GL_FRAMEBUFFER, self.final)
        glDisable(GL_DEPTH_TEST)
        glActiveTexture(GL_TEXTURE0 + self.textures["lit"])
        glGenerateMipmap(GL_TEXTURE_2D)
        glBindVertexArray(self.tri)
        uniforms(self.finish, **mats)
        glDrawArrays(GL_TRIANGLES, 0, 3)

        return self.read()
