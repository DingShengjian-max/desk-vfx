"""Offline tests for the self-contained zipper-city download."""

from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_city
import install


class CityBundleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.target = self.root / "新 文件夹" / "zipper-city.zip"

    def test_public_tree_and_standalone_cli(self):
        first = build_city.build(self.target)
        second = build_city.build(self.root / "other.zip")
        self.assertEqual(first.read_bytes(), second.read_bytes())
        engine = install.payload(install.SOURCE)
        expected = {
            path: data for path, data in engine.items()
            if path.parts[0] == "scripts" or path.name in ("requirements.txt", "LICENSE")
        }
        for name in ("SKILL.md", "agents/openai.yaml", "references/placement.md"):
            expected[Path(name)] = (build_city.SOURCE / name).read_bytes()
        with ZipFile(first) as bundle:
            self.assertIsNone(bundle.testzip())
            self.assertEqual(len(bundle.namelist()), len(expected))
            self.assertEqual(
                set(bundle.namelist()), {f"zipper-city/{p.as_posix()}" for p in expected}
            )
            for item in bundle.infolist():
                self.assertTrue(stat.S_ISREG(item.external_attr >> 16))
                self.assertNotIn("\\", item.filename)
                self.assertNotIn(":", item.filename)
                parts = Path(item.filename).parts
                self.assertNotIn("..", parts)
                self.assertEqual(bundle.read(item), expected[Path(*parts[1:])])
            bundle.extractall(self.root / "extracted")
        # No host packages or checkout imports are needed to enter the CLI.
        subprocess.run(
            [sys.executable, "-I", "-S", "-B", "scripts/desk_vfx.py", "preview", "--help"],
            cwd=self.root / "extracted" / "zipper-city", capture_output=True, check=True,
        )

    def test_no_private_extras_and_no_partial_bundle_on_missing_guide(self):
        source = self.root / "local"
        for name in build_city.GUIDES:
            target = source / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(build_city.SOURCE / name, target)
        (source / "references" / "unused.jpg").write_bytes(b"private")
        (source / "draft.mp4").write_bytes(b"private")
        (source / ".env").write_bytes(b"private")
        self.assertEqual(build_city.files(source), build_city.files())
        (source / "SKILL.md").unlink()
        with self.assertRaises(FileNotFoundError):
            build_city.build(self.target, source=source)
        self.assertFalse(self.target.exists())

    def test_reject_linked_guide_or_destination(self):
        source = self.root / "alias"
        local = self.root / "standin"
        local.mkdir()
        try:
            source.symlink_to(local, target_is_directory=True)
        except (NotImplementedError, OSError):
            # Some Windows accounts cannot create links. Simulate lstat on just
            # the alias while leaving directory and file access unmodified.
            source.mkdir(exist_ok=True)
            check = Path.lstat

            def lstat(path):
                if path == source:
                    return SimpleNamespace(st_mode=stat.S_IFLNK)
                return check(path)

            link = patch.object(Path, "lstat", lstat)
            link.start()
            self.addCleanup(link.stop)
        with self.assertRaises(ValueError):
            build_city.build(self.target, source=source)
        with self.assertRaises(ValueError):
            build_city.build(source / "release.zip")
        self.assertFalse(self.target.exists())

    def test_new_zip_only(self):
        with self.assertRaises(ValueError):
            build_city.build(self.root / "other.mp4")
        self.target.parent.mkdir()
        self.target.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            build_city.build(self.target)
        self.assertEqual(self.target.read_bytes(), b"keep")

    def test_missing_engine_does_not_publish(self):
        with patch.object(install, "SOURCE", self.root / "empty"):
            with self.assertRaises(FileNotFoundError):
                build_city.build(self.target)
        self.assertFalse(self.target.exists())


if __name__ == "__main__":
    unittest.main()
