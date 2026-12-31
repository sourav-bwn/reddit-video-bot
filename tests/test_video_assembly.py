"""Offline tests for the clip assembly in video_generator.create_video.

moviepy is replaced with fakes that record what was asked of them, so the tests
check the timeline, the track order and the encoder settings without rendering
a frame or needing ffmpeg.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import video_generator
from video_generator import VideoGenerator


class FakeClip:
    """Records the operations the generator chains on a clip."""

    def __init__(self, name, duration=None, size=None, log=None):
        self.name = name
        self.duration = duration
        self.w, self.h = size or (1080, 1920)
        self.size = size or (1080, 1920)
        self.log = log if log is not None else []
        self.starts = []
        self.volume = None
        self.children = []
        self.written = None

    def _record(self, what, **kwargs):
        self.log.append((self.name, what, kwargs))
        return self

    def set_duration(self, value):
        self.duration = value
        return self._record("set_duration", value=value)

    def set_start(self, value):
        self.starts.append(value)
        return self._record("set_start", value=value)

    def set_position(self, value):
        return self._record("set_position", value=value)

    def loop(self, duration=None):
        return self._record("loop", duration=duration)

    def subclip(self, a, b):
        return self._record("subclip", start=a, end=b)

    def resize(self, newsize=None, height=None):
        return self._record("resize", newsize=newsize, height=height)

    def crop(self, x1=None, y1=None, width=None, height=None):
        return self._record("crop", x1=x1, y1=y1, width=width, height=height)

    def volumex(self, factor):
        self.volume = factor
        return self._record("volumex", factor=factor)

    def set_audio(self, audio):
        self.children.append(audio)
        return self._record("set_audio")

    def write_videofile(self, path, **kwargs):
        self.written = {"path": path, "kwargs": kwargs}
        self.log.append((self.name, "write_videofile", kwargs))
        Path(path).write_bytes(b"video")


class FakeAudio(FakeClip):
    def __init__(self, name, duration, log=None):
        super().__init__(name, duration=duration, log=log)


class AssemblyTestBase(unittest.TestCase):
    def setUp(self):
        self.log = []
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.gen = VideoGenerator(self.tmp.name)

        # one-second, two-second and three-second narration clips
        self.durations = {"a.mp3": 1.0, "b.mp3": 2.0, "c.mp3": 3.0}

        def audio_clip(path):
            name = Path(path).name
            return FakeAudio(name, self.durations.get(name, 10.0), self.log)

        self.patches = [
            mock.patch.object(video_generator.mp, "AudioFileClip", side_effect=audio_clip),
            mock.patch.object(video_generator.mp, "VideoFileClip", side_effect=lambda p: FakeClip(Path(p).name, duration=10.0, log=self.log)),
            mock.patch.object(video_generator.mp, "ColorClip", side_effect=lambda size, color: FakeClip("bg", size=size, log=self.log)),
            mock.patch.object(video_generator.mp, "CompositeVideoClip", side_effect=self._composite_video),
            mock.patch.object(video_generator.mp, "CompositeAudioClip", side_effect=self._composite_audio),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def _composite_video(self, clips):
        self.log.append(("composite", "created", {"count": len(clips)}))
        return FakeClip("composite", log=self.log)

    def _composite_audio(self, tracks):
        self.log.append(("audio-mix", "created", {"count": len(tracks)}))
        return FakeClip("audio-mix", log=self.log)

    def make(self, audio_files, texts, authors, **kwargs):
        return self.gen.create_video(audio_files, texts, authors, "out.mp4", **kwargs)


class TimelineTests(AssemblyTestBase):
    def test_narration_clips_start_one_after_another(self):
        self.make(["a.mp3", "b.mp3", "c.mp3"], ["one", "two", "three"], ["u1", "u2", "u3"])
        starts = [entry for entry in self.log if entry[1] == "set_start"]
        self.assertEqual([s[2]["value"] for s in starts], [0.0, 1.0, 3.0])

    def test_the_background_covers_the_whole_narration(self):
        self.make(["a.mp3", "b.mp3"], ["one", "two"], ["u1", "u2"])
        bg = [entry for entry in self.log if entry[0] == "bg" and entry[1] == "set_duration"]
        self.assertEqual(bg[0][2]["value"], 3.0)

    def test_the_video_is_written_with_the_expected_encoder_settings(self):
        path = self.make(["a.mp3"], ["one"], ["u1"])
        written = [e for e in self.log if e[1] == "write_videofile"]
        self.assertTrue(path.endswith("out.mp4"))
        self.assertTrue(Path(path).exists())
        kwargs = written[0][2]
        self.assertEqual(kwargs["fps"], 30)
        self.assertEqual(kwargs["codec"], "libx264")
        self.assertEqual(kwargs["audio_codec"], "aac")


class AudioTrackTests(AssemblyTestBase):
    def test_narration_becomes_the_audio_track(self):
        self.make(["a.mp3"], ["one"], ["u1"])
        self.assertTrue(any(e[0] == "audio-mix" for e in self.log))
        self.assertTrue(any(e[1] == "set_audio" for e in self.log))

    def test_background_music_is_looped_to_length_and_quietened(self):
        music = Path(self.tmp.name) / "music.mp3"
        music.write_bytes(b"audio")
        self.make(["a.mp3", "b.mp3"], ["one", "two"], ["u1", "u2"], background_music=str(music))
        mixed = [e for e in self.log if e[1] == "volumex"]
        self.assertEqual(mixed[0][2]["factor"], 0.3)

    def test_missing_background_music_is_ignored(self):
        self.make(["a.mp3"], ["one"], ["u1"], background_music=str(Path(self.tmp.name) / "nope.mp3"))
        self.assertFalse(any(e[1] == "volumex" for e in self.log))


class BackgroundTests(AssemblyTestBase):
    def test_a_background_video_is_fitted_and_cropped(self):
        bg = Path(self.tmp.name) / "bg.mp4"
        bg.write_bytes(b"video")
        self.make(["a.mp3"], ["one"], ["u1"], background_video=str(bg))
        self.assertTrue(any(e[1] == "resize" for e in self.log))
        self.assertTrue(any(e[1] == "crop" for e in self.log))

    def test_a_missing_background_falls_back_to_a_solid_colour(self):
        self.make(["a.mp3"], ["one"], ["u1"], background_video=str(Path(self.tmp.name) / "nope.mp4"))
        self.assertFalse(any(e[1] == "resize" for e in self.log))
        self.assertTrue(any(e[0] == "bg" for e in self.log))


if __name__ == "__main__":
    unittest.main()
