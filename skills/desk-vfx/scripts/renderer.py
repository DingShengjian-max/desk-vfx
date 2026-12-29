"""Render a procedurally growing branch as premultiplied BGRA and shadow.

The hidden SDL display owns the OpenGL context. Use one Renderer at a time
and call close() on its creating thread or use it as a context manager.
"""

import ctypes
from operator import index
import os
from pathlib import Path

import cv2 as cv
import numpy as np
from scipy.interpolate import PchipInterpolator

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

try:
    import pygame
    from OpenGL import GL as gl
    from OpenGL.GL.shaders import compileProgram, compileShader
except (ImportError, AttributeError, OSError) as exc:
    raise RuntimeError(
        "OpenGL could not load. Install pygame, PyOpenGL and a desktop OpenGL graphics driver. "
        "On Linux check that the system OpenGL library is installed."
    ) from exc

if __package__:
    from . import botany
else:
    import botany


SHADERS = Path(__file__).resolve().parent / "shaders"
_CONTEXT_OPEN = False
_SCREEN = """#version 430
void main() {
    vec2 p=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);
    gl_Position=vec4(p,0.,1.);
}"""


def open_context():
    """Acquire one hidden desktop GL context and return JSON-safe driver info."""
    global _CONTEXT_OPEN
    if _CONTEXT_OPEN or pygame.display.get_surface() is not None:
        raise RuntimeError(
            "An SDL display is already in use. Close it or render in a separate process."
        )
    try:
        pygame.display.init()
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 4)
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
        pygame.display.gl_set_attribute(
            pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE
        )
        pygame.display.set_mode((16, 16), pygame.HIDDEN | pygame.OPENGL | pygame.DOUBLEBUF)

        def info(key):
            return (gl.glGetString(key) or b"unknown").decode("utf-8", errors="replace")

        version = (
            int(gl.glGetIntegerv(gl.GL_MAJOR_VERSION)),
            int(gl.glGetIntegerv(gl.GL_MINOR_VERSION)),
        )
        if version < (4, 3):
            raise RuntimeError("Detected " + info(gl.GL_VERSION))
        gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        result = {
            "renderer": info(gl.GL_RENDERER),
            "vendor": info(gl.GL_VENDOR),
            "version": info(gl.GL_VERSION),
            "glsl": info(gl.GL_SHADING_LANGUAGE_VERSION),
            "max_renderbuffer_size": int(gl.glGetIntegerv(gl.GL_MAX_RENDERBUFFER_SIZE)),
        }
    except Exception as exc:
        pygame.display.quit()
        raise RuntimeError(
            "Could not create a desktop OpenGL 4.3 context. Check graphics drivers and "
            "use a display session with desktop GL support. On Linux a Mesa-enabled "
            "virtual display can also work. " + str(exc)
        ) from exc
    _CONTEXT_OPEN = True
    return result


def close_context():
    """Release the context and its GL resources without shutting down audio."""
    global _CONTEXT_OPEN
    if _CONTEXT_OPEN:
        pygame.display.quit()
        _CONTEXT_OPEN = False


def probe():
    """Check that a hidden desktop GL 4.3 context is possible. Leaves no display open."""
    details = open_context()
    close_context()
    return details


def _code(name):
    include = (SHADERS / "illum.glsl").read_text(encoding="utf-8")
    return (SHADERS / name).read_text(encoding="utf-8").replace('#include "illum.glsl"', include)


def _program(vertex, fragment):
    # Assign sampler units after linking. At link time all sampler types
    # initially share unit zero, which would make early GL validation fail.
    return compileProgram(
        compileShader(vertex, gl.GL_VERTEX_SHADER),
        compileShader(fragment, gl.GL_FRAGMENT_SHADER),
        validate=False,
    )


def _set(program, key, value):
    location = gl.glGetUniformLocation(program, key)
    if location < 0:
        return
    if isinstance(value, int):
        gl.glUniform1i(location, value)
    elif isinstance(value, float):
        gl.glUniform1f(location, value)
    elif value.shape == (4, 4):
        gl.glUniformMatrix4fv(location, 1, gl.GL_TRUE, np.ascontiguousarray(value, np.float32))
    elif value.shape == (3, 3):
        gl.glUniformMatrix3fv(location, 1, gl.GL_TRUE, np.ascontiguousarray(value, np.float32))
    elif value.shape == (3,):
        gl.glUniform3f(location, *value)
    else:
        raise ValueError(f"Unsupported uniform shape for {key}")


