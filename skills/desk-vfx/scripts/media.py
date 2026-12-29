"""Read a single SDR shot, keep timing and export without overwriting the user's files."""

from __future__ import annotations
import json, hashlib, shutil, subprocess, tempfile
from pathlib import Path
from dataclasses import dataclass
from fractions import Fraction
from contextlib import contextmanager

import cv2 as cv
import numpy as np


@dataclass(frozen=True)
class Shot:
    file: Path
    width: int
    height: int
    fps: Fraction
    count: int
    audio: bool
    video_offset: float = 0.0

    @property
    def duration(self):
        return float(self.count / self.fps)


def required(command):
    exe = shutil.which(command)
    if not exe:
        raise RuntimeError(f"{command} is missing from PATH. Install a full FFmpeg build.")
    return exe


def metadata(file):
    out = subprocess.check_output(
        [
            required("ffprobe"),
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(file),
        ]
    )
    return json.loads(out)


def inspect(file):
    file = Path(file).resolve(strict=True)
    if not file.is_file():
        raise ValueError("Use a local video file.")
    info = metadata(file)
    streams = info["streams"]
    videos = [
        v
        for v in streams
        if v["codec_type"] == "video" and not v.get("disposition", {}).get("attached_pic")
    ]
    if len(videos) != 1:
        raise ValueError("Supply a single video stream.")
    video = videos[0]
    if video.get("color_transfer") in ("smpte2084", "arib-std-b67"):
        raise ValueError("This source is HDR. Tone-map it to SDR BT.709 before compositing.")
    if video.get("sample_aspect_ratio", "1:1") not in ["0:1", "1:1", "N/A"]:
        raise ValueError("Convert the source to square pixels first.")
    cap = cv.VideoCapture(str(file))
    try:
        ok, bgr = cap.read()
        if not ok:
            raise ValueError("OpenCV cannot decode the first frame. Try an H.264 MP4.")
        h, w = bgr.shape[:2]
        guess = cap.get(cv.CAP_PROP_FPS)
    finally:
        cap.release()
    if min(h, w) < 120 or h % 2 or w % 2:
        raise ValueError("Use even frame dimensions of at least 120 pixels.")
    try:
        rate = Fraction(video.get("avg_frame_rate", "0/1"))
    except (ValueError, ZeroDivisionError):
        rate = Fraction(0)
    if rate <= 0:
        rate = Fraction(float(guess)).limit_denominator(1001)
    if rate <= 0:
        raise ValueError("No usable video duration. Transcode to constant frame rate.")
    # Decode presentation timestamps instead of trusting container estimates or
    # assuming avg_frame_rate == r_frame_rate implies constant timing.
    raw = subprocess.check_output(
        [
            required("ffprobe"),
            "-v",
            "error",
            "-select_streams",
            str(video["index"]),
            "-show_entries",
            "frame=best_effort_timestamp_time",
            "-of",
            "json",
            str(file),
        ]
    )
    try:
        pts = np.array([float(f["best_effort_timestamp_time"]) for f in json.loads(raw)["frames"]])
    except (KeyError, ValueError) as exc:
        raise ValueError("Missing timestamps. Convert to constant frame rate first.") from exc
    count = len(pts)
    if count < 2:
        raise ValueError("At least two frames are required.")
    if "nb_frames" in video and count != int(video["nb_frames"]):
        raise ValueError("Frame count and timestamps disagree. Check the source for damage.")
    timeline = pts - pts[0]
    if (
        not np.isfinite(pts).all()
        or (np.diff(pts) <= 0).any()
        or np.max(np.abs(timeline - np.arange(count) / float(rate))) > 0.002
    ):
        raise ValueError(
            "Variable or invalid frame timing. Convert to constant frame rate (CFR, e.g. ffmpeg -i input.mp4 -vf fps=30 -c:v libx264 -c:a aac -n cfr.mp4), then track the converted clip."
        )
    # FFmpeg rebases the source at container start, while OpenCV starts on
    # the first picture. Align the source audio with that picture explicitly.
    offset = float(pts[0]) - float(info.get("format", {}).get("start_time", pts[0]))
    return Shot(file, w, h, rate, count, any(s["codec_type"] == "audio" for s in streams), offset)


