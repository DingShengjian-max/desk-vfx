"""Estimate first-frame-to-current homographies on a single textured plane.

No marker, saved footage, lens calibration file or network access is required.
Only the selected patch of the plane is trusted. The 3-D camera lift assumes
square pixels, a fixed focal length, and a supplied first-frame orientation.
"""

from __future__ import annotations

from numbers import Integral

import cv2 as cv
import numpy as np
from scipy.ndimage import gaussian_filter1d


def _polygon(roi):
    """Accept an xyxy rectangle or a sequence of (x, y) vertices."""
    p = np.asarray(roi, dtype=np.float64)
    if p.shape == (4,):
        x0, y0, x1, y1 = p
        if x0 >= x1 or y0 >= y1:
            raise ValueError("ROI needs x0 < x1 and y0 < y1")
        p = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
    if p.ndim != 2 or p.shape[1] != 2 or len(p) < 3:
        raise ValueError("ROI must be [x0, y0, x1, y1] or at least three [x, y] points")
    if not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("ROI coordinates must be finite fractions between 0 and 1")
    if cv.contourArea(p.astype(np.float32)) < 1e-6:
        raise ValueError("ROI has no usable area")
    return p


def _texture(gray):
    """Band-pass fine grain while reducing the influence of lighting changes."""
    fine = cv.GaussianBlur(gray, (5, 5), 1.05).astype(np.float32)
    low = cv.resize(fine, None, fx=0.25, fy=0.25, interpolation=cv.INTER_AREA)
    low = cv.GaussianBlur(low, (17, 17), 2.65)
    low = cv.resize(low, gray.shape[::-1], interpolation=cv.INTER_CUBIC)
    return np.clip(128 + 13 * (fine - low), 0, 255).astype(np.uint8)


def _map(h, points):
    q = points @ h[:, :2].T + h[:, 2]
    if not np.isfinite(q).all() or np.any(q[:, 2] <= 1e-7):
        raise RuntimeError("the tracked plane crosses the camera")
    return q[:, :2] / q[:, 2:]


def _normal(h):
    if not np.isfinite(h).all() or abs(h[2, 2]) < 1e-9:
        raise RuntimeError("singular perspective transform")
    return h / h[2, 2]


def _area(points):
    return cv.contourArea(cv.convexHull(points.astype(np.float32)))


def _agreement(base, current, points, d, stride):
    # Flow alone can report consistent zero motion after a cut to a flat
    # frame. Compare the underlying texture, allowing local exposure changes.
    offsets = np.mgrid[-3:4, -3:4].reshape(2, -1).T * (stride / 6)
    samples = points[:, None, :] + offsets

    def patch(image, coords):
        pixels = cv.remap(
            image, coords.astype(np.float32), None, cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE
        ).astype(np.float32)
        pixels -= pixels.mean(axis=1, keepdims=True)
        return pixels / np.maximum(1.0, np.linalg.norm(pixels, axis=1, keepdims=True))

    reference = patch(base, samples)
    warped = _map(d, samples.reshape(-1, 2)).reshape(samples.shape)
    match = patch(current, warped)
    return float(np.median((reference * match).sum(axis=1)))


def _fit(a, b, coarse):
    # The second pass measures offsets in reference pixels after compensation.
    d, _ = cv.findHomography(a, b, cv.RANSAC, 4.0 if coarse else 2.3, maxIters=700)
    for radius in [7, 5] if coarse else [4, 2.5, 2]:
        if d is None:
            raise RuntimeError("no consistent plane")
        keep = np.linalg.norm(b - _map(d, a), axis=1) < radius
        if keep.sum() < 10:
            raise RuntimeError("too few consistent matches")
        d = cv.findHomography(a[keep], b[keep], 0)[0]
    if d is None or np.linalg.det(d) <= 1e-9:
        raise RuntimeError("invalid plane rotation")
    return d, keep