def _texture(target, wrap, min_filter=gl.GL_LINEAR):
    texture = gl.glGenTextures(1)
    gl.glBindTexture(target, texture)
    for key in (gl.GL_TEXTURE_WRAP_S, gl.GL_TEXTURE_WRAP_T, gl.GL_TEXTURE_WRAP_R):
        gl.glTexParameteri(target, key, wrap)
    gl.glTexParameteri(target, gl.GL_TEXTURE_MIN_FILTER, min_filter)
    gl.glTexParameteri(target, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
    return texture


def _framebuffer(width, height, depth=False):
    fb = gl.glGenFramebuffers(1)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fb)
    attachments = [(gl.GL_COLOR_ATTACHMENT0, gl.GL_RGBA8)]
    if depth:
        attachments.append((gl.GL_DEPTH_ATTACHMENT, gl.GL_DEPTH_COMPONENT24))
    for attachment, format_ in attachments:
        rb = gl.glGenRenderbuffers(1)
        gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, rb)
        gl.glRenderbufferStorage(gl.GL_RENDERBUFFER, format_, width, height)
        gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, attachment, gl.GL_RENDERBUFFER, rb)
    if gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER) != gl.GL_FRAMEBUFFER_COMPLETE:
        raise RuntimeError(
            f"Framebuffer {width} x {height} unavailable. Reduce supersampling or resolution."
        )
    return fb


def _clip_matrix(P, width, height):
    # Coordinates increase down the image. Reading row 0 as the top row
    # cancels GL's opposite vertical convention without a second image flip.
    # Relative near clip keeps depth stable for scaled or low-res projections.
    near = max(abs(P[2, 3]) * 0.065, 1e-8)
    return np.stack(
        [
            2.0 * P[0] / width - P[2],
            2.0 * P[1] / height - P[2],
            P[2] - [0.0, 0.0, 0.0, 2.0 * near],
            P[2],
        ]
    )


def _bark_texture():
    # Fine elongated splits, peeling patches and raised ridges in the bark
    W, H = 512, 1024
    rng = np.random.default_rng(1234)

    def noise(w, h):
        a = rng.normal(size=(h, w)).astype(np.float32)
        return cv.resize(a, (W, H), interpolation=cv.INTER_CUBIC)

    y, x = np.mgrid[:H, :W].astype("f")
    dx = noise(8, 6) * 8 + noise(19, 17) * 4 + noise(55, 37) * 1.8 + noise(120, 111) * 0.92
    dy = noise(9, 22) * 9 + noise(35, 59) * 3 + noise(140, 350) * 1.23

    def drift(a):
        return cv.remap(a, x + dx, y + dy, cv.INTER_LINEAR, borderMode=cv.BORDER_WRAP)

    micro = noise(500, 870)
    fibre = drift(noise(110, 38) + noise(220, 101) * 0.75)
    cracks = drift(noise(73, 12) + noise(115, 36) * 0.77 + 0.6 * noise(55, 9))
    scales = drift(noise(30, 23) + 0.58 * noise(88, 98) + 0.33 * micro)
    spots = drift(noise(12, 14) + 0.56 * noise(32, 34) + 0.46 * noise(112, 186) + 0.28 * micro)
    dent = np.clip((-cracks + fibre * 0.33 - 1.22) * 1.71, 0, 1)
    h = 0.41 * fibre - 0.97 * dent + scales * 0.47 + 0.14 * micro + 0.34 * cracks
    gray = 0.49 + h * 0.14 + 0.08 * micro + 0.09 * noise(138, 29)
    n = cv.GaussianBlur(h, (5, 5), 0.84)
    return np.uint8(
        np.stack(
            [
                gray,
                0.46 + 0.172 * spots,
                0.5 + np.gradient(n, axis=1) * 0.83,
                0.5 + np.gradient(n, axis=0) * 0.76,
            ],
            -1,
        ).clip(0, 1)
        * 255
    )


def keys(arr):
    return PchipInterpolator(*np.array(arr).T)


