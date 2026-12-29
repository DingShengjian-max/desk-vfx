"""Small offline timing checks. They use generated color frames and a single audio pulse."""
from fractions import Fraction
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "desk-vfx" / "scripts"))
import media


FFMPEG = shutil.which("ffmpeg")
SAMPLE_RATE = 48_000


@unittest.skipUnless(FFMPEG and shutil.which("ffprobe"), "requires FFmpeg and ffprobe")
class MediaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        encoders = subprocess.check_output([FFMPEG, "-hide_banner", "-encoders"])
        if b"libx264" not in encoders or b" aac " not in encoders:
            raise unittest.SkipTest("requires FFmpeg with libx264 and AAC")
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.pulse = cls.root / "pulse.wav"
        samples = np.zeros(SAMPLE_RATE * 2, dtype="<i2")
        samples[30_000] = 25_000
        with wave.open(str(cls.pulse), "wb") as output:
            output.setparams((1, 2, SAMPLE_RATE, len(samples), "NONE", "not compressed"))
            output.writeframes(samples.tobytes())
        cls.silent = cls.plate("silent")
        cls.audible = cls.with_audio("normal")

    @classmethod
    def plate(cls, name, fps="25", variable=False):
        # Deliberately use an even width that is not a multiple of four.
        path = cls.root / f"{name}.mp4"
        frames = np.empty((28, 120, 194, 3), np.uint8)
        for i, frame in enumerate(frames):
            frame[:] = 12 + 8 * i
        args = [FFMPEG, "-v", "error", "-n", "-f", "rawvideo", "-s", "194x120",
                "-pix_fmt", "bgr24", "-framerate", fps, "-i", "pipe:0"]
        if variable:
            args += ["-vf", "setpts='if(lt(N,14),N,14+3*(N-14))'", "-fps_mode", "vfr"]
        args += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(path)]
        subprocess.run(args, input=frames.tobytes(), check=True)
        return path

    @classmethod
    def with_audio(cls, name, video_delay=0, audio_delay=0):
        path = cls.root / f"{name}.mp4"
        subprocess.run([
            FFMPEG, "-v", "error", "-n", "-itsoffset", str(video_delay), "-i", str(cls.silent),
            "-itsoffset", str(audio_delay), "-i", str(cls.pulse), "-map", "0:v", "-map", "1:a",
            "-metadata", "comment=local-marker", "-c:v", "copy", "-c:a", "aac", str(path),
        ], check=True)
        return path

    def transcode(self, source, mute=False):
        shot = media.inspect(source)
        output = self.root / (self._testMethodName + ".mp4")
        with media.encode(shot, output, mute=mute, quality="draft") as stream:
            for _, image in media.frames(shot):
                stream.write(image.tobytes())
        result = media.inspect(output)
        self.assertEqual((result.count, result.width, result.height), (28, 194, 120))
        self.assertEqual(result.fps, shot.fps)
        return result

    def pulse_time(self, path):
        """Time of the impulse relative to the first *displayed video* frame."""
        streams = media.metadata(path)["streams"]
        starts = {s["codec_type"]: float(s["start_time"]) for s in streams}
        pcm = subprocess.check_output([
            FFMPEG, "-v", "error", "-i", str(path), "-map", "0:a:0", "-ac", "1",
            "-ar", str(SAMPLE_RATE), "-f", "f32le", "-",
        ])
        peaks = np.abs(np.frombuffer(pcm, dtype="<f4"))
        self.assertGreater(float(peaks.max()), .02)
        return starts["audio"] - starts["video"] + int(peaks.argmax()) / SAMPLE_RATE

    def test_video_starts_after_audio(self):
        source = self.with_audio("late-video", video_delay=.4)
        result = self.transcode(source)
        self.assertAlmostEqual(self.pulse_time(source), self.pulse_time(result.file), delta=.01)

    def test_audio_starts_after_video(self):
        source = self.with_audio("late-audio", audio_delay=.4)
        result = self.transcode(source)
        self.assertAlmostEqual(self.pulse_time(source), self.pulse_time(result.file), delta=.01)

    def test_reject_variable_frame_timing(self):
        source = self.plate("variable", variable=True)
        with self.assertRaises(ValueError):
            media.inspect(source)

    def test_mute_drops_audio_and_source_metadata(self):
        result = self.transcode(self.audible, mute=True)
        self.assertFalse(result.audio)
        self.assertNotIn("local-marker", str(media.metadata(result.file)))

    def test_source_without_audio_remains_silent(self):
        self.assertFalse(self.transcode(self.silent).audio)

    def test_fractional_rate_and_frame_order(self):
        source = self.plate("分数帧率", fps="24000/1001")
        result = self.transcode(source)
        self.assertEqual(result.fps, Fraction(24000, 1001))
        brightness = [image.mean() for _, image in media.frames(result)]
        self.assertTrue(np.all(np.diff(brightness) > 3.))


if __name__ == "__main__":
    unittest.main()
