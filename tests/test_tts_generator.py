"""Offline tests for the gTTS wrapper.

gTTS is replaced with a fake that records its arguments and writes a byte, so
nothing here needs a network connection or an audio codec.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import tts_generator
from tts_generator import TTSGenerator


class FakeGTS:
    calls = []

    def __init__(self, text, lang=None, tld=None, slow=False):
        FakeGTS.calls.append({"text": text, "lang": lang, "tld": tld, "slow": slow})

    def save(self, path):
        Path(path).write_bytes(b"audio")


class TTSTestBase(unittest.TestCase):
    def setUp(self):
        FakeGTS.calls = []
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tts = TTSGenerator(self.tmp.name)
        patcher = mock.patch.object(tts_generator, "gTTS", FakeGTS)
        patcher.start()
        self.addCleanup(patcher.stop)


class SingleAudioTests(TTSTestBase):
    def test_writes_a_file_and_returns_its_path(self):
        path = self.tts.generate_audio("hello there")
        self.assertTrue(Path(path).exists())
        self.assertEqual(Path(path).suffix, ".mp3")
        self.assertEqual(Path(path).parent, Path(self.tmp.name))

    def test_same_text_and_voice_give_the_same_path(self):
        first = self.tts.generate_audio("hello there")
        second = self.tts.generate_audio("hello there")
        self.assertEqual(first, second)

    def test_a_different_voice_gives_a_different_path(self):
        default = self.tts.generate_audio("hello there", voice="default")
        british = self.tts.generate_audio("hello there", voice="uk_male")
        self.assertNotEqual(default, british)

    def test_a_different_speed_gives_a_different_path(self):
        normal = self.tts.generate_audio("hello there", speed=1.0)
        slow = self.tts.generate_audio("hello there", speed=0.5)
        self.assertNotEqual(normal, slow)

    def test_accent_follows_the_voice(self):
        self.tts.generate_audio("hi", voice="uk_female")
        self.assertEqual(FakeGTS.calls[-1]["tld"], "co.uk")
        self.tts.generate_audio("hi", voice="us_male")
        self.assertEqual(FakeGTS.calls[-1]["tld"], "com")

    def test_unknown_voice_falls_back_to_the_default_accent(self):
        self.tts.generate_audio("hi", voice="martian")
        self.assertEqual(FakeGTS.calls[-1]["tld"], "com")

    def test_speed_below_point_eight_sets_slow(self):
        self.tts.generate_audio("hi", speed=0.5)
        self.assertTrue(FakeGTS.calls[-1]["slow"])
        self.tts.generate_audio("hi", speed=0.8)
        self.assertFalse(FakeGTS.calls[-1]["slow"])


class BatchTests(TTSTestBase):
    def test_one_file_per_non_empty_line_in_order(self):
        paths = self.tts.generate_batch(["one", "two", "three"])
        self.assertEqual(len(paths), 3)
        self.assertEqual(len(set(paths)), 3)
        self.assertEqual([c["text"] for c in FakeGTS.calls], ["one", "two", "three"])

    def test_blank_lines_are_skipped(self):
        paths = self.tts.generate_batch(["one", "   ", "", "two"])
        self.assertEqual(len(paths), 2)
        self.assertEqual([c["text"] for c in FakeGTS.calls], ["one", "two"])

    def test_repeated_text_is_synthesised_once_per_line_but_shares_a_path(self):
        paths = self.tts.generate_batch(["same", "same"])
        self.assertEqual(len(paths), 2)
        self.assertEqual(paths[0], paths[1])

    def test_batch_and_single_agree_on_the_cache_path(self):
        single = self.tts.generate_audio("hello")
        batch = self.tts.generate_batch(["hello"])
        self.assertEqual(single, batch[0])

    def test_voice_reaches_every_line(self):
        self.tts.generate_batch(["a", "b"], voice="uk_male", speed=0.5)
        self.assertEqual({c["tld"] for c in FakeGTS.calls}, {"co.uk"})
        self.assertTrue(all(c["slow"] for c in FakeGTS.calls))


class CleanupTests(TTSTestBase):
    def test_cleanup_removes_the_generated_audio(self):
        path = self.tts.generate_audio("hello")
        self.tts.cleanup()
        self.assertFalse(Path(path).exists())

    def test_cleanup_leaves_other_files_alone(self):
        keep = Path(self.tmp.name) / "notes.txt"
        keep.write_text("keep me")
        self.tts.generate_audio("hello")
        self.tts.cleanup()
        self.assertTrue(keep.exists())


if __name__ == "__main__":
    unittest.main()