travel = keys(
    [
        (0, -245),
        (0.7, -228),
        (1.55, -170),
        (1.9, -157),
        (3.75, 176),
        (4.15, 179),
        (6.03, -161),
        (6.55, -191),
        (7.1, -180),
        (8.35, -149),
        (9.0, -143),
        (10.38, 103),
        (11.35, 183),
        (11.95, 167),
        (13.19, -127),
        (14.05, -176),
        (15.1, -169),
    ]
)
extra = keys(
    [
        (0, 0),
        (7.02, 0),
        (7.95, 1.19),
        (8.83, 1.15),
        (9.9, 0.05),
        (11.92, 0.0),
        (12.67, 0.09),
        (13.77, 1.18),
        (15.1, 1.19),
    ]
)
rise = keys(
    [
        (0, -0.18),
        (0.24, -0.13),
        (0.60, 0.63),
        (1.28, 1.25),
        (1.8, 1.2),
        (4.0, 1.19),
        (6.0, 1.18),
        (7.22, 1.22),
        (9.22, 1.16),
        (10.35, 1.18),
        (11.59, 1.26),
        (12.4, 1.18),
        (13.73, 1.23),
        (15.1, 1.22),
    ]
)


def life_at(t, pattern="original"):
    """Sample the growth field along the branch, independent of camera pose."""
    t = float(np.clip(t, 0.0, 15.1))
    x = np.arange(800) - 399.5
    # The tips respond in small clumps. Fern fronds unfurl after the moss.
    edge = x + 6.5 * np.cos(0.13 * x) + 3.4 * np.sin(0.35 * x) + 7 * np.sin(0.042 * x)
    if pattern == "bloom":
        # Advance only forwards. All fern tips are unfolded before the last hold.
        onset = (edge + 395.0) / 790.0
        phase = np.clip((t - 0.54 - onset * 9.15) / 3.75, 0.0, 1.0)
        return np.float32(-0.16 + 1.78 * phase * phase * (3.0 - 2.0 * phase))
    if pattern != "original":
        raise ValueError("pattern must be 'original' or 'bloom'")
    a = travel(t)
    y = np.minimum(rise(t), 0.6 + (188 - abs(edge - a)) / 138.0)
    y = np.minimum(y, 0.72 + (0.99 * max(t - 0.42, 0) * 278 - 275 - edge) / 152) if t < 2.01 else y
    twin = extra(t)
    y = np.maximum(y, np.minimum(twin, twin * 1.28 + 0.20 - abs(edge - 171) / 113.0))
    # Leave a dry bridge between the two islands of regrowth.
    y -= np.clip((twin - 0.27) / 0.76, 0, 1) * np.exp(-(((edge - 37) / 62.0) ** 2)) * 0.98
    return np.float32(
        y + 0.027 * np.sin(0.13 * x + 3.02 * t) + 0.032 * np.cos(0.076 * x - 2.32 * t)
    )


