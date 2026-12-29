"""Offline tests for the background fit-and-crop maths.

Resizing by height alone made a source narrower than the frame (a phone video
taller than 9:16) too narrow to crop, so rendering raised instead of producing a
video. The maths lives in fit_and_centre so it can be checked without rendering.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from video_generator import fit_and_centre

FRAME_W, FRAME_H = 1080, 1920


class FitAndCentreTests(unittest.TestCase):
    def assert_covers_frame(self, width, height):
        new_w, new_h, x1, y1 = fit_and_centre(width, height, FRAME_W, FRAME_H)
        self.assertGreaterEqual(new_w, FRAME_W)
        self.assertGreaterEqual(new_h, FRAME_H)
        self.assertGreaterEqual(x1, 0)
        self.assertGreaterEqual(y1, 0)
        self.assertEqual(x1 + FRAME_W, min(new_w, x1 + FRAME_W))
        self.assertLessEqual(x1 + FRAME_W, new_w)
        self.assertLessEqual(y1 + FRAME_H, new_h)
        return new_w, new_h, x1, y1

    def test_a_wide_source_is_cropped_left_and_right(self):
        new_w, new_h, x1, y1 = self.assert_covers_frame(1920, 1080)
        self.assertEqual(new_h, FRAME_H)
        self.assertGreater(new_w, FRAME_W)
        self.assertGreater(x1, 0)
        self.assertEqual(y1, 0)

    def test_a_source_taller_than_the_frame_is_cropped_top_and_bottom(self):
        new_w, new_h, x1, y1 = self.assert_covers_frame(1080, 2400)
        self.assertEqual(new_w, FRAME_W)
        self.assertEqual(new_h, 2400)
        self.assertEqual(x1, 0)
        self.assertGreater(y1, 0)

    def test_a_square_source_is_padded_out_to_cover(self):
        new_w, new_h, x1, y1 = self.assert_covers_frame(64, 64)
        self.assertEqual((new_w, new_h), (1920, 1920))
        self.assertGreater(x1, 0)
        self.assertEqual(y1, 0)

    def test_an_exact_frame_needs_no_resize_or_crop(self):
        self.assertEqual(fit_and_centre(1080, 1920, FRAME_W, FRAME_H), (1080, 1920, 0, 0))

    def test_a_very_tall_source_keeps_its_width(self):
        new_w, new_h, x1, _ = self.assert_covers_frame(1080, 3000)
        self.assertEqual(new_w, FRAME_W)
        self.assertEqual(x1, 0)


if __name__ == "__main__":
    unittest.main()
