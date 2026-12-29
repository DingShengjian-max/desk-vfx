"""Exercise motion, rejection cases, and the 3-D lift without personal footage."""

from pathlib import Path
import sys
import tempfile
import unittest

import cv2 as cv
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "desk-vfx" / "scripts"))
from tracking import cameras, track


def project(matrix, points):
    homogeneous = points @ matrix[:, :-1].T + matrix[:, -1]
    return homogeneous[:, :2] / homogeneous[:, 2:]


def grain(width, height, seed=1):
    image = np.random.default_rng(seed).integers(0, 256, (height, width), dtype=np.uint8)
    return cv.GaussianBlur(image, (5, 5), 0.95)


class TrackingTests(unittest.TestCase):
    def run_clip(self, frames, **options):
        height, width = frames[0].shape
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "moving plate.avi"
            writer = cv.VideoWriter(
                str(path), cv.VideoWriter_fourcc(*"MJPG"), 24.0, (width, height)
            )
            if not writer.isOpened():
                self.skipTest("This OpenCV build lacks an MJPEG writer")
            try:
                for frame in frames:
                    writer.write(cv.cvtColor(frame, cv.COLOR_GRAY2BGR))
            finally:
                writer.release()
            return track(path, **options)

    def test_perspective_motion_and_polygon(self):
        # The right-most quarter is independent of the plane. Exclude it.
        roi = [[0.06, 0.13], [0.61, 0.16], [0.66, 0.86], [0.08, 0.81]]
        for w, h in ((320, 192), (288, 512), (1440, 810)):
            with self.subTest(width=w, height=h):
                source = grain(w, h)
                frames, matrices = [], []
                for i in range(4):
                    transform = np.array(
                        [
                            [1 + 0.0003 * i, 0.001 * i, 0.0045 * w * i],
                            [-0.001 * i, 1.0, 0.003 * h * i],
                            [0.00075 * i / w, -0.00062 * i / h, 1.0],
                        ]
                    )
                    frame = cv.warpPerspective(source, transform, (w, h))
                    frame[:, 3 * w // 4 :] = grain(w - 3 * w // 4, h, 15 + i)
                    frames.append(cv.add(frame, i * 5))
                    matrices.append(transform)
                found, stats = self.run_clip(frames, roi=roi)
                self.assertEqual(found.shape, (len(frames), 3, 3))
                pts = np.array([[0.18, 0.2], [0.54, 0.26], [0.41, 0.69], [0.24, 0.72]]) * [w, h]
                for got, expected, stat in zip(found, matrices, stats):
                    delta = project(got, pts) - project(expected, pts)
                    self.assertLess(np.linalg.norm(delta, axis=1).max(), 1.0)
                    self.assertGreater(stat["inliers"], 12)
                    self.assertLess(stat["error_px"], 1.0)

    def test_static_clip_and_limit(self):
        blank = np.full((192, 320), 127, dtype=np.uint8)
        H, stats = self.run_clip([blank] * 5, mode="static", max_frames=3)
        np.testing.assert_array_equal(H, np.repeat(np.eye(3)[None], 3, axis=0))
        self.assertEqual(len(stats), 3)
        self.assertTrue(all(s["inliers"] == 0 for s in stats))
        with self.assertRaisesRegex(RuntimeError, "Frame 0"):
            self.run_clip([blank] * 2)

    def test_abrupt_cuts(self):
        base = grain(640, 360)
        for end in [grain(640, 360, 999), np.full_like(base, 127)]:
            with self.assertRaisesRegex(RuntimeError, "Frame 2"):
                self.run_clip([base, base, end])

    def test_parallel_stripes_need_corner_detail(self):
        y, x = np.mgrid[:360, :640]
        stripes = np.uint8(128 + 110 * np.sin(0.20 * y - 0.046 * x))
        with self.assertRaisesRegex(RuntimeError, "Frame 0"):
            self.run_clip([stripes, stripes])

    def test_validation_before_open(self):
        for options in (
            {"roi": [0, 0, 0.3, 2]},
            {"roi": [0.45, 0.5, 0.4, 0.7]},
            {"roi": [[0.1, 0.3], [0.3, 0.5]]},
            {"roi": [0, 0.5, np.nan, 1.0]},
            {"max_frames": 0},
            {"max_frames": 1.5},
            {"mode": "unknown"},
        ):
            with self.subTest(options=options), self.assertRaises(ValueError):
                track("missing.avi", **options)


class CameraTests(unittest.TestCase):
    def test_projection_follows_plane(self):
        H = np.array([np.eye(3), [[1.0, 0.02, 14.0], [-0.012, 1.0, 6.0], [0.0001, 0.0002, 1.0]]])
        P = cameras(H, 960, 540, anchor=(0.42, 0.63), angle=19.0, tilt=42.0, roll=-3.0)
        self.assertEqual(P.shape, (2, 3, 4))
        np.testing.assert_allclose(np.linalg.norm(P[:, 2, :3], axis=1), 1.0)
        points = np.array([[0.0, 0.0, 0.0], [250.0, 32.0, 0.0], [-290.0, 43.0, 0.0]])
        first = project(P[0], points)
        np.testing.assert_allclose(first[0], [0.42 * 960, 0.63 * 540])
        np.testing.assert_allclose(project(P[1], points), project(H[1], first))

    def test_model_size_axes_and_rotation(self):
        H = np.eye(3)[None]
        points = np.array(
            [[0.0, 0.0, 0.0], [100.0, 0.0, 0.0], [0.0, 100.0, 0.0], [0.0, 0.0, 100.0]]
        )
        for w, h in ((1280, 720), (1080, 1920), (1600, 600)):
            P = cameras(H, w, h, scale=1.35)[0]
            origin, right, far, up = project(P, points)
            expected = 100 * 1.35 * min(w, h * 16 / 9) / 1280
            np.testing.assert_allclose(right - origin, [expected, 0.0], atol=1e-7)
            self.assertLess(far[1], origin[1])
            self.assertLess(up[1], origin[1])
            rotated = cameras(H, w, h, angle=90.0, scale=1.35)[0]
            np.testing.assert_allclose(project(rotated, points)[1], far)

    def test_invalid_pose(self):
        for options in (
            {"scale": 0},
            {"tilt": 0},
            {"focal": np.inf},
            {"anchor": [1.1, 0.5]},
            {"angle": np.nan},
        ):
            with self.subTest(options=options), self.assertRaises(ValueError):
                cameras(np.eye(3)[None], 640, 360, **options)
        with self.assertRaises(ValueError):
            cameras(np.zeros((1, 3, 3)), 640, 360)


if __name__ == "__main__":
    unittest.main()
