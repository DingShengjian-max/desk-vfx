#!/usr/bin/env python3
"""Local tabletop compositing. See SKILL.md for footage and placement guidance."""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
DEFAULT_ROI = (0.12, 0.28, 0.88, 0.82)
VERSION = "1.0.0"
# Calibrated for the continuous, uncropped 16:9 desk shot in the tutorial.
EXAMPLE_ROI = [
    [67 / 1280, 294 / 720],
    [393 / 1280, 93 / 720],
    [873 / 1280, 183 / 720],
    [853 / 1280, 661 / 720],
    [500 / 1280, 664 / 720],
    [68 / 1280, 467 / 720],
]
EXAMPLE = {
    "fern": ((0.428125, 0.495833), 0.0, 1.0),
    "city": ((0.4016, 0.4995), -32.544, 1.0),
    "whale": ((0.38777, 0.46445), -34.2, 0.970),
}


def placement(args, effect):
    from effects import Placement

    anchor, angle, scale = EXAMPLE[effect] if args.tutorial else ((0.5, 0.585), 0.0, None)
    return Placement(
        args.anchor if args.anchor is not None else anchor,
        args.angle if args.angle is not None else angle,
        args.scale if args.scale is not None else scale,
        args.tilt if args.tilt is not None else (38.98 if args.tutorial else 39.0),
        args.roll if args.roll is not None else (-4.503 if args.tutorial else 0.0),
        args.focal,
    )


def doctor():
    print(f"Desk VFX {VERSION}  |  Python {sys.version.split()[0]}")
    ok = True
    for name in ("numpy", "scipy", "opencv-python", "Pillow", "pygame", "PyOpenGL"):
        try:
            if name == "opencv-python":
                import cv2

                print("OpenCV", cv2.__version__)
            else:
                print(name, importlib.metadata.version(name))
        except (ImportError, importlib.metadata.PackageNotFoundError):
            print(f"{name}: missing, install requirements.txt")
            ok = False
    for name in ("ffmpeg", "ffprobe"):
        if not shutil.which(name):
            print(f"{name}: missing on PATH")
            ok = False
            continue
        report = subprocess.check_output([name, "-version"]).decode(errors="replace")
        print(report.split(" Copyright")[0][:90])
        if name == "ffmpeg":
            enc = subprocess.check_output([name, "-hide_banner", "-encoders"])
            if b"libx264" not in enc or b" aac " not in enc:
                print("Install an FFmpeg build with libx264 and AAC.")
                ok = False
    try:
        from renderer import probe
        from effects import plan
        from PIL import Image

        caps = probe()
        print("GPU", caps["renderer"])
        print("OpenGL", caps["version"], "| GLSL", caps["glsl"])
    except Exception as exc:
        ok = False
        print("Graphics check failed:", exc)
    if not ok:
        raise RuntimeError("Resolve the issues above and rerun doctor.")
    print("Ready for a preview.")


