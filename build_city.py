#!/usr/bin/env python3
"""Build an offline zipper-city skill ZIP from the shared Desk VFX engine."""

import argparse
from io import BytesIO
from pathlib import Path
import stat
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import install

NAME = "zipper-city"
SOURCE = install.SOURCE.parent / NAME
GUIDES = ("SKILL.md", "agents/openai.yaml", "references/placement.md")


def files(source=SOURCE):
    """Only release-listed engine files, license, dependencies and city instructions."""
    result = {}
    for path, data in install.payload(install.SOURCE).items():
        if path.as_posix() in ("LICENSE", "requirements.txt") or (
            path.parts[0] == "scripts" and path.suffix in (".py", ".glsl", ".frag", ".vert")
        ):
            result[path.as_posix()] = data
    for name in GUIDES:
        path = install.plain_path(source / name)
        if not stat.S_ISREG(install.check_link(path).st_mode):
            raise ValueError(f"Expected a regular file: {path}")
        result[name] = path.read_bytes()
    return result


def build(output, *, source=SOURCE):
    output = install.plain_path(output)
    if output.suffix.lower() != ".zip":
        raise ValueError("Choose a new .zip path.")
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite {output}")
    # Assemble before publishing. Keep host paths, timestamps and permissions out of the ZIP.
    contents = BytesIO()
    with ZipFile(contents, mode="w") as archive:
        for name, data in sorted(files(source).items()):
            item = ZipInfo(f"{NAME}/{name}")
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            archive.writestr(item, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        try:
            stream.write(contents.getbuffer())
            stream.flush()
        except OSError:
            stream.close()
            output.unlink()
            raise
    return output


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="A new .zip file")
    args = parser.parse_args()
    try:
        print(f"Created {build(args.output)}")
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
