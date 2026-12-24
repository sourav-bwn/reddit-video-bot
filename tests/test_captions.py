"""Offline tests for the Pillow-drawn captions.

These cover the parts that used to fail on Linux: picking a font that exists on
the machine, and wrapping the comment so it stays inside the frame. No rendering
and no network, so they run anywhere.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image, ImageDraw, ImageFont

import captions
import video_generator
from captions import _caption_image, _load_font, _wrap_to_width


class TestFontSelection(unittest.TestCase):
    def test_picks_the_first_font_that_loads(self):
        real = ImageFont.truetype

        def fake_truetype(name, size, *args, **kwargs):
            if name in ("Arial Bold.ttf", "arialbd.ttf", "Arial-Bold"):
                raise OSError("not installed")
            return real("DejaVuSans-Bold.ttf", size)

        with mock.patch.object(captions.ImageFont, "truetype", side_effect=fake_truetype):
            font = _load_font(40)
        self.assertEqual(getattr(font, "path", "").split("/")[-1], "DejaVuSans-Bold.ttf")

    def test_falls_back_to_the_default_font_when_nothing_loads(self):
        with mock.patch.object(captions.ImageFont, "truetype", side_effect=OSError):
            with mock.patch.object(
                captions.ImageFont, "load_default", return_value="default-font"
            ) as load_default:
                font = _load_font(40)
        self.assertEqual(font, "default-font")
        load_default.assert_called_once()

    def test_a_real_font_loads_on_this_machine(self):
        font = _load_font(40)
        self.assertIsNotNone(font)


class TestWrapping(unittest.TestCase):
    def _draw(self):
        image = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
        return ImageDraw.Draw(image), _load_font(40)

    def test_long_text_wraps_into_several_lines(self):
        draw, font = self._draw()
        text = (
            "This is a much longer comment that should wrap across several lines "
            "inside the frame instead of running off the edge"
        )
        wrapped = _wrap_to_width(draw, text, font, 600)
        self.assertGreater(len(wrapped.split("\n")), 1)

    def test_every_line_fits_the_width(self):
        draw, font = self._draw()
        text = "wrapping words so that nothing spills outside the frame edge ever"
        wrapped = _wrap_to_width(draw, text, font, 500)
        for line in wrapped.split("\n"):
            self.assertLessEqual(draw.textlength(line, font=font), 500)

    def test_short_text_stays_on_one_line(self):
        draw, font = self._draw()
        self.assertEqual(_wrap_to_width(draw, "short", font, 800), "short")


class TestCaptionImage(unittest.TestCase):
    def test_image_has_the_frame_size_and_visible_pixels(self):
        image = _caption_image(1080, 1920, "hello there", 55, 60)
        self.assertEqual(image.shape[0], 1920)
        self.assertEqual(image.shape[1], 1080)
        self.assertEqual(image.shape[2], 4)
        self.assertGreater(int(image[:, :, 3].max()), 0, "caption drew nothing")

    def test_author_line_is_drawn_in_the_top_left(self):
        without = _caption_image(400, 400, "hello", 40, 30)
        with_author = _caption_image(400, 400, "hello", 40, 30, author="tester")
        self.assertEqual(int(without[0:60, 0:200, 3].max()), 0)
        self.assertGreater(int(with_author[0:60, 0:200, 3].max()), 0)

    def test_caption_pixels_stay_inside_the_margins(self):
        image = _caption_image(400, 400, "a b c d e f g h i j k l m n o p", 40, 40)
        alpha = image[:, :, 3]
        self.assertEqual(int(alpha[:, :20].max()), 0, "text ran into the left margin")
        self.assertEqual(int(alpha[:, -20:].max()), 0, "text ran into the right margin")


class TestGeneratorUsesTheCaptionLayer(unittest.TestCase):
    def test_comment_clip_is_a_full_frame_caption(self):
        import tempfile

        gen = video_generator.VideoGenerator(output_dir=tempfile.mkdtemp())
        clip = gen._create_text_with_author("hello there", "tester", 0.5)
        self.assertEqual(tuple(clip.size), (gen.WIDTH, gen.HEIGHT))
        self.assertAlmostEqual(clip.duration, 0.5, places=3)

    def test_overlay_clip_is_a_full_frame_caption(self):
        import tempfile

        gen = video_generator.VideoGenerator(output_dir=tempfile.mkdtemp())
        clip = gen._create_text_overlay("hello there", 0.4)
        self.assertEqual(tuple(clip.size), (gen.WIDTH, gen.HEIGHT))


if __name__ == "__main__":
    unittest.main()