def parse(argv):
    cli = argparse.ArgumentParser(description="Desk VFX | one local plate, three 3-D scenes")
    cli.add_argument("--version", action="version", version=VERSION)
    commands = cli.add_subparsers(dest="action", required=True)
    commands.add_parser("doctor", help="check Python, OpenGL and FFmpeg")
    for command, help_text in (
        ("track", "save one camera track and a contact sheet"),
        ("preview", "render six keyframes"),
        ("render", "render and verify H.264 MP4"),
    ):
        p = commands.add_parser(command, help=help_text)
        p.add_argument("input", type=Path, help="one continuous, constant-rate SDR clip")
        p.add_argument(
            "output",
            type=Path,
            help=(
                "a NEW directory"
                if command != "render"
                else "a NEW .mp4 (directory if --effect all)"
            ),
        )
        p.add_argument(
            "--tutorial",
            action="store_true",
            help="use the original shot's region and per-effect camera settings",
        )
        group = p.add_mutually_exclusive_group()
        group.add_argument(
            "--roi",
            type=float,
            nargs=4,
            metavar=("X0", "Y0", "X1", "Y1"),
            help="first-frame table region, 0 to 1",
        )
        group.add_argument(
            "--polygon",
            type=float,
            nargs="+",
            help="ordered table outline x0 y0 x1 y1 x2 y2 … in fractions",
        )
        group.add_argument(
            "--static", action="store_true", help="locked tripod shots only, disable tracking"
        )
        if command == "track":
            continue
        group.add_argument(
            "--track", type=Path, help="reuse a directory from track for the exact same source"
        )
        p.add_argument("--effect", choices=("fern", "city", "whale", "all"), required=True)
        p.add_argument(
            "--anchor",
            type=float,
            nargs=2,
            metavar=("X", "Y"),
            help="first-frame position, top left = 0 0",
        )
        p.add_argument("--scale", type=float, help="override automatic framing, 0.08 to 3")
        p.add_argument("--angle", type=float, help="desk rotation in degrees")
        p.add_argument("--tilt", type=float, help="initial camera angle below the horizon")
        p.add_argument("--roll", type=float, help="initial clockwise image roll")
        p.add_argument("--focal", type=float, help="focal length in pixels")
        p.add_argument(
            "--pattern", choices=["original", "bloom"], default="original", help="fern animation"
        )
        p.add_argument("--seed", type=int, help="optional non-negative seed for plant variation")
        p.add_argument(
            "--quality",
            choices=["draft", "final"],
            default="final",
            help="draft skips supersampling and shutter blur",
        )
        if command == "render":
            p.add_argument("--mute", action="store_true", help="omit the source audio track")
    return cli.parse_args(argv)


def points(roi):
    if len(roi) == 4 and isinstance(roi[0], (float, int)):
        a, b, c, d = roi
        return [[a, b], [c, b], [c, d], [a, d]]
    return roi


def guide(img, H, roi):
    """Draw guides attached to the tracked plane, not raw point observations."""
    import numpy as np
    import cv2 as cv

    h, w = img.shape[:2]
    q = np.float32(points(roi)) * [w, h]
    grid = np.mgrid[0.04:1:0.056, 0.04:1:0.062].reshape(2, -1).T * [w, h]
    inside = [p for p in grid if cv.pointPolygonTest(q.astype("f"), tuple(p), False) > 0]

    def transform(p):
        return np.rint(cv.perspectiveTransform(np.float64(p).reshape(-1, 1, 2), H)).astype("int32")

    lw = max(1, round(w / 750))
    s = img.copy()
    cv.polylines(s, [transform(q)], True, (61, 248, 191), lw, cv.LINE_AA)
    for p in transform(inside)[:, 0] if inside else []:
        if 0 <= p[0] < w and 0 <= p[1] < h:
            cv.drawMarker(s, tuple(p), (37, 48, 41), cv.MARKER_CROSS, lw * 7, lw * 2, cv.LINE_AA)
            cv.drawMarker(s, tuple(p), (104, 252, 233), cv.MARKER_CROSS, lw * 7, lw, cv.LINE_AA)
    return s


def track_data(shot, args):
    import media
    import tracking
    import numpy as np

    folder = getattr(args, "track", None)
    if folder is not None:
        info = json.loads((folder / "report.json").read_text("utf-8"))
        if info.get("version") != VERSION or info.get("source_sha256") != media.file_key(shot.file):
            raise ValueError("Track belongs to a different video or version. Run track again.")
        H = np.load(folder / "motion.npy", allow_pickle=False)
        if H.shape != (shot.count, 3, 3) or not np.isfinite(H).all():
            raise ValueError("Invalid motion data")
        print(f"Reused track ({len(H)} frames)")
        return H, info
    mode = "static" if args.static else "auto"
    roi = args.roi or (EXAMPLE_ROI if args.tutorial else DEFAULT_ROI)
    if args.polygon is not None:
        if len(args.polygon) < 6 or len(args.polygon) % 2:
            raise ValueError("Use at least three x y pairs for --polygon.")
        roi = np.asarray(args.polygon, dtype=float).reshape(-1, 2).tolist()
        if not np.isfinite(roi).all():
            raise ValueError("Use finite polygon coordinates.")
    print(
        f"{shot.width} x {shot.height}, {shot.count} frames at {shot.fps} fps | {mode}", flush=True
    )
    H, stats = tracking.track(shot.file, mode=mode, roi=roi)
    if len(H) != shot.count:
        raise ValueError("Frame count mismatch. Transcode to constant frame rate.")
    info = dict(
        version=VERSION,
        mode=mode,
        roi=roi,
        frames=len(H),
        fps=str(shot.fps),
        width=shot.width,
        height=shot.height,
        source_sha256=media.file_key(shot.file),
    )
    if mode == "auto":
        errors = [r["error_px"] for r in stats[1:]]
        info["min_inliers"] = min(int(r["inliers"]) for r in stats[1:])
        info["median_inlier_residual_px"] = round(float(np.median(errors)), 4)
        info["max_inlier_residual_px"] = round(float(np.max(errors)), 4)
        print(f"Median inlier residual {info['median_inlier_residual_px']} px (not ground truth).")
    return H, info


