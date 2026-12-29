#!/usr/bin/env python3
"""Copy the bundled Desk VFX skill into Codex. Uses only the Python standard library."""

import argparse
from contextlib import ExitStack
import os
from pathlib import Path
import stat
import sys


NAME = "desk-vfx"
SOURCE = Path(__file__).absolute().parent / "skills" / NAME

# Deliberately do not copy a whole checkout or even the whole skill directory.
# Working folders may contain private footage, credentials or local experiments.
MANIFEST = {
    ".": "LICENSE requirements.txt SKILL.md",
    "agents": "openai.yaml",
    "references": "workflow.md troubleshooting.md original.md example.jpg",
    "scripts": "botany.py desk_vfx.py effects.py graphics.py media.py renderer.py tracking.py",
    "scripts/shaders": "floor.frag illum.glsl plant.frag plant.vert vox.frag",
    "scripts/city": (
        "__init__.py downtown.py finish.frag flight.py layout.py light.glsl mesh.frag "
        "mesh.vert plate.frag render.py seam.py slider.py vehicles.py"
    ),
    "scripts/ocean": (
        "__init__.py animal.frag animal.vert base.glsl glows.frag glows.vert model.py "
        "ocean.frag particle.frag particle.vert render.py sheet.frag sheet.vert "
        "shoal.py spray.py waves.glsl"
    ),
}


def check_link(path):
    """lstat also detects dangling links and directory junctions on Windows."""
    metadata = path.lstat()
    junction = getattr(metadata, "st_reparse_tag", None) == getattr(
        stat, "IO_REPARSE_TAG_MOUNT_POINT", -1
    )
    if stat.S_ISLNK(metadata.st_mode) or junction:
        raise ValueError(f"Refusing a symbolic link or directory junction: {path}")
    return metadata


def plain_path(path):
    path = Path(path).expanduser().absolute()
    for component in (*reversed(path.parents), path):
        try:
            check_link(component)
        except FileNotFoundError:
            continue
    return path.resolve(strict=False)


def payload(source):
    """Read and validate the complete release before making any destination files."""
    files = {}
    for folder, names in MANIFEST.items():
        directory = plain_path(source / folder)
        for child in directory.iterdir():
            check_link(child)
        for name in names.split():
            path = directory / name
            if not stat.S_ISREG(check_link(path).st_mode):
                raise ValueError(f"Expected a regular skill file: {path}")
            files[Path(folder) / name] = path.read_bytes()
    return files


def install(dest=None, *, dry_run=False, source=SOURCE):
    """dest names the skills parent, not the desk-vfx directory."""
    if dest is None:
        home = os.environ.get("CODEX_HOME") or Path.home() / ".codex"
        dest = Path(home) / "skills"
    source = plain_path(source)
    target = plain_path(Path(dest) / NAME)
    if source == target or source in target.parents or target in source.parents:
        raise ValueError("Source and target overlap. Choose a separate skills directory.")
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite {target}. Choose a new --dest.")
    files = payload(source)
    if dry_run:
        print(f"Dry run: would install {len(files)} files to {target}")
        return target

    target.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creates, and expose SKILL.md last. A failed copy rolls back
    # only our own entries, never a pre-existing directory or an unrelated file.
    with ExitStack() as rollback:
        target.mkdir()
        rollback.callback(target.rmdir)
        for folder in sorted({path.parent for path in files} - {Path(".")}):
            directory = target / folder
            directory.mkdir()
            rollback.callback(directory.rmdir)
        for rel in sorted(files, key=lambda p: p == Path("SKILL.md")):
            path = target / rel
            with path.open("xb") as out:
                rollback.callback(path.unlink)
                out.write(files[rel])
        rollback.pop_all()
    print(f"Installed {len(files)} files to {target}")
    print("In that directory, use your chosen Python environment to run:")
    print("  python -m pip install -r requirements.txt")
    print("  python scripts/desk_vfx.py doctor")
    return target


def main():
    # A legacy Windows pipe may not be able to print an otherwise valid path.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path,
                        help="Skills parent (default: $CODEX_HOME/skills or ~/.codex/skills)")
    parser.add_argument("--dry-run", action="store_true", help="Validate and show the plan only")
    args = parser.parse_args()
    try:
        install(args.dest, dry_run=args.dry_run)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
