"""Offline installer tests. All install targets live in temporary directories."""
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import install


class InstallTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.dest = self.root / "新 目录"
        self.source = self.root / "src" / install.NAME
        for folder, names in install.MANIFEST.items():
            for name in names.split():
                file = self.source / folder / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(name.encode("utf-8"))

    def copy(self, dest, **kw):
        with redirect_stdout(StringIO()):
            return install.install(dest, source=self.source, **kw)

    def test_default_codex_home_and_dry_run(self):
        with patch.dict(os.environ, CODEX_HOME=str(self.dest)):
            target = self.copy(None, dry_run=True)
            self.assertEqual(target, self.dest / "skills" / install.NAME)
            self.assertFalse(self.dest.exists())
            self.assertEqual(target, self.copy(None))
        self.assertTrue((target / "SKILL.md").is_file())

    def test_fallback_home_never_touches_real_home(self):
        with patch.dict(os.environ, CODEX_HOME=""), patch.object(Path, "home", return_value=self.root):
            self.assertEqual(self.copy(None), self.root / ".codex" / "skills" / install.NAME)

    def test_copy_only_manifest_and_never_overwrite(self):
        extras = ["accounts.env", "raw.mp4", "scripts/local.py", "scripts/__pycache__/local.pyc",
                  "scripts/.scratch.py", "scripts/city/private.py", "references/draft.md",
                  "references/family.jpg"]
        for name in extras:
            file = self.source / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b"not part of release")
        example = Path("references/example.jpg")
        image = bytes(range(256))
        (self.source / example).write_bytes(image)
        target = self.copy(self.dest)
        self.assertTrue(all(not (target / name).exists() for name in extras))
        self.assertEqual((target / example).read_bytes(), image)
        self.assertEqual((target / "scripts" / "desk_vfx.py").read_bytes(), b"desk_vfx.py")
        marker = target / "SKILL.md"
        marker.write_bytes(b"local edits")
        with self.assertRaises(FileExistsError):
            self.copy(self.dest)
        self.assertEqual(marker.read_bytes(), b"local edits")

    def test_overlap_and_missing_files(self):
        for folder in (self.source.parent, self.source, self.source / "sub" / "skills"):
            with self.subTest(folder=folder), self.assertRaises(ValueError):
                self.copy(folder)
        self.assertFalse((self.source / "sub").exists())
        (self.source / "scripts" / "desk_vfx.py").unlink()
        with self.assertRaises(FileNotFoundError):
            self.copy(self.dest)
        self.assertFalse(self.dest.exists())

    def test_refuse_linked_parent_and_source(self):
        self.dest.mkdir()
        alias = self.root / "linked"
        try:
            alias.symlink_to(self.dest, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Creating symbolic links requires a supported filesystem and permission")
        with self.assertRaises(ValueError):
            self.copy(alias / "skills")
        (self.source / "scripts" / "linked").symlink_to(self.dest, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.copy(self.dest)
        self.assertFalse(any(self.dest.iterdir()))

    def test_link_metadata_even_without_link_creation_permissions(self):
        # Windows may restrict symlink creation. Also exercise both lstat branches
        # using simulated metadata, without relying on the current user's privileges.
        with patch.object(Path, "lstat") as lstat:
            lstat.return_value.st_mode = stat.S_IFLNK
            with self.assertRaises(ValueError):
                install.check_link(self.source)
            lstat.return_value.st_mode = stat.S_IFDIR
            with patch.object(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003, create=True):
                lstat.return_value.st_reparse_tag = 0xA0000003
                with self.assertRaises(ValueError):
                    install.check_link(self.source)

    def test_failed_install_does_not_leave_an_incomplete_skill(self):
        original = Path.open

        def fail_once(path, mode="r", *args, **kw):
            if mode == "xb" and path.name == "desk_vfx.py":
                raise OSError("write failed")
            return original(path, mode, *args, **kw)

        with patch.object(Path, "open", fail_once), self.assertRaisesRegex(OSError, "write failed"):
            self.copy(self.dest)
        self.assertFalse((self.dest / install.NAME).exists())

    def test_cli_dry_run_on_actual_checkout(self):
        proc = subprocess.run(
            [sys.executable, "-B", str(Path(install.__file__).resolve()), "--dry-run",
             "--dest", str(self.dest)],
            cwd=self.root, capture_output=True, env={**os.environ, "PYTHONIOENCODING": "ascii"},
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn(b"Dry run", proc.stdout)
        self.assertFalse(self.dest.exists())


if __name__ == "__main__":
    unittest.main()
