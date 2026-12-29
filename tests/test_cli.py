"""Small offline tests for the CLI contract. No source videos or GL required."""

from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "desk-vfx" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import desk_vfx as cli
import effects
import media


class CommandTests(unittest.TestCase):
    def test_calibrated_placement(self):
        args = cli.parse(["preview", "clip.mp4", "out", "--tutorial", "--effect", "all"])
        H = np.repeat(np.eye(3)[None], 3, axis=0)
        for effect in effects.EFFECTS:
            with self.subTest(effect=effect):
                pos = cli.placement(args, effect)
                P, scale = effects.plan(H, 1280, 720, effect, pos)
                self.assertEqual(P.shape, (3, 3, 4))
                self.assertTrue(np.isfinite(P).all())
                self.assertEqual(scale, cli.EXAMPLE[effect][2])
                center = [-54, 44, 0] if effect == "whale" else [0, 0, 0]
                np.testing.assert_allclose(
                    effects.project(P[0], [center])[0] / (1280, 720), pos.anchor, atol=1e-6
                )

    def test_overrides_and_static(self):
        args = cli.parse(
            [
                "preview",
                "a",
                "b",
                "--effect",
                "whale",
                "--tutorial",
                "--anchor",
                ".42",
                ".52",
                "--angle",
                "0",
                "--scale",
                ".7",
                "--roll",
                "0",
                "--static",
            ]
        )
        place = cli.placement(args, "whale")
        self.assertEqual(list(place.anchor), [0.42, 0.52])
        self.assertEqual((place.angle, place.scale, place.roll), (0, 0.7, 0))
        self.assertTrue(args.static)

    def test_reject_stale_track(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            clip = base / "test.bin"
            clip.write_bytes(b"original")
            record = dict(version=cli.VERSION, source_sha256=media.file_key(clip))
            cli.write_report(base / "report.json", record)
            clip.write_bytes(b"edited")
            args = cli.parse(
                ["render", str(clip), "movie.mp4", "--effect", "fern", "--track", str(base)]
            )
            shot = media.Shot(clip, 480, 270, 30, 2, False)
            with self.assertRaisesRegex(ValueError, "different video"):
                cli.track_data(shot, args)

    def test_existing_outputs_are_untouched(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "done.mp4"
            path.write_bytes(b"original")
            with self.assertRaises(FileExistsError):
                media.check_dest(path)
            self.assertEqual(path.read_bytes(), b"original")

    def test_one_anchor_for_whole_shot(self):
        H = np.repeat(np.eye(3)[None], 9, axis=0)
        for effect in effects.EFFECTS:
            with self.subTest(effect=effect):
                P, scale = effects.plan(H, 960, 540, effect, effects.Placement())
                self.assertTrue(0.08 <= scale <= 1)
                np.testing.assert_allclose(P, np.repeat(P[:1], len(H), axis=0))


if __name__ == "__main__":
    unittest.main()
