import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from framecheck import analyze, rate, scan


class Check(unittest.TestCase):
    def test_fractional(self):
        r = analyze(["0,", "", "0.033367", "0.066733"], rate("30000/1001"))
        self.assertEqual(r["gaps"], 0)

    def test_gap(self):
        r = analyze(["0", "0.04", "0.16"], 25)
        self.assertEqual((r["gaps"], r["estimated_missing"]), (1, 2))

    def test_unknown(self):
        r = analyze(["0", "N/A", "1"], 25)
        self.assertEqual((r["gaps"], r["unknown_timestamps"]), (0, 1))

    def test_reset(self):
        self.assertEqual(analyze(["1", "1", "0"], 25)["non_increasing"], 2)

    def test_invalid_rate(self):
        for value in ("0", "-1", "1/0", "nan"):
            with self.assertRaises(argparse.ArgumentTypeError):
                rate(value)

    def test_empty(self):
        with self.assertRaises(ValueError):
            analyze([], 25)

    def test_limit(self):
        r = analyze(map(str, range(30)), 2)
        self.assertEqual((r["gaps"], len(r["first_gaps"])), (29, 20))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg needed")
    def test_real_files(self):
        with tempfile.TemporaryDirectory() as folder:
            for dropped in (0, 1):
                video = Path(folder) / f"test {dropped}.mkv"
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                                "color=size=64x64:rate=25:duration=1", "-vf",
                                "select='not(eq(n,10))'" if dropped else "null",
                                "-vsync", "0", "-c:v", "ffv1", str(video)], check=True)
                r = scan(video, 25)
                self.assertEqual(r["timestamped_frames"], 25 - dropped)
                self.assertEqual(r["estimated_missing"], dropped)


if __name__ == "__main__":
    unittest.main()
