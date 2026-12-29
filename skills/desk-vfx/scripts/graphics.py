"""Geometry buffers shared by the city and ocean renderers."""

import ctypes

import numpy as np
from OpenGL.GL import *
from renderer import (
    _SCREEN as screen,
    _texture as tex,
    _program as program,
    _clip_matrix as clip_matrix,
    _set as setval,
    open_context,
    close_context,
)


class Scene:
    """Keep a single, hidden SDL GL context alive for one effect at a time."""

    def __init__(self, width, height, ss=2):
        caps = open_context()
        try:
            if max(width, height) * ss > caps["max_renderbuffer_size"]:
                raise ValueError("Frame exceeds GL limit. Use --quality draft or smaller footage.")
            self.output_size = (width, height)
            self.size = (width * ss, height * ss)
            self._init()
        except BaseException:
            close_context()
            raise

    def close(self):
        if not getattr(self, "_closed", False):
            self._closed = True
            close_context()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def read(self):
        import cv2

        w, h = self.size
        b = glReadPixels(0, 0, w, h, GL_BGR, GL_UNSIGNED_BYTE)
        im = np.frombuffer(b, np.uint8).reshape(h, w, 3)
        if self.size != self.output_size:
            im = cv2.resize(im, self.output_size, interpolation=cv2.INTER_AREA)
        return im


def uniforms(p, **kw):
    glUseProgram(p)
    for k, v in kw.items():
        if isinstance(v, tuple):
            glUniform2f(glGetUniformLocation(p, k), *v)
        else:
            setval(p, k, v)


def fbo(w, h, fmt=GL_RGBA8):
    f = glGenFramebuffers(1)
    glBindFramebuffer(GL_FRAMEBUFFER, f)
    t = tex(GL_TEXTURE_2D, GL_CLAMP_TO_EDGE)
    glTexStorage2D(GL_TEXTURE_2D, 1, fmt, w, h)
    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, t, 0)
    d = glGenRenderbuffers(1)
    glBindRenderbuffer(GL_RENDERBUFFER, d)
    glRenderbufferStorage(GL_RENDERBUFFER, GL_DEPTH_COMPONENT24, w, h)
    glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_RENDERBUFFER, d)
    if glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE:
        raise RuntimeError(
            "OpenGL framebuffer incomplete. Try --quality draft or lower resolution."
        )
    return f, t


class Geometry:
    def __init__(self, layout, index=None):
        self.vao = glGenVertexArrays(1)
        glBindVertexArray(self.vao)
        self.bo = glGenBuffers(2)
        glBindBuffer(GL_ARRAY_BUFFER, self.bo[0])
        for i, k in enumerate(layout):
            glEnableVertexAttribArray(i)
            glVertexAttribPointer(
                i, k, GL_FLOAT, False, sum(layout) * 4, ctypes.c_void_p(sum(layout[:i]) * 4)
            )
        self.idx = index
        if index is not None:
            glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, self.bo[1])
            index = np.array(index, dtype="uint32").ravel()
            glBufferData(GL_ELEMENT_ARRAY_BUFFER, index.nbytes, index, GL_STATIC_DRAW)
            self.count = len(index)

    def upload(self, verts):
        glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, self.bo[0])
        verts = np.ascontiguousarray(verts, "f")
        glBufferData(GL_ARRAY_BUFFER, verts.nbytes, verts, GL_STREAM_DRAW)
        if self.idx is None:
            self.count = len(verts)

    def draw(self, mode=GL_TRIANGLES):
        glBindVertexArray(self.vao)
        if self.idx is not None:
            glDrawElements(mode, self.count, GL_UNSIGNED_INT, None)
        else:
            glDrawArrays(mode, 0, self.count)