class Renderer:
    """Render the same seeded mesh from multiple camera poses.

    width and height are measured in pixels. ss=2 creates a 2x2 supersampled
    foreground per output pixel. The shadow matte stays at output resolution.
    """

    def __init__(self, width, height, ss=2, seed=None, pattern="original"):
        self.width, self.height, self.ss = map(index, (width, height, ss))
        if min(self.width, self.height, self.ss) < 1:
            raise ValueError("width, height and ss must be positive integers")
        if pattern not in ("original", "bloom"):
            raise ValueError("pattern must be 'original' or 'bloom'")
        self.pattern = pattern
        self.closed = True
        self.info = open_context()
        self.closed = False
        try:
            if max(self.width, self.height) * self.ss > self.info["max_renderbuffer_size"]:
                raise ValueError(
                    "Supersampled frame exceeds GL_MAX_RENDERBUFFER_SIZE. Lower ss or resolution."
                )
            self._init_resources(seed)
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        if self.closed:
            raise RuntimeError("Renderer has been closed")
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.close()

    def close(self):
        """Release the hidden context and the model, textures and framebuffers it owns."""
        if not self.closed:
            close_context()
            self.closed = True

    def _init_resources(self, seed):
        self.volume_program = _program(_code("plant.vert"), _code("vox.frag"))
        self.plant_program = _program(_code("plant.vert"), _code("plant.frag"))
        self.desk_program = _program(_SCREEN, _code("floor.frag"))

        gl.glBindVertexArray(gl.glGenVertexArrays(1))
        verts, indices = botany.build(seed)
        # Mesh patches are emitted in order. End a draw at a patch boundary
        # to expose the dry branch or just the moss, including its own shadow.
        kind = verts[indices, 11]
        self._counts = {
            "wood": int(np.argmax(kind > 2)),
            "moss": int(np.argmax((kind > 2) & (kind != 5))),
            "full": len(indices),
        }
        self._count = len(indices)
        vbo, ebo = gl.glGenBuffers(2)
        for typ, buffer, data in (
            (gl.GL_ARRAY_BUFFER, vbo, verts),
            (gl.GL_ELEMENT_ARRAY_BUFFER, ebo, indices),
        ):
            gl.glBindBuffer(typ, buffer)
            gl.glBufferData(typ, data.nbytes, data, gl.GL_STATIC_DRAW)
        for i in range(8):
            gl.glEnableVertexAttribArray(i)
            gl.glVertexAttribPointer(
                i, 3 if i < 7 else 1, gl.GL_FLOAT, False, verts.strides[0], ctypes.c_void_p(i * 12)
            )

        self.record = _framebuffer(448, 192)
        self.ground = _framebuffer(self.width, self.height)
        self.obj = _framebuffer(self.width * self.ss, self.height * self.ss, depth=True)

        gl.glActiveTexture(gl.GL_TEXTURE0)
        self.volume = _texture(gl.GL_TEXTURE_3D, gl.GL_CLAMP_TO_BORDER, gl.GL_LINEAR_MIPMAP_LINEAR)
        gl.glTexStorage3D(gl.GL_TEXTURE_3D, 8, gl.GL_R8, 448, 192, 144)
        gl.glBindImageTexture(0, self.volume, 0, gl.GL_TRUE, 0, gl.GL_WRITE_ONLY, gl.GL_R8)
        # glClearTexImage became core in GL 4.4. Some 4.3 drivers expose
        # a non-null entry point without actually supporting this call.
        version = (
            int(gl.glGetIntegerv(gl.GL_MAJOR_VERSION)),
            int(gl.glGetIntegerv(gl.GL_MINOR_VERSION)),
        )
        self._zero_volume = None
        native_clear = version >= (4, 4) or any(
            gl.glGetStringi(gl.GL_EXTENSIONS, i) == b"GL_ARB_clear_texture"
            for i in range(int(gl.glGetIntegerv(gl.GL_NUM_EXTENSIONS)))
        )
        if not native_clear or not getattr(gl, "glClearTexImage", None):
            self._zero_volume = np.zeros((144, 192, 448), dtype=np.uint8)

        gl.glActiveTexture(gl.GL_TEXTURE1)
        self.wood = _texture(gl.GL_TEXTURE_2D, gl.GL_REPEAT, gl.GL_LINEAR_MIPMAP_LINEAR)
        gl.glTexImage2D(
            gl.GL_TEXTURE_2D,
            0,
            gl.GL_RGBA8,
            512,
            1024,
            0,
            gl.GL_RGBA,
            gl.GL_UNSIGNED_BYTE,
            _bark_texture(),
        )
        gl.glGenerateMipmap(gl.GL_TEXTURE_2D)
        gl.glActiveTexture(gl.GL_TEXTURE2)
        self.life = _texture(gl.GL_TEXTURE_2D, gl.GL_CLAMP_TO_EDGE)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_R32F, 800, 1, 0, gl.GL_RED, gl.GL_FLOAT, None)
        for program in (self.plant_program, self.desk_program, self.volume_program):
            gl.glUseProgram(program)
            for key, unit in [("life", 2), ("volume", 0), ("barkTex", 1)]:
                _set(program, key, unit)
        gl.glClearColor(0.0, 0.0, 0.0, 0.0)
        gl.glDisable(gl.GL_DITHER)

    def _growth(self, t):
        gl.glActiveTexture(gl.GL_TEXTURE2)
        gl.glTexSubImage2D(
            gl.GL_TEXTURE_2D, 0, 0, 0, 800, 1, gl.GL_RED, gl.GL_FLOAT, life_at(t, self.pattern)
        )

    def _voxelize(self, t):
        # Occupancy from three axes avoids gaps under thin or edge-on leaves.
        self._growth(t)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        if self._zero_volume is None:
            gl.glClearTexImage(self.volume, 0, gl.GL_RED, gl.GL_UNSIGNED_BYTE, None)
        else:
            gl.glTexSubImage3D(
                gl.GL_TEXTURE_3D,
                0,
                0,
                0,
                0,
                448,
                192,
                144,
                gl.GL_RED,
                gl.GL_UNSIGNED_BYTE,
                self._zero_volume,
            )
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.record)
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glUseProgram(self.volume_program)
        _set(self.volume_program, "time", float(t))
        for axis, shape in enumerate([(448, 192), (448, 144), (192, 144)]):
            gl.glViewport(0, 0, *shape)
            _set(self.volume_program, "axis", axis)
            gl.glDrawElements(gl.GL_TRIANGLES, self._count, gl.GL_UNSIGNED_INT, None)
        gl.glMemoryBarrier(gl.GL_ALL_BARRIER_BITS)
        gl.glGenerateMipmap(gl.GL_TEXTURE_3D)

    def _shadow(self, P):
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.ground)
        gl.glViewport(0, 0, self.width, self.height)
        gl.glUseProgram(self.desk_program)
        _set(self.desk_program, "world", np.linalg.inv(P[:, [0, 1, 3]]))
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
        shadow = gl.glReadPixels(0, 0, self.width, self.height, gl.GL_RED, gl.GL_UNSIGNED_BYTE)
        return np.frombuffer(shadow, np.uint8).reshape(self.height, self.width)

    def _plants(self, P, t, exposure, look):
        self._growth(t)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.obj)
        width, height = self.width * self.ss, self.height * self.ss
        gl.glViewport(0, 0, width, height)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glUseProgram(self.plant_program)
        values = {
            "proj": _clip_matrix(P, self.width, self.height),
            "eye": np.linalg.solve(P[:, :3], -P[:, 3]),
            "axis": -1,
            "time": float(t),
            "exposure": float(exposure),
            "look": look,
        }
        for key, value in values.items():
            _set(self.plant_program, key, value)
        if look == 2:
            # Fill in dark tones before drawing the visible edges. Through
            # dense foliage the edges of hidden leaves would obscure the mesh.
            _set(self.plant_program, "look", 3)
            gl.glEnable(gl.GL_POLYGON_OFFSET_FILL)
            gl.glPolygonOffset(1.0, 1.0)
            try:
                gl.glDrawElements(gl.GL_TRIANGLES, self._count, gl.GL_UNSIGNED_INT, None)
            finally:
                gl.glDisable(gl.GL_POLYGON_OFFSET_FILL)
            _set(self.plant_program, "look", 2)
            gl.glPolygonMode(gl.GL_FRONT_AND_BACK, gl.GL_LINE)
        try:
            gl.glDrawElements(gl.GL_TRIANGLES, self._count, gl.GL_UNSIGNED_INT, None)
        finally:
            if look == 2:
                gl.glPolygonMode(gl.GL_FRONT_AND_BACK, gl.GL_FILL)
        pixels = gl.glReadPixels(0, 0, width, height, gl.GL_BGRA, gl.GL_UNSIGNED_BYTE)
        image = np.frombuffer(pixels, np.uint8).reshape(height, width, 4)
        return cv.resize(image, (self.width, self.height), interpolation=cv.INTER_AREA)

    def draw(self, P, t, exposure=1.0, motion=None, *, reveal="full"):
        """Return (premultiplied BGRA, shadow darkness), both uint8, top row first.

        P is a 3x4 projection matrix in output pixels. t is the position in
        a 15.1-second growth cycle. For three exposure samples supply motion as
        (change_in_P_per_frame, half_shutter_in_frames[, change_in_t_per_frame]).
        Use reveal='wood', 'moss', 'clay' or 'wire' to illustrate a render pass.
        """
        if self.closed:
            raise RuntimeError("Renderer has been closed")
        if reveal not in ("wood", "moss", "full", "clay", "wire"):
            raise ValueError("reveal must be 'wood', 'moss', 'full', 'clay' or 'wire'")
        self._count = self._counts.get(reveal, self._counts["full"])
        look = {"clay": 1, "wire": 2}.get(reveal, 0)
        P = np.asarray(P, dtype=np.float64)
        if P.shape != (3, 4) or not np.isfinite(P).all():
            raise ValueError("P must be a finite 3x4 projection matrix")
        if not np.isfinite([t, exposure]).all() or exposure < 0:
            raise ValueError("Time must be finite and exposure must be finite and non-negative")
        self._voxelize(t)
        shadow = self._shadow(P)
        image = self._plants(P, t, exposure, look)
        if motion is not None:
            if len(motion) not in (2, 3):
                raise ValueError(
                    "motion expects dP, half-shutter frames and optional time per frame"
                )
            slope, dt = motion[:2]
            step = motion[2] if len(motion) == 3 else 1 / 30
            slope = np.asarray(slope, dtype=np.float64)
            if (
                slope.shape != (3, 4)
                or not np.isfinite(slope).all()
                or not np.isfinite([dt, step]).all()
            ):
                raise ValueError("Invalid motion sample")
            a = self._plants(P - slope * dt, t - dt * step, exposure, look)
            b = self._plants(P + slope * dt, t + dt * step, exposure, look)
            image = cv.addWeighted(cv.addWeighted(a, 0.5, b, 0.5, 0), 0.66, image, 0.34, 0)
        return image, shadow