class _Reference:
    """Register each new frame directly to the same texture, to avoid drift."""

    def __init__(self, gray, roi):
        self.h, self.w = gray.shape
        self.stride = step = max(6, round(max(self.h, self.w) / 40))
        mask = np.zeros(gray.shape, dtype=np.uint8)
        cv.fillPoly(mask, [np.int32(np.rint(roi * [self.w, self.h]))], 255)
        y, x = np.mgrid[step // 2 : self.h : step, round(step * 0.5625) : self.w : step]
        inside = mask[y, x] != 0
        self.base = _texture(gray)
        # A slanted set of parallel stripes can have ample contrast yet
        # contain almost no information about shifts along the stripes.
        eigen = cv.cornerEigenValsAndVecs(self.base, step | 1, 3)[y, x]
        useful = inside & (eigen[:, :, 1] > 1e-5)
        varied = useful & (eigen[:, :, 1] > 0.01 * eigen[:, :, 0])
        self.points = np.column_stack((x[useful], y[useful])).astype(np.float32)
        if varied.sum() < 20 or _area(self.points) < 0.015 * self.w * self.h:
            raise RuntimeError(
                "Frame 0: insufficient texture or area. Select a larger patch with "
                "visible wood grain or markings. For a locked camera use static mode."
            )

    def refine(self, gray, h, previous):
        for coarse in (True, False):
            warped = cv.warpPerspective(
                gray,
                h,
                (self.w, self.h),
                flags=cv.INTER_LINEAR | cv.WARP_INVERSE_MAP,
                borderMode=cv.BORDER_REPLICATE,
            )
            current = _texture(warped)
            projected = _map(h, self.points)
            border = 1.25 * self.stride
            inside = ((projected > border) & (projected < [self.w - border, self.h - border])).all(
                axis=1
            )
            visible = self.points[inside]
            if len(visible) < 16:
                raise RuntimeError("too little of the original patch is visible")
            win = max(17, round(self.stride * (2.59 if coarse else 1.59))) | 1
            b, status, residual = cv.calcOpticalFlowPyrLK(
                self.base,
                current,
                visible,
                None,
                winSize=(win, win),
                maxLevel=2 if coarse else 1,
                criteria=(3, 15, 0.01),
            )
            limit = max(6, self.stride * (2.04 if coarse else 0.565))
            valid = (status.ravel() > 0) & (np.linalg.norm(visible - b, axis=1) < limit)
            if valid.sum() < 12:
                raise RuntimeError("optical flow lost")
            a, b = visible[valid], b[valid]
            d, keep = _fit(a, b, coarse)
            before, h = h, _normal(h @ d)

        inliers = int(keep.sum())
        count = len(visible)
        x = a[keep]
        if inliers < max(12, 0.34 * count) or _area(x) < 0.32 * _area(visible):
            raise RuntimeError("weak or localized matches")
        if np.median(residual.ravel()[valid][keep]) > 55:
            raise RuntimeError("appearance changed too much")
        agreement = _agreement(self.base, current, x, d, self.stride)
        if agreement < 0.26:
            raise RuntimeError("texture changed or the shot was cut")
        observed, predicted = _map(before, b[keep]), _map(h, x)
        error = float(np.median(np.linalg.norm(predicted - observed, axis=1)))
        displacement = np.linalg.norm(predicted - _map(previous, x), axis=1)
        if np.percentile(displacement, 90) > 5 * self.stride:
            raise RuntimeError("abrupt jump between frames")
        return h, {
            "inliers": inliers,
            "candidates": count,
            "error_px": error,
            "agreement": agreement,
        }


def track(video, *, mode="auto", roi=(0.12, 0.28, 0.88, 0.82), max_frames=None):
    """Return (N×3×3 H, stats). H maps first-frame pixels to frame i pixels.

    ROI coordinates are normalized in the first displayed frame. `error_px`
    is the median inlier reprojection residual in current-frame pixels. It is
    not an independent ground-truth error. `static` explicitly disables flow.
    An unreliable track aborts instead of silently freezing the object.
    """
    if mode not in ("auto", "static"):
        raise ValueError("mode must be 'auto' or 'static'")
    if max_frames is not None and (
        isinstance(max_frames, bool) or not isinstance(max_frames, Integral) or max_frames < 1
    ):
        raise ValueError("max_frames must be a positive integer")
    roi = _polygon(roi)
    cap = cv.VideoCapture(str(video))
    matrices, stats = [], []
    try:
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open video: {video}")
        while max_frames is None or len(matrices) < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            i = len(matrices)
            if i == 0:
                height, width = frame.shape[:2]
                ratio = min(1.0, 1280 / max(width, height))
                size = (round(width * ratio), round(height * ratio))
                transform = np.diag([size[0] / width, size[1] / height, 1.0])
                inverse = np.linalg.inv(transform)
            if frame.shape[:2] != (height, width):
                raise RuntimeError(f"Frame {i}: video dimensions changed. Split the shot first.")
            h = np.eye(3)
            info = {"inliers": 0, "candidates": 0, "error_px": 0.0, "agreement": 0.0}
            if mode == "auto":
                if min(size) < 96:
                    raise ValueError("Auto tracking needs at least 96 pixels along the short side")
                gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
                if ratio != 1:
                    gray = cv.resize(gray, size, interpolation=cv.INTER_AREA)
                if i == 0:
                    ref = _Reference(gray, roi)
                    info["candidates"] = info["inliers"] = len(ref.points)
                    info["agreement"] = 1.0
                else:
                    previous = matrices[-1]
                    try:
                        guess = previous
                        if i > 1:
                            guess = _normal(previous @ np.linalg.inv(matrices[-2]) @ previous)
                        try:
                            h, info = ref.refine(gray, guess, previous)
                        except (RuntimeError, cv.error, np.linalg.LinAlgError):
                            if i == 1:
                                raise
                            h, info = ref.refine(gray, previous, previous)
                    except (RuntimeError, cv.error, np.linalg.LinAlgError) as exc:
                        raise RuntimeError(
                            f"Frame {i}: tracking failed ({exc}). Split at cuts or large turns, "
                            "choose a textured ROI on one plane, and avoid moving foreground. "
                            "Use static only for a locked camera."
                        ) from exc
                    info["error_px"] /= ratio
            matrices.append(h)
            stats.append(info)
        if not matrices:
            raise RuntimeError("No decodable video frames")
        return inverse @ np.stack(matrices) @ transform, stats
    finally:
        cap.release()


def _unit(v):
    length = np.linalg.norm(v, axis=-1, keepdims=True)
    if not np.isfinite(length).all() or np.any(length < 1e-9):
        raise ValueError("Degenerate camera basis")
    return v / length


def cameras(
    H, width, height, *, anchor=(0.5, 0.58), scale=1.0, angle=0.0, tilt=39.0, roll=0.0, focal=None
):
    """Lift tracked plane transforms into N×3×4 pinhole projection matrices.

    `anchor` is the first-frame normalized location of model (0, 0, 0).
    The model uses +X right, +Y away from the camera, +Z above the surface.
    Angles are degrees: positive angle turns +X toward +Y, tilt is measured
    down from the horizontal, positive roll is clockwise on the image.
    Focal length is in pixels. Default scale maps 1280 model units to the
    width of the largest 16:9 rectangle inscribed in the source frame.
    """
    H = np.asarray(H, dtype=np.float64)
    anchor = np.asarray(anchor, dtype=np.float64)
    if H.ndim != 3 or H.shape[1:] != (3, 3) or len(H) == 0 or not np.isfinite(H).all():
        raise ValueError("Expected one finite 3x3 homography per frame")
    if anchor.shape != (2,) or not np.isfinite(anchor).all() or np.any((anchor < 0) | (anchor > 1)):
        raise ValueError("anchor must contain two fractions in [0, 1]")
    if focal is None:
        focal = 1113.24 / 1280 * max(width, height)
    if not np.isfinite([width, height, focal, scale, angle, tilt, roll]).all():
        raise ValueError("Camera parameters must be finite")
    if min(width, height, focal, scale) <= 0 or not 0 < tilt <= 90:
        raise ValueError("Size, scale and focal must be positive. Tilt must be in (0, 90].")
    K = np.array([[focal, 0.0, width / 2], [0.0, focal, height / 2], [0.0, 0.0, 1.0]])
    inv = np.linalg.inv(K)
    t, r, a = np.deg2rad([tilt, roll, angle])
    base = np.array([[1.0, 0.0, 0.0], [0.0, -np.sin(t), -np.cos(t)], [0.0, np.cos(t), -np.sin(t)]])
    R = cv.Rodrigues(np.array([0.0, 0.0, r]))[0] @ base
    R = R @ cv.Rodrigues(np.array([0.0, 0.0, a]))[0]
    depth = focal * 1280 / (scale * min(width, height * 16 / 9))
    pos = inv @ np.r_[anchor * [width, height], 1.0] * depth
    M = inv @ H @ K @ np.column_stack((R[:, :2], pos))
    length = np.linalg.norm(M[:, :, :2], axis=1).mean(axis=1)
    if np.any(length < 1e-9) or np.any(M[:, 2, 2] <= 0):
        raise ValueError("Plane or anchor crosses the camera")
    M /= length[:, None, None]
    u, v, origin = M.transpose(2, 0, 1)
    # Leave the measured plane intact. Only filter the more noise-sensitive
    # direction perpendicular to it, for the out-of-plane geometry.
    up = _unit(np.cross(u, v))
    if np.any((origin * up).sum(axis=1) >= 0):
        raise ValueError("Anchor lies above the horizon. Check tilt, roll and ROI.")
    up = _unit(gaussian_filter1d(up, 1.25, axis=0))
    P = K @ np.stack((u, v, up, origin), axis=2)
    return P / np.linalg.norm(P[:, 2, :3], axis=1)[:, None, None]
