import math
import os
from typing import List, Optional
from pathlib import Path
import moviepy.editor as mp
from PIL import Image

from captions import _caption_image

# moviepy 1.x resizes clips through Image.ANTIALIAS, which Pillow removed in 10.0.
# Without this shim, resizing a background clip raises AttributeError on any
# Pillow from 10.0 onwards.
if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.LANCZOS


def fit_and_centre(
    width: int, height: int, target_width: int, target_height: int
) -> tuple:
    """Return (new_w, new_h, x1, y1) that covers the frame, cropped centred.

    Scaling by height alone leaves a source narrower than the frame (a phone
    video taller than 9:16, for example) too narrow to crop, so the scale is the
    larger of the two ratios and the crop is centred on the overflow.
    """
    scale = max(target_width / width, target_height / height)
    new_w = max(target_width, math.ceil(width * scale))
    new_h = max(target_height, math.ceil(height * scale))
    return new_w, new_h, (new_w - target_width) // 2, (new_h - target_height) // 2


class VideoGenerator:
    WIDTH = 1080
    HEIGHT = 1920

    def __init__(self, output_dir: str = "output"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

    def _create_text_overlay(
        self, text: str, duration: float, fontsize: int = 60
    ) -> "mp.ImageClip":
        txt = mp.ImageClip(
            _caption_image(self.WIDTH, self.HEIGHT, text, fontsize, 50),
            transparent=True,
        )

        return txt.set_duration(duration).set_position(("center", "center"))

    def _create_text_with_author(
        self, comment_text: str, author: str, duration: float
    ) -> "mp.ImageClip":
        caption = mp.ImageClip(
            _caption_image(
                self.WIDTH,
                self.HEIGHT,
                comment_text,
                55,
                60,
                author=author,
            ),
            transparent=True,
        )

        return caption.set_duration(duration)

    def _get_background_clip(
        self, bg_path: Optional[str] = None, duration: float = 10
    ) -> "mp.VideoClip":
        if bg_path and Path(bg_path).exists():
            clip = mp.VideoFileClip(bg_path)
            if clip.duration < duration:
                clip = clip.loop(duration=duration)
            else:
                clip = clip.subclip(0, duration)
            new_w, new_h, x1, y1 = fit_and_centre(
                clip.w, clip.h, self.WIDTH, self.HEIGHT
            )
            return clip.resize(newsize=(new_w, new_h)).crop(
                x1=x1, y1=y1, width=self.WIDTH, height=self.HEIGHT
            )

        bg = mp.ColorClip(size=(self.WIDTH, self.HEIGHT), color=(30, 30, 50))
        bg = bg.set_duration(duration)
        return bg

    def create_video(
        self,
        audio_files: List[str],
        texts: List[str],
        authors: List[str],
        output_filename: str,
        background_video: Optional[str] = None,
        background_music: Optional[str] = None,
    ) -> str:
        total_duration = 0
        clips = []
        narration_clips = []

        for i, (audio_file, text, author) in enumerate(
            zip(audio_files, texts, authors)
        ):
            audio = mp.AudioFileClip(audio_file)
            dur = audio.duration

            overlay = self._create_text_with_author(text, author, dur)
            overlay = overlay.set_start(total_duration)
            clips.append(overlay)
            narration_clips.append(audio.set_start(total_duration))

            total_duration += dur

        bg = self._get_background_clip(background_video, total_duration)
        clips.insert(0, bg)

        final = mp.CompositeVideoClip(clips)

        tracks = []
        if narration_clips:
            tracks.append(mp.CompositeAudioClip(narration_clips))
        if background_music and Path(background_music).exists():
            music = mp.AudioFileClip(background_music)
            if music.duration < total_duration:
                music = music.loop(duration=total_duration)
            else:
                music = music.subclip(0, total_duration)
            tracks.append(music.volumex(0.3))
        if tracks:
            final = final.set_audio(
                tracks[0] if len(tracks) == 1 else mp.CompositeAudioClip(tracks)
            )

        output_path = self.output_dir / output_filename
        final.write_videofile(
            str(output_path),
            fps=30,
            codec="libx264",
            audio_codec="aac",
            preset="medium",
            threads=4,
        )

        return str(output_path)

    def create_video_simple(
        self,
        audio_files: List[str],
        texts: List[str],
        authors: List[str],
        output_filename: str,
    ) -> str:
        return self.create_video(
            audio_files, texts, authors, output_filename, None, None
        )