def file_key(path):
    with Path(path).open("rb") as f:
        key = hashlib.sha256()
        for chunk in iter(lambda: f.read(1 << 20), b""):
            key.update(chunk)
    return key.hexdigest()


def frames(shot, indices=None):
    """Decode once in order, including any display rotation handled by the decoder."""
    selected = None if indices is None else set(indices)
    cap = cv.VideoCapture(str(shot.file))
    try:
        for i in range(shot.count):
            if not cap.grab():
                raise ValueError(f"Frame {i} is unreadable. Check source timing.")
            if selected is not None and i not in selected:
                continue
            ok, im = cap.retrieve()
            if not ok or im.shape[:2] != (shot.height, shot.width):
                raise ValueError(f"Cannot read frame {i} at a constant size.")
            yield i, im
        if cap.grab():
            raise ValueError("Unexpected frames at end. Convert to constant frame rate first.")
    finally:
        cap.release()


def check_dest(path):
    if path.exists() or path.is_symlink():
        raise FileExistsError(f"{path} already exists. Choose a new destination.")
    path.parent.mkdir(parents=True, exist_ok=True)


def publish_file(temp, dest):
    """CREATE_NEW also protects against an existing file appearing during rendering."""
    with temp.open("rb") as f, dest.open("xb") as out:
        shutil.copyfileobj(f, out)


@contextmanager
def encode(shot, dest, *, mute=False, quality="final"):
    if dest.suffix.lower() != ".mp4":
        raise ValueError("Output filename must end with .mp4")
    check_dest(dest)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".desk-vfx-") as directory:
        temp = Path(directory) / "result.mp4"
        cmd = [
            required("ffmpeg"),
            "-v",
            "error",
            "-n",
            "-f",
            "rawvideo",
            "-s",
            f"{shot.width}x{shot.height}",
            "-pix_fmt",
            "bgr24",
            "-framerate",
            str(shot.fps),
            "-i",
            "pipe:0",
        ]
        if not mute and shot.audio:
            cmd += [
                "-itsoffset",
                f"{-shot.video_offset:.9f}",
                "-i",
                str(shot.file),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-af",
                "aresample=async=1:first_pts=0,apad",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
            ]
        else:
            cmd += ["-map", "0:v:0", "-an"]
        cmd += [
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-t",
            f"{shot.duration:.9f}",
            "-vf",
            "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "medium" if quality == "final" else "veryfast",
            "-crf",
            "15" if quality == "final" else "19",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-movflags",
            "+faststart",
            str(temp),
        ]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
            try:
                yield encoder.stdin
            finally:
                if not encoder.stdin.closed:
                    encoder.stdin.close()
            if encoder.wait() != 0:
                raise RuntimeError("FFmpeg export failed. Confirm libx264 and AAC support.")
        info = metadata(temp)
        stream = next(s for s in info["streams"] if s["codec_type"] == "video")
        if int(stream["nb_frames"]) != shot.count:
            raise RuntimeError("Frame count changed during encoding.")
        if any(s["codec_type"] == "audio" for s in info["streams"]) != (shot.audio and not mute):
            raise RuntimeError("Unexpected output audio streams.")
        subprocess.run(
            [required("ffmpeg"), "-v", "error", "-xerror", "-i", str(temp), "-f", "null", "-"],
            check=True,
        )
        publish_file(temp, dest)


def contact(images, path):
    """Six stills in time order. Long edge capped per tile."""
    h, w = images[0][1].shape[:2]
    factor = min(600 / w, 690 / h)
    size = tuple(max(1, round(x * factor)) for x in (w, h))
    tiles = []
    for i, image in images:
        pic = cv.resize(image, size, interpolation=cv.INTER_AREA)
        label = f"f {i:04d}"
        cv.rectangle(pic, (0, 0), (104, 32), (32, 30, 17), -1)
        cv.putText(
            pic, label, (9, 22), cv.FONT_HERSHEY_SIMPLEX, 0.56, (215, 248, 237), 1, cv.LINE_AA
        )
        tiles.append(pic)
    sheet = np.vstack([np.hstack(tiles[:3]), np.hstack(tiles[3:])])
    ok, encoded = cv.imencode(".jpg", sheet, [cv.IMWRITE_JPEG_QUALITY, 95])
    if not ok:
        raise RuntimeError("Preview encoding failed")
    with path.open("xb") as f:
        f.write(encoded.tobytes())