def select_stills(shot, keys, process):
    import media

    indices = [round(k * (shot.count - 1)) for k in keys]
    found = {i: process(i, f) for i, f in media.frames(shot, indices)}
    return [(i, found[i]) for i in indices]


def write_report(path, info):
    with path.open("x", encoding="utf-8") as f:
        json.dump(info, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write("\n")


def run(args):
    if args.action == "doctor":
        return doctor()
    import cv2 as cv
    import numpy as np
    import effects
    import media

    cv.setNumThreads(max(1, min(os.cpu_count() or 1, 6)))
    dest = args.output.absolute()
    media.check_dest(dest)
    shot = media.inspect(args.input)
    if args.action == "render" and args.effect != "all" and dest.suffix.lower() != ".mp4":
        raise ValueError("Supply a new .mp4 output path.")
    if args.action != "track" and args.seed is not None and args.seed < 0:
        raise ValueError("--seed must be non-negative.")
    H, info = track_data(shot, args)
    single = args.action == "render" and args.effect != "all"
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".desk-vfx-job-") as tmp:
        tmpout = Path(tmp) / "result"
        tmpout.mkdir()
        if args.action == "track":
            np.save(tmpout / "motion.npy", H, allow_pickle=False)
            show = lambda i, f: f if info["mode"] == "static" else guide(f, H[i], info["roi"])
            media.contact(select_stills(shot, np.linspace(0, 1, 6), show), tmpout / "check.jpg")
        else:
            info.update(
                placements={}, quality=args.quality, pattern=args.pattern, seed=args.seed, scales={}
            )
            for name in effects.EFFECTS if args.effect == "all" else [args.effect]:
                place = placement(args, name)
                info["placements"][name] = vars(place)
                P, scale = effects.plan(H, shot.width, shot.height, name, place)
                info["scales"][name] = round(scale, 5)
                print(f"{name} | scale {scale:.3f} | anchor {place.anchor}", flush=True)
                with effects.scene_for(
                    name,
                    shot.width,
                    shot.height,
                    2 if args.quality == "final" else 1,
                    pattern=args.pattern,
                    seed=args.seed,
                ) as scene:

                    def frame(i, bg):
                        return effects.draw_frame(name, scene, bg, P, i, args.quality)

                    if args.action == "preview":
                        media.contact(
                            select_stills(shot, effects.KEYS[name], frame), tmpout / (name + ".jpg")
                        )
                    else:
                        out = dest if single else tmpout / (name + ".mp4")
                        with media.encode(shot, out, mute=args.mute, quality=args.quality) as pipe:
                            for i, bg in media.frames(shot):
                                pipe.write(frame(i, bg).tobytes())
                                if (i + 1) % 30 == 0 or i + 1 == shot.count:
                                    print(f"{name}  {i+1}/{shot.count}", flush=True)
        if not single:
            write_report(tmpout / "report.json", info)
            media.check_dest(dest)
            tmpout.rename(dest)
    print("Saved", dest)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    try:
        run(parse(sys.argv[1:]))
    except (Exception, KeyboardInterrupt) as exc:
        print(f"Desk VFX: {exc or 'Interrupted'}", file=sys.stderr)
        if isinstance(exc, ImportError):
            print("Install requirements.txt into this interpreter first.", file=sys.stderr)
        sys.exit(1)
