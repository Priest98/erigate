"""Changed advice must not pass, and names must not break the badge.

Run: python -m unittest tests.test_matching   (needs ffmpeg, no certificate)
"""
import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from app import badge, fingerprint
from app.main import _find_match
from tests.samples import advice_video, forward


class Matching(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.dir = Path(cls.tmp.name)
        cls.approved = advice_video(cls.dir / "approved.mp4")
        cls.entries = [cls.entry(cls.approved)]

    @staticmethod
    def entry(path):
        return {"signed_path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "frame_hashes": fingerprint.to_hex(fingerprint.extract_frame_hashes(str(path)))}

    def check(self, path, entries=None):
        return _find_match(path, entries or self.entries)

    def test_exact_file(self):
        self.assertEqual(self.check(self.approved)["verdict"], "approved original")

    def test_forwarded_copy_still_matches(self):
        self.assertEqual(self.check(forward(self.approved))["verdict"], "matches approved video")

    def test_changed_dose(self):
        for dose in ("9", "3"):
            r = self.check(forward(advice_video(self.dir / f"dose{dose}.mp4", dose=dose)))
            self.assertEqual(r["verdict"], "similar but changed", r)

    def test_changed_sound(self):
        r = self.check(forward(advice_video(self.dir / "sound.mp4", tone=900)))
        self.assertEqual(r["verdict"], "similar but changed", r)
        self.assertIn("sound", r["reasons"][0])

    def test_sound_removed(self):
        self.assertEqual(self.check(self.ffmpeg("mute.mp4", "-an"))["verdict"], "similar but changed")

    def test_replaced_scene(self):
        r = self.check(forward(advice_video(self.dir / "scene.mp4", bad_scene=True)))
        self.assertEqual(r["verdict"], "similar but changed", r)

    def test_shortened(self):
        self.assertNotIn(self.check(self.ffmpeg("short.mp4", "-t", "8"))["verdict"],
                         ("approved original", "matches approved video"))

    def test_screenshot_is_not_full_proof(self):
        shot = self.ffmpeg("shot.png", "-ss", "5", "-frames:v", "1")
        self.assertEqual(self.check(shot)["verdict"], "similar, not confirmed")

    def test_unknown_video(self):
        other = self.dir / "other.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=480x854:r=12",
                        "-t", "10", "-pix_fmt", "yuv420p", str(other)], check=True)
        self.assertEqual(self.check(other)["verdict"], "not in registry")

    def test_missing_approved_file_never_passes(self):
        entries = [{**self.entries[0], "signed_path": "/nowhere.mp4"}]
        with self.assertLogs("erigate", "ERROR"):
            r = self.check(forward(self.approved), entries)
        self.assertEqual(r["verdict"], "similar, not confirmed")

    def test_finds_right_video_among_lookalikes(self):
        other = advice_video(self.dir / "template9.mp4", dose="9")
        r = self.check(forward(other), self.entries + [self.entry(other)])
        self.assertEqual((r["verdict"], r["entry"]["signed_path"]), ("matches approved video", str(other)))

    def ffmpeg(self, name, *args):
        out = self.dir / name
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(self.approved), *args, str(out)], check=True)
        return out


class Badge(unittest.TestCase):
    def rows_with_text(self, name):
        """How many of the three badge lines were drawn on a plain green video."""
        with tempfile.TemporaryDirectory() as tmp:
            src, out, png = (str(Path(tmp) / n) for n in ("in.mp4", "out.mp4", "f.png"))
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=green:s=480x854:d=0.2",
                            "-pix_fmt", "yuv420p", src], check=True)
            badge.burn_badge(src, out, name, "AG-TEST00")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", out, "-frames:v", "1", png], check=True)
            white = (np.asarray(Image.open(png).convert("RGB")).min(axis=2) > 180)
            h, w = white.shape
            y = [h - w * f for f in (0.185, 0.125, 0.065)] + [h]
            return sum(bool(white[int(a):int(b)].any()) for a, b in zip(y, y[1:])), bool(white[:int(y[0]) - 10].any())

    def test_names_never_break_the_badge(self):
        for name in ("Dr. Ade", "Dr. O'Brien", "100% Ade", "Ọ̀ṣun: A, B; [x] \\ %{pts}", "A" * 60,
                     "x',drawtext=textfile=/etc/hostname:x=0:y=0:text='y"):
            with self.subTest(name):
                self.assertEqual(self.rows_with_text(name), (3, False))

    def test_bad_names_are_refused(self):
        for name in ("", "  \n ", "A" * 61):
            with self.assertRaises(ValueError):
                badge.clean_name(name)


if __name__ == "__main__":
    unittest.main()
