"""Offline checks for the procedural mesh, growth field and optional GL render."""

import os
from pathlib import Path
import random
import sys
import unittest

import numpy as np

SCRIPTS = next((Path(__file__).resolve().parents[1] / "skills").glob("*/scripts/botany.py")).parent
sys.path.insert(0, str(SCRIPTS))
import botany


class MeshTests(unittest.TestCase):
    def test_reproducibility_and_ranges(self):
        before = random.getstate()
        vertices, faces = botany.build()
        self.assertEqual(before, random.getstate())
        repeated, index = botany.build(None)
        np.testing.assert_array_equal(vertices, repeated)
        np.testing.assert_array_equal(faces, index)
        self.assertEqual(vertices.shape[1], 22)
        self.assertEqual(vertices.dtype, np.float32)
        self.assertTrue(np.isfinite(vertices).all())
        self.assertEqual(faces.dtype, np.uint32)
        self.assertEqual(faces.ndim, 1)
        self.assertEqual(len(faces) % 3, 0)
        self.assertLess(int(faces.max()), len(vertices))

        # All vertices of a triangle agree on which material to shade.
        kinds = vertices[faces, 11].reshape(-1, 3)
        self.assertTrue(np.all(kinds == kinds[:, :1]))
        self.assertEqual(set(np.unique(kinds)), set(range(1, 9)))

        growing = vertices[:, 11] > 2
        self.assertTrue(np.all(vertices[growing, 17] > 0))
        self.assertTrue(np.all((vertices[growing, 21] >= 0) & (vertices[growing, 21] < 1)))
        self.assertLessEqual(np.max(np.abs(vertices[growing, 15])), 400)

    def test_different_seed(self):
        a, _ = botany.build(seed=123)
        b, _ = botany.build(seed=567)
        self.assertFalse(np.array_equal(a[:512, :3], b[:512, :3]))

    def test_growth(self):
        from renderer import life_at

        t = np.linspace(0.0, 15.1, 101)
        moving = np.stack([life_at(x, "original") for x in t])
        lasting = np.stack([life_at(x, "bloom") for x in t])
        self.assertEqual(moving.shape, (101, 800))
        self.assertEqual(lasting.dtype, np.float32)
        self.assertTrue(np.all(np.isfinite(moving)))
        # In the original irregular wave, the first moss tips may already
        # be present. The onset for all fern fronds is above 0.20.
        self.assertLess(moving[0].max(), 0.20)
        self.assertGreater(np.ptp(moving[:, 220]), 1.0)
        self.assertTrue(np.any(np.diff(moving[:, 220]) < -0.01))
        self.assertTrue(np.all(np.diff(lasting, axis=0) >= 0))
        self.assertLess(lasting[0].max(), 0)
        self.assertGreater(lasting[-1].min(), 1.4)
        np.testing.assert_array_equal(lasting[-1], lasting[-5])


@unittest.skipUnless(
    os.getenv("DESK_VFX_TEST_GL") == "1", "set DESK_VFX_TEST_GL=1 on a desktop GL 4.3 host"
)
class RenderTests(unittest.TestCase):
    def test_layers_and_lifecycle(self):
        import renderer

        # Deliberately odd dimensions to catch red-channel row padding bugs.
        width, height = 449, 253
        tilt = np.deg2rad(39)
        c, s = np.cos(tilt), np.sin(tilt)
        intrinsic = np.array([[400.0, 0.0, width / 2], [0.0, 400.0, height / 2], [0.0, 0.0, 1.0]])
        projection = intrinsic @ np.array(
            [[1.0, 0.0, 0.0, 0.0], [0.0, -s, -c, 24.0], [0.0, c, -s, 930.0]]
        )
        self.assertTrue(renderer.probe()["renderer"])
        with renderer.Renderer(width, height, ss=2, pattern="bloom") as r:
            masks = []
            for mode in ("wood", "moss", "full", "clay", "wire"):
                frame, shadow = r.draw(projection, 14.0, reveal=mode)
                self.assertEqual(frame.shape, (height, width, 4))
                self.assertEqual(shadow.shape, (height, width))
                self.assertEqual(frame.dtype, np.uint8)
                self.assertEqual(shadow.dtype, np.uint8)
                self.assertGreater(shadow.max(), 0)
                self.assertGreater(frame[:, :, 3].max(), 0)
                self.assertTrue(
                    np.all(frame[:, :, :3].astype(np.int16) <= frame[:, :, 3:].astype(np.int16) + 1)
                )
                masks.append(frame[:, :, 3].sum())
            self.assertLess(masks[0], masks[1])
            self.assertLess(masks[1], masks[2])
            self.assertEqual(masks[2], masks[3])

            # A wireframe pass must not leak polygon/GL state into the next frame.
            normal, _ = r.draw(projection, 14.0)
            self.assertEqual(normal[:, :, 3].sum(), masks[2])
            moving, _ = r.draw(projection, 0.0, motion=(np.zeros_like(projection), 0.12))
            self.assertLess(moving[:, :, 3].sum(), masks[1])
            with self.assertRaises(ValueError):
                r.draw(np.eye(3), 0)
        r.close()
        with self.assertRaises(RuntimeError):
            r.draw(projection, 0)
        self.assertTrue(renderer.probe()["renderer"])


if __name__ == "__main__":
    unittest.main()
