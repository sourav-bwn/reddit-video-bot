"""Regression test for background clip resizing.

moviepy 1.x resizes clips through PIL.Image.ANTIALIAS, which Pillow removed in
10.0. video_generator installs a compatibility shim for it; without that shim,
resizing a background video raises AttributeError on any modern Pillow.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import video_generator  # noqa: F401  (importing installs the Pillow shim)
from moviepy.editor import ColorClip


class TestBackgroundResize(unittest.TestCase):
    def test_resizing_a_clip_does_not_raise(self):
        clip = ColorClip(size=(64, 64), color=(0, 0, 0), duration=0.1)
        resized = clip.resize(height=32)
        self.assertEqual(tuple(resized.size), (32, 32))


if __name__ == "__main__":
    unittest.main()
