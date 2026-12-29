"""Convert a plane track into three scenes. All transforms are in desk space."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass

import cv2 as cv
import numpy as np
import tracking

EFFECTS = ("fern", "city", "whale")
KEYS = {
    "fern": (0, 0.09, 0.23, 0.52, 0.76, 1),
    "city": (0.07, 0.165, 0.27, 0.49, 0.675, 0.975),
    "whale": (0.07, 0.30, 0.66, 0.738, 0.805, 0.967),
}
PERIOD = {"fern": 15.1, "city": 20.0, "whale": 15.0}


@dataclass
class Placement:
    anchor: tuple = (0.5, 0.585)
    angle: float = 0
    scale: float | None = None
    tilt: float = 39
    roll: float = 0
    focal: float | None = None


def project(P, points):
    q = np.asarray(points) @ P[:, :3].T + P[:, 3]
    return q[..., :2] / q[..., 2:]


def _framing_points(effect, n):
    """The leap is tall. Fit the simulated body at several times, not its ground shadow."""
    if effect == "whale":
        from ocean.model import Whale

        animal = Whale()
        for t in (9.87, 10.23, 10.58, 10.82, 10.97, 11.13, 11.28, 11.47, 11.71, 11.98):
            v = animal.pose(t)[::7, :3]
            yield int(round(t * (n - 1) / 15)), v[v[:, 2] >= 0]
    else:
        if effect == "city":
            pts = [
                [-380, 0, 0],
                [290, 0, 0],
                [-165, -220, 40],
                [56, -212, 40],
                [-50, 10, 331],
                [165, 128, 188],
                [-189, 123, 174],
            ]
        else:
            pts = [
                [-340, 0, 12],
                [-276, 17, 108],
                [-116, 0, 121],
                [151, 40, 140],
                [309, 35, 70],
                [285, -64, 6],
            ]
        for i in np.linspace(0, n - 1, min(n, 23)).round().astype(int):
            yield i, np.asarray(pts)
    # The opening remains fixed to the wood. Never adjust scale frame by frame.
    if effect == "whale":
        for i in np.linspace(0, n - 1, min(n, 14)).round().astype(int):
            yield i, np.array([[-375, 0, 0], [375, 0, 0], [0, 265, 0], [0, -265, 0]])


def plan(H, width, height, effect, placement):
    a = placement
    if a.scale is not None and not (0.08 <= a.scale <= 3):
        raise ValueError("Scale should be between 0.08 and 3.")
    base = tracking.cameras(
        H,
        width,
        height,
        anchor=a.anchor,
        scale=1.0,
        angle=a.angle,
        tilt=a.tilt,
        roll=a.roll,
        focal=a.focal,
    )
    if effect == "whale":
        # Center the original pool and align its X axis to the deck.
        pose = np.eye(4)
        pose[:2, :2] = [[0.827, -0.562], [0.562, 0.827]]
        center = pose[:2, :2] @ [-54.0, 44.0]

    def at(scale):
        P = base.copy()
        P[:, :, 3] /= scale
        if effect == "whale":
            pose[:2, 3] = -center
            P = P @ pose
        return P

    if a.scale is not None:
        return at(a.scale), a.scale
    points = list(_framing_points(effect, len(H)))

    def fits(scale):
        P = at(scale)
        for i, v in points:
            if not len(v):
                continue
            q = project(P[i], v) / [width, height]
            if not np.isfinite(q).all():
                return False
            # The near edge of a pool or zipper can go below the frame on a
            # low pass. Do not let this shrink the whale for the entire shot.
            top = 0.035
            bottom = 0.975 if effect == "fern" else 1.16
            if np.any(q[:, 1] < top) or np.any(q[:, 1] > bottom):
                return False
            if np.any(q[:, 0] < 0.035) or np.any(q[:, 0] > 0.965):
                return False
        return True

    lo, hi = 0.65, 1.0
    if fits(hi):
        return at(hi), hi
    for _ in range(10):
        mid = (lo + hi) / 2
        if fits(mid):
            lo = mid
        else:
            hi = mid
    if not fits(lo):
        print(
            "Note: for part of this shot the subject may leave the frame. Check the preview and adjust --anchor."
        )
    return at(lo), lo


def plant_passes(bg, scene, P, t, *, motion=None, reveal="full"):
    """Shade, defocus and composite premultiplied plant color over a shadowed plate."""
    h, w = bg.shape[:2]
    factor = max(0.28, min(w, h * 16 / 9) / 1280)
    samples = []
    for x, y in np.rint(project(P, [[-183, 17, 0], [0, 55, 0], [143, -28, 0]])).astype(int):
        r = max(3, int(46 * factor))
        if 0 <= x < w and 0 <= y < h:
            samples.append(bg[max(0, y - r) : y + r, max(0, x - r) : x + r, 1].mean())
    light = np.clip(np.mean(samples) / 188.0, 0.73, 1.1) if samples else 0.95
    fg, shadow = scene.draw(P, t, float(light**1.37), motion, reveal=reveal)
    shadow = cv.GaussianBlur(shadow, (0, 0), 2.85 * factor)
    fg = cv.GaussianBlur(fg, (0, 0), max(0.42, 0.626 * factor))
    return fg, shadow


def over(bg, fg, shadow):
    attenuation = 1.0 - shadow.astype("f")[:, :, None] / 255.0 * np.float32([0.963, 0.999, 1.01])
    alpha = fg[:, :, 3:4].astype("f") / 255.0
    return np.clip(bg * attenuation * (1.0 - alpha) + fg[:, :, :3] + 0.5, 0, 255).astype("uint8")


@contextmanager
def scene_for(effect, w, h, ss, pattern="original", seed=None):
    if effect == "fern":
        from renderer import Renderer

        scene = Renderer(w, h, ss=ss, seed=seed, pattern=pattern)
    elif effect == "city":
        from city.render import Stage

        scene = Stage(w, h, ss)
    else:
        from ocean.render import Ocean

        scene = Ocean(w, h, ss)
    with scene:
        yield scene


def draw_frame(effect, scene, bg, matrices, i, quality="final"):
    n = len(matrices)
    t = i * PERIOD[effect] / (n - 1)
    p = matrices[i]
    step = PERIOD[effect] / (n - 1)
    dp = (matrices[min(n - 1, i + 1)] - matrices[max(0, i - 1)]) * 0.5
    exposure = min(0.118, 0.007 / max(0.0001, step))
    full = quality == "final" and 0 < i < n - 1
    if effect == "fern":
        passes = plant_passes(bg, scene, p, t, motion=(dp, exposure, step) if full else None)
        return over(bg, *passes)
    if effect == "whale":
        from ocean.render import grade

        r = lambda f: scene.render(bg, p + dp * f, t + step * f)
        frame = r(0.0)
        if full and 9.50 < t < 13.4:
            d = 0.62 * exposure if 10.3 < t < 11.78 else exposure
            frame = cv.addWeighted(
                frame, 0.374, cv.addWeighted(r(-d), 0.5, r(d), 0.5, 0.0), 0.626, 0.0
            )
        return grade(frame, bg, t)
    r = lambda f: scene.render(bg, p + dp * f, t + step * f)
    frame = r(0.0)
    if full and (2.1 < t < 4.91 or 12.75 < t < 14.27 or 16.28 < t < 18.23):
        d = exposure * (0.47 if 12.75 < t < 14.27 else 1.0)
        frame = cv.addWeighted(frame, 0.44, cv.addWeighted(r(-d), 0.5, r(d), 0.5, 0.0), 0.56, 0.0)
    return cv.addWeighted(frame, 0.70, cv.GaussianBlur(frame, (5, 5), 0.65), 0.30, 0.0)
